"""Offline contract and adversarial checks for historical trade inputs."""
import copy
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

from studies.fit.adaptive import trade


def fixture():
    cubes = []
    for table in sorted({s.table for s in trade.SERIES.values()}):
        specs = [s for s in trade.SERIES.values() if s.table == table]
        dimensions = []
        for i in range(len(specs[0].members)):
            members = {s.members[i]: s.labels[i] for s in specs}
            dimensions.append(dict(dimensionPositionId=i+1, member=[
                dict(memberId=member, memberNameEn=label) for member, label in members.items()]))
        cubes.append(dict(productId=table, frequencyCode=specs[0].frequency, dimension=dimensions,releaseTime='2019-12-01T08:30'))
    vectors, levels = [], []
    for key, spec in trade.SERIES.items():
        vectors.append(dict(productId=spec.table, coordinate=trade.coordinate(spec.members),
            vectorId=spec.vector, frequencyCode=spec.frequency, scalarFactorCode=spec.scale,
            memberUomCode=81, terminated=0, SeriesTitleEn=';'.join(spec.labels)))
        value = {'exports_real':200,'gdp_real':1000,'exports_nominal':400,'gdp_nominal':1500,
                 'equipment_real':100,'equipment_nominal':300,'fx_old':1.5,'fx_new':1.2}[key]
        rows = [dict(refPer=p,refPerRaw=p,value=Decimal(str(value)),decimals=spec.decimals,
            frequencyCode=spec.frequency,scalarFactorCode=spec.scale,symbolCode=0,
            securityLevelCode=0,statusCode=0,releaseTime='2019-12-01T08:30') for p in spec.periods]
        levels.append(dict(productId=spec.table,coordinate=trade.coordinate(spec.members),
                           vectorId=spec.vector,vectorDataPoint=rows))
    return dict(cubes=cubes,vectors=vectors,levels=levels[:-2],fx_old=levels[-2:-1],fx_new=levels[-1:])


class TradeTests(unittest.TestCase):
    def test_calendar_units_and_independent_ratios(self):
        data = fixture()
        panel = trade._read(data.__getitem__)
        self.assertTrue(all(len(v)==(99 if k=='cad_per_usd' else 95) for k,v in panel.items()))
        self.assertEqual(list(panel['exports_real'])[0], '1996Q1')
        self.assertEqual(list(panel['exports_real'])[-1], '2019Q3')
        self.assertEqual(panel['exports_real']['1997Q1'], 200)
        self.assertAlmostEqual(panel['export_share']['1997Q1'], 4/15)
        self.assertEqual(panel['equipment_relative_price']['1997Q1'], 2)
        self.assertEqual(panel['cad_per_usd']['2016Q4'], 1.5)
        self.assertEqual(panel['cad_per_usd']['2017Q1'], 1.2)

    def test_three_month_mean(self):
        data=fixture()
        fx=data['fx_new'][0]['vectorDataPoint']
        for row,v in zip(fx[:3], (1,2,6)):row['value']=Decimal(v)
        self.assertEqual(trade._read(data.__getitem__)['cad_per_usd']['2017Q1'],3)

    def test_adversarial_values_and_metadata(self):
        for mutate in (
            lambda d:d['levels'][0]['vectorDataPoint'].pop(),
            lambda d:d['levels'][0]['vectorDataPoint'].append(copy.deepcopy(d['levels'][0]['vectorDataPoint'][0])),
            lambda d:d['levels'][0]['vectorDataPoint'][0].update(refPer='2020-01-01'),
            lambda d:d['levels'][0]['vectorDataPoint'][0].update(scalarFactorCode=0),
            lambda d:d['levels'][0]['vectorDataPoint'][0].update(symbolCode=1),
            lambda d:d['levels'][0]['vectorDataPoint'][0].update(value=Decimal('NaN')),
            lambda d:d['vectors'][0].update(memberUomCode=270),
            lambda d:d['cubes'][0]['dimension'][0]['member'][0].update(memberNameEn='Wrong'),
            lambda d:d['fx_new'][0]['vectorDataPoint'].pop(),
        ):
            with self.subTest(mutation=mutate):
                data=fixture();mutate(data)
                with self.assertRaises(ValueError):trade._read(data.__getitem__)

    def test_offline_fingerprint_and_timezone(self):
        data=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); manifest={}
            for name,request in trade.REQUESTS.items():
                rows=[dict(status='SUCCESS',object=dict(responseStatusCode=0,**obj)) for obj in data[name]]
                raw=json.dumps(rows,default=float).encode()
                (folder/(name+'.json')).write_bytes(raw)
                manifest[name]=trade.wds._identity(request,raw)|{'retrieved_utc':'2026-01-01T00:00:00+00:00'}
            (folder/'capture.json').write_text(json.dumps(manifest))
            self.assertEqual(trade.load(folder)['cad_per_usd']['1997Q1'],1.5)
            manifest['levels']['retrieved_utc']='2026-01-01T00:00:00'
            (folder/'capture.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'time zone'):trade.load(folder)
            manifest['levels']['retrieved_utc']='2026-01-01T00:00:00+00:00'
            (folder/'capture.json').write_text(json.dumps(manifest))
            (folder/'levels.json').write_bytes((folder/'levels.json').read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'fingerprint'):trade.load(folder)


if __name__=='__main__':unittest.main()
