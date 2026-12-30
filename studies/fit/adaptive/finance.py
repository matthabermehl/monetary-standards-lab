"""Bounded, revised-data corporate financial capture; no post-2019Q3 values."""
import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from statistics import mean, median

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds

TABLE = 33100007
UNIT = 'millions of current Canadian dollars'
PERIODS = tuple(f'{y}-{m:02d}-01' for y in range(1999, 2020)
                for m in (1, 4, 7, 10) if (y, m) <= (2019, 7))
SECTORS = {
    'nonfinancial': (2, 'Total, non-financial industries (excluding management of companies and enterprises)'),
    'extraction': (28, 'Oil and gas extraction and support activities'),
    'construction': (7, 'Construction'),
    'manufacturing': (8, 'Manufacturing'),
    'transportation': (11, 'Transportation and warehousing'),
}
MEASURES = {
    'assets': (1, 'Total assets'), 'cash': (2, 'Cash and deposits'),
    'liabilities': (14, 'Total liabilities'), 'borrowings': (23, 'Borrowings'),
    'equity': (33, 'Total, equity'), 'revenue': (45, 'Operating revenue'),
    'operating_profit': (74, 'Operating profit or loss'),
    'interest': (77, 'Interest expense on borrowing'),
}
# In MEASURES insertion order. Exact identities resolved from publisher metadata.
VECTORS = {
    'nonfinancial': (634674, 634675, 634712, 634717, 634727, 634687, 634702, 634704),
    'extraction': (26619071, 26619072, 26619084, 26619089, 26619099, 26619105, 26619120, 26619122),
    'construction': (635268, 635269, 635306, 635311, 635321, 635281, 635296, 635298),
    'manufacturing': (635367, 635368, 635405, 635410, 635420, 635380, 635395, 635397),
    'transportation': (635664, 635665, 635702, 635707, 635717, 635677, 635692, 635694),
}
SPECS = {(sector, key): (vector, (1, member, measure), ('Canada', label, title))
         for sector, (member, label) in SECTORS.items()
         for (key, (measure, title)), vector in zip(MEASURES.items(), VECTORS[sector], strict=True)}
REQUESTS = {
    'cube': (WDS + 'getCubeMetadata', [{'productId': TABLE}]),
    'vectors': (WDS + 'getSeriesInfoFromCubePidCoord',
                [{'productId': TABLE, 'coordinate': coordinate(ids)} for _, ids, _ in SPECS.values()]),
    'levels': (WDS + 'getDataFromVectorByReferencePeriodRange?vectorIds=' +
               ','.join(str(v) for v, _, _ in SPECS.values()) +
               '&startRefPeriod=1999-01-01&endReferencePeriod=2019-07-01', None),
}
RATIO_NAMES = ('cash_to_revenue', 'borrowings_to_revenue', 'interest_coverage',
               'borrowings_to_equity', 'liabilities_to_assets', 'operating_margin')


