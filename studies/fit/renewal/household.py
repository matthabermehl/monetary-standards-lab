"""Measure Canadian household deposits in quarters of expenditure through 2013Q4."""
import argparse
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
from statistics import median

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds

BALANCE_SHEET = 36100580
EXPENDITURE = 36100124
CHARTERED_BANKS = 10100116
CUBES = {
    BALANCE_SHEET: 'National Balance Sheet Accounts',
    EXPENDITURE: 'Detailed household final consumption expenditure, Canada, quarterly',
    CHARTERED_BANKS: 'Chartered bank assets and liabilities and monetary aggregates, month-end, '
                    'seasonally adjusted, Bank of Canada',
}
UNIT = 'millions of current Canadian dollars'
QUARTERS = tuple(f'{year}-{month:02d}-01' for year in range(1997, 2014) for month in (1, 4, 7, 10))
MONTHS = tuple(f'{year}-{month:02d}-01' for year in range(1997, 2014) for month in range(1, 13)
               if (year, month) >= (1997, 3))
DEPOSITS = {
    'total_currency_and_deposits': (62693934, 16, 'Total currency and deposits'),
    'canadian_currency_and_deposits': (62693935, 17, 'Canadian currency and deposits'),
    'foreign_currency_and_deposits': (62693936, 18, 'Foreign currency and deposits'),
}
SERIES = {
    key: (BALANCE_SHEET, vector, (1, 4, 1, member), ('Canada', 'Households', 'Market value', label), 9)
    for key, (vector, member, label) in DEPOSITS.items()
} | {
    'household_final_consumption_expenditure': (
        EXPENDITURE, 62700456, (1, 1, 1, 1),
        ('Canada', 'Current prices', 'Seasonally adjusted at quarterly rates',
         'Household final consumption expenditure'), 9),
    'chequable_deposits': (
        CHARTERED_BANKS, 41552802, (1, 65),
        ('Canada', 'Chartered bank deposits, personal, chequable'), 6),
}
RATIOS = {key: key + '_to_quarterly_expenditure' for key in (*DEPOSITS, 'chequable_deposits')}


def _range_request(frequency, start, end):
    vectors = ','.join(str(vector) for _, vector, _, _, code in SERIES.values() if code == frequency)
    return (WDS + f'getDataFromVectorByReferencePeriodRange?vectorIds={vectors}'
            f'&startRefPeriod={start}&endReferencePeriod={end}', None)


REQUESTS = {
    'cubes': (WDS + 'getCubeMetadata', [{'productId': pid} for pid in CUBES]),
    'vectors': (WDS + 'getSeriesInfoFromCubePidCoord',
                [{'productId': pid, 'coordinate': coordinate(ids)}
                 for pid, _, ids, _, _ in SERIES.values()]),
    'quarterly': _range_request(9, QUARTERS[0], QUARTERS[-1]),
    'monthly': _range_request(6, MONTHS[0], MONTHS[-1]),
}


def quarter_end_month(period):
    return f'{period[:4]}-{int(period[5:7]) + 2:02d}-01'


def _quarter(period):
    return f'{period[:4]}-Q{(int(period[5:7]) + 2) // 3}'


def _points(rows, frequency):
    expected = set(QUARTERS if frequency == 9 else MONTHS)
    values = {}
    for row in rows:
        period = row['refPer']
        if period not in expected or period in values:
            raise ValueError('duplicate or out-of-window household period')
        raw_period = quarter_end_month(period) if frequency == 9 else period
        if (row['refPerRaw'] != raw_period or row.get('refPer2') or row.get('refPerRaw2')
                or datetime.fromisoformat(row['releaseTime']).date() < date.fromisoformat(raw_period)):
            raise ValueError('wrong household raw period or release date')
        if (row['frequencyCode'], row['scalarFactorCode'], row['decimals'], row['symbolCode'],
                row['securityLevelCode'], row['statusCode']) != (frequency, 6, 0, 0, 0, 0):
            raise ValueError('unusable household unit, precision or observation status')
        value = row['value']
        if (type(value) not in (int, Decimal) or not Decimal(value).is_finite()
                or value < 0 or value != int(value)):
            raise ValueError('invalid household amount')
        values[period] = int(value)
    if values.keys() != expected:
        raise ValueError('incomplete household historical slice')
    return values


def _read(get):
    cubes, vectors = get('cubes'), get('vectors')
    if len(cubes) != len(CUBES) or len(vectors) != len(SERIES):
        raise ValueError('unexpected household metadata count')
    for product, title in CUBES.items():
        cube = unique(cubes, lambda row: int(row['productId']) == product)
        if cube['cubeTitleEn'] != title:
            raise ValueError('changed household cube title')
    source = {}
    for key, (pid, vector, ids, labels, frequency) in SERIES.items():
        source[key] = resolve_wds((key, pid, vector, ids, labels, frequency, 6, 81, UNIT), cubes, vectors)
    quarterly, monthly = get('quarterly'), get('monthly')
    if len(quarterly) != len(SERIES) - 1 or len(monthly) != 1:
        raise ValueError('unexpected household observation series count')
    levels = {}
    for key, (pid, vector, ids, _, frequency) in SERIES.items():
        record = unique(quarterly if frequency == 9 else monthly, lambda row: row['vectorId'] == vector)
        if (record['productId'], record['coordinate']) != (pid, coordinate(ids)):
            raise ValueError('changed household observation series identity')
        levels[key] = _points(record['vectorDataPoint'], frequency)

    results = {}
    for period in QUARTERS:
        row = {key: levels[key][period] for key in SERIES if key != 'chequable_deposits'}
        row['chequable_deposits'] = levels['chequable_deposits'][quarter_end_month(period)]
        expenditure = row['household_final_consumption_expenditure']
        if expenditure <= 0:
            raise ValueError('nonpositive quarterly household expenditure')
        if (row['total_currency_and_deposits'] != row['canadian_currency_and_deposits']
                + row['foreign_currency_and_deposits']):
            raise ValueError('household currency and deposits components do not add to total')
        results[_quarter(period)] = row | {ratio: row[key] / expenditure for key, ratio in RATIOS.items()}
    summary = {}
    for ratio in RATIOS.values():
        values = [row[ratio] for row in results.values()]
        summary[ratio] = {'min': min(values), 'median': median(values), 'max': max(values)}
    return {'sample': {'first': _quarter(QUARTERS[0]), 'last': _quarter(QUARTERS[-1]), 'quarters': len(QUARTERS)},
            'vintage': 'revised historical observations', 'level_unit': UNIT,
            'ratio_unit': 'quarters of household final consumption expenditure',
            'series': source, 'quarterly': results, 'training_summary': summary}


def capture(folder: Path):
    wds.capture(folder, REQUESTS, _read)
    return load(folder)


def load(folder: Path):
    """Validate a bounded WDS capture and return JSON-compatible stocks and ratios."""
    wds.outside_repository(folder)
    report = wds.replay(folder, REQUESTS, _read, require_timezone=True)
    manifest = json.loads((folder / 'capture.json').read_text())
    report['fingerprints'] = {key: manifest[key]['sha256'] for key in REQUESTS}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--offline', action='store_true', help='replay the verified capture without network access')
    args = parser.parse_args()
    print(json.dumps(load(args.folder) if args.offline else capture(args.folder), indent=2))


if __name__ == '__main__':
    main()
