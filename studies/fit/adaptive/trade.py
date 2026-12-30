"""Capture bounded Canadian exports, investment prices and CAD-per-USD history."""
import argparse
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds


def periods(start_year, end_year, end_month, stride):
    return tuple(f'{year:04d}-{month:02d}-01'
                 for year in range(start_year,end_year+1) for month in range(1,13,stride)
                 if (year,month)<=(end_year,end_month))


QUARTERS=periods(1996,2019,7,3)
FX_OLD=periods(1995,2016,12,1)
FX_NEW=periods(2017,2019,9,1)


@dataclass(frozen=True)
class Spec:
    table: int
    vector: int
    members: tuple
    labels: tuple
    frequency: int
    scale: int
    decimals: int
    periods: tuple


def national(vector,price,member,label):
    return Spec(36100104,vector,(1,price,1,member),
                ('Canada','Chained (2017) dollars' if price==1 else 'Current prices',
                 'Seasonally adjusted at annual rates',label),9,6,0,QUARTERS)


SERIES={
    'exports_real':national(62305745,1,23,'Exports of goods and services'),
    'gdp_real':national(62305752,1,30,'Gross domestic product at market prices'),
    'exports_nominal':national(62305776,2,23,'Exports of goods and services'),
    'gdp_nominal':national(62305783,2,30,'Gross domestic product at market prices'),
    'equipment_real':national(62305737,1,15,'Machinery and equipment'),
    'equipment_nominal':national(62305768,2,15,'Machinery and equipment'),
    'fx_old':Spec(10100009,37426,(1,1),('Canada','United States dollar, noon spot rate, average'),6,0,8,FX_OLD),
    'fx_new':Spec(33100163,111666275,(1,25),('Canada','U.S. dollar, monthly average'),6,0,4,FX_NEW),
}
# Separate exact windows keep post-2019Q3 and unused FX transition
# observations out of the capture. Quarterly input dates use quarter starts.
REQUESTS={
    'cubes':(WDS+'getCubeMetadata',[{'productId':pid} for pid in sorted({s.table for s in SERIES.values()})]),
    'vectors':(WDS+'getSeriesInfoFromCubePidCoord',[
        {'productId':s.table,'coordinate':coordinate(s.members)} for s in SERIES.values()]),
}
for name,keys,start,end in (
    ('levels',tuple(k for k in SERIES if not k.startswith('fx')),QUARTERS[0],QUARTERS[-1]),
    ('fx_old',('fx_old',),FX_OLD[0],FX_OLD[-1]),
    ('fx_new',('fx_new',),FX_NEW[0],FX_NEW[-1]),
):
    REQUESTS[name]=(WDS+'getDataFromVectorByReferencePeriodRange?vectorIds='+
                    ','.join(str(SERIES[k].vector) for k in keys)+
                    f'&startRefPeriod={start}&endReferencePeriod={end}',None)


def quarter(stamp):
    day=date.fromisoformat(stamp)
    return f'{day.year}Q{(day.month-1)//3+1}'


def _values(spec,rows):
    values={}
    for row in rows:
        stamp=row['refPer']
        raw=row.get('refPerRaw',stamp)
        same=quarter(raw)==quarter(stamp) if spec.frequency==9 else raw==stamp
        if stamp in values or stamp not in spec.periods or not same:
            raise ValueError('duplicate or out-of-window trade input')
        fields=('frequencyCode','scalarFactorCode','decimals','symbolCode','securityLevelCode','statusCode')
        if tuple(row[f] for f in fields)!=(spec.frequency,spec.scale,spec.decimals,0,0,0):
            raise ValueError('changed trade input frequency, units, precision or status')
        value=row['value']
        if type(value) not in (int,Decimal) or not Decimal(value).is_finite() or value<=0:
            raise ValueError('expected positive finite trade input')
        if Decimal(value)!=Decimal(value).quantize(Decimal(10)**-spec.decimals):
            raise ValueError('trade value differs from reporting precision')
        if datetime.fromisoformat(row['releaseTime']).date()<date.fromisoformat(stamp):
            raise ValueError('trade release precedes observation')
        values[stamp]=Decimal(value)
    if set(values)!=set(spec.periods):raise ValueError('incomplete trade input calendar')
    return {stamp:values[stamp] for stamp in spec.periods}


def _read(get):
    cubes=get('cubes');vectors=get('vectors')
    if len(cubes)!=3 or len(vectors)!=len(SERIES):raise ValueError('unexpected metadata count')
    for key,s in SERIES.items():
        resolve_wds((key,s.table,s.vector,s.members,s.labels,s.frequency,s.scale,81,''),cubes,vectors)
    objects=[*get('levels'),*get('fx_old'),*get('fx_new')]
    if len(objects)!=len(SERIES):raise ValueError('unexpected historical series count')
    values={}
    for key,s in SERIES.items():
        record=unique(objects,lambda row:row['vectorId']==s.vector)
        if (record['productId'],record['coordinate'])!=(s.table,coordinate(s.members)):
            raise ValueError('changed trade series identity')
        values[key]=_values(s,record['vectorDataPoint'])
    panel={key:{quarter(p):float(v) for p,v in series.items()}
           for key,series in values.items() if not key.startswith('fx')}
    panel['export_share']={quarter(p):float(values['exports_nominal'][p]/values['gdp_nominal'][p]) for p in QUARTERS}
    panel['equipment_relative_price']={quarter(p):float(
        (values['equipment_nominal'][p]/values['equipment_real'][p])/
        (values['gdp_nominal'][p]/values['gdp_real'][p])) for p in QUARTERS}
    fx=values['fx_old']|values['fx_new']
    panel['cad_per_usd']={}
    months=(*FX_OLD,*FX_NEW)
    for i in range(0,len(months),3):
        group=months[i:i+3]
        panel['cad_per_usd'][quarter(group[0])]=float(sum(fx[p] for p in group)/3)
    return panel


def capture(folder:Path)->None:
    """Validate metadata before observations; write exclusively after validation."""
    wds.capture(folder,REQUESTS,_read)


def load(folder:Path)->dict[str,dict[str,float]]:
    """Offline verified revised history: 95 national-account and 99 FX quarters."""
    wds.outside_repository(folder)
    return wds.replay(folder,REQUESTS,_read,require_timezone=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--offline',action='store_true')
    args=parser.parse_args()
    if not args.offline:capture(args.folder)
    print(json.dumps({key:{'count':len(s),'first':next(iter(s)),'last':next(reversed(s))}
                      for key,s in load(args.folder).items()},indent=2))


if __name__=='__main__':main()