def points(rows, expected):
    """Retain published A–D quality marks, reject missing/suppressed/nonfinite rows."""
    result = {}
    for row in rows:
        p = row['refPer']
        raw = row.get('refPerRaw', p)
        if (p not in expected or p in result or p[:4] != raw[:4]
                or (int(p[5:7])-1)//3 != (int(raw[5:7])-1)//3):
            raise ValueError('duplicate, wrong or out-of-window financial period')
        if ((row['frequencyCode'], row['scalarFactorCode'], row['decimals'],
             row['symbolCode'], row['securityLevelCode']) != (9, 6, 0, 0, 0)
                or row['statusCode'] not in (0, 3, 4, 5, 6)):
            raise ValueError('unusable financial unit, precision, symbol, security or status')
        value = row['value']
        if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
            raise ValueError('invalid financial numeric value')
        if value != Decimal(value).quantize(Decimal(1)):
            raise ValueError('unexpected fractional million')
        if datetime.fromisoformat(row['releaseTime']).date() < datetime.fromisoformat(p).date():
            raise ValueError('financial release before reference period')
        result[p] = Decimal(value)
    if set(result) != set(expected):
        raise ValueError('incomplete financial historical slice')
    return result


def ratios(row):
    def div(a, b):
        return float(row[a] / row[b]) if row[b] != 0 else None
    return {'cash_to_revenue': div('cash', 'revenue'),
            'borrowings_to_revenue': div('borrowings', 'revenue'),
            'interest_coverage': div('operating_profit', 'interest'),
            'borrowings_to_equity': div('borrowings', 'equity'),
            'liabilities_to_assets': div('liabilities', 'assets'),
            'operating_margin': div('operating_profit', 'revenue')}


def transform(levels):
    quarterly, annual, summaries = {}, {}, {}
    for sector, records in levels.items():
        quarterly[sector] = {}
        annual[sector] = {}
        for period, row in records.items():
            q = f'{period[:4]}-Q{(int(period[5:7])-1)//3+1}'
            quarterly[sector][q] = {k: float(v) for k, v in row.items()} | ratios(row)
        for year in range(1999, 2019):
            rows = [records[f'{year}-{m:02d}-01'] for m in (1, 4, 7, 10)]
            row = {key: sum(r[key] for r in rows) if key in ('revenue', 'operating_profit', 'interest')
                   else rows[-1][key] for key in MEASURES}
            annual[sector][str(year)] = {k: float(v) for k,v in row.items()} | ratios(row)
        training = [row for year, row in annual[sector].items() if int(year) <= 2013]
        summaries[sector] = {'years': 15, 'first': '1999', 'last': '2013',
                             'mean': {}, 'median': {}}
        for key in RATIO_NAMES:
            values = [row[key] for row in training]
            # A 15-year profile must not silently drop a zero-denominator year.
            summaries[sector]['mean'][key] = mean(values) if None not in values else None
            summaries[sector]['median'][key] = median(values) if None not in values else None
    return {'unit': UNIT, 'quarterly': quarterly, 'annual': annual,
            'training_summary': summaries,
            'missing_years': ['1997', '1998'], 'vintage': 'revised historical replay',
            'extraction_scope': 'NAICS 211 and 213 including support activities; not pure extraction'}


def _read(get):
    cubes, vectors = get('cube'), get('vectors')
    if len(cubes) != 1 or len(vectors) != len(SPECS):
        raise ValueError('unexpected corporate financial metadata count')
    cube = cubes[0]
    if cube['cubeTitleEn'] != 'Quarterly balance sheet and income statement, by industry, inactive':
        raise ValueError('changed corporate financial cube title')
    notes = {r['footnoteId']: r['footnotesEn'] for r in cube['footnote']
             if r['link']['dimensionPositionId'] == 0}
    for key, literal in ((19, 'Starting in the first quarter of 2011'),
                         (21, '2012 North American Industry Classification System'),
                         (23, 'As of January 1, 2019, a new accounting standard on Leases')):
        if literal not in notes.get(key, ''):
            raise ValueError('changed corporate financial accounting/classification metadata')
    for key, (vector, ids, labels) in SPECS.items():
        resolve_wds((str(key), TABLE, vector, ids, labels, 9, 6, 81, UNIT), cubes, vectors)
    objects = get('levels')
    if len(objects) != len(SPECS):
        raise ValueError('unexpected financial series count')
    levels = {sector: {p: {} for p in PERIODS} for sector in SECTORS}
    quality = {}
    for (sector, key), (vector, ids, _) in SPECS.items():
        record = unique(objects, lambda r: r['vectorId'] == vector)
        if (record['productId'], record['coordinate']) != (TABLE, coordinate(ids)):
            raise ValueError('changed financial level identity')
        for period, value in points(record['vectorDataPoint'], PERIODS).items():
            if key != 'operating_profit' and value < 0:
                raise ValueError('negative financial stock/denominator')
            levels[sector][period][key] = value
        quality[sector + '.' + key] = {r['refPer']: r['statusCode'] for r in record['vectorDataPoint']}
    # Published assets, liabilities and equity do not always balance exactly.
    # Preserve the discrepancy rather than rewriting any observed amount.
    residuals = {}
    for sector, records in levels.items():
        for p, row in records.items():
            residuals[sector + '.' + p] = float(row['assets'] - row['liabilities'] - row['equity'])
            if row['revenue'] <= 0 or row['assets'] <= 0:
                raise ValueError('nonpositive financial scale denominator')
    result = transform(levels)
    result['balance_sheet_residual_millions'] = residuals
    result['quality_status_codes'] = quality
    return result


def capture(folder: Path):
    return wds.capture(folder, REQUESTS, _read)


def load(folder: Path):
    """Hash-verify and read annual/Q1–Q3 2019 data; fits use only 1999–2013."""
    wds.outside_repository(folder)
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    print(json.dumps(load(args.folder)['training_summary'], indent=2))


if __name__ == '__main__':
    main()
