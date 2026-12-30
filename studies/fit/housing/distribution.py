"""Bounded Canadian distribution benchmarks for retrospective housing diagnostics."""
from argparse import ArgumentParser
from decimal import Decimal
import json
from pathlib import Path
from statistics import mean

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec
from studies.fit.labour import wds


TABLES = {'dhea': 36100660, 'sfs': 11100057, 'shs': 11100223}
UNITS = {'dhea': 'millions of current CAD', 'sfs': 'millions of 2023 CAD',
         'shs': 'current CAD per household'}
TITLES = {
    'dhea': 'Distributions of household economic accounts, wealth, by characteristic, Canada, quarterly',
    'sfs': ('Assets and debts by after-tax income quintile, Canada, provinces and selected census '
            'metropolitan areas, Survey of Financial Security'),
    'shs': 'Household spending by household income quintile, Canada, regions and provinces',
}
GROUPS = ('all', 'q1', 'q2', 'q3', 'q4', 'q5')
ORDINALS = ('Lowest', 'Second', 'Third', 'Fourth', 'Highest')
BOTTOM, TOP = GROUPS[1:4], GROUPS[4:]
REQUEST_DATES = {
    'dhea': ('2014-10-01',) + tuple(f'{year}-{month:02d}-01' for year in range(2015, 2020)
                                  for month in (1, 4, 7, 10) if (year, month) < (2019, 10)),
    'sfs': ('2016-01-01',),
    'shs': ('2017-01-01',),
}
# Table 1.1 of CRTC's Communications Monitoring Report 2019, same SHS strata.
SHS_GROSS = dict(zip(GROUPS[1:], (19852, 44725, 70794, 107287, 208203), strict=True))
CRTC = 'https://publications.gc.ca/collections/collection_2019/crtc/BC9-9-2019-eng.pdf#page=37'


def _specs():
    dhea_groups = ('All households', *(f'{label} income quintile' for label in ORDINALS))
    sfs_groups = ('Total, all after-tax income quintiles', *(f'{label} after-tax income quintile'
                  for label in ('Lowest', 'Second', 'Middle', 'Fourth', 'Highest')))
    return {
        'dhea': {
            key: {group: Spec(TABLES['dhea'], (1, 1, i + 1, member),
                              ('Canada', 'Value', dhea_groups[i], label), vector=base + 33*i)
                  for i, group in enumerate(GROUPS)}
            for key, member, label, base in (
                ('real_estate', 6, 'Real estate', 1277967910),
                ('mortgage_debt', 9, 'Mortgage liabilities', 1277967913),
                ('net_worth', 11, 'Net worth (wealth)', 1277967915),
            )
        },
        'sfs': {
            key: {group: Spec(TABLES['sfs'], (1, member, i + 1, 1, 1),
                              ('Canada', label, sfs_groups[i], 'Total values', 'Estimate'),
                              18, 6, 449, base + 18*i)
                  for i, group in enumerate(GROUPS)}
            for key, member, label, base in (
                ('real_estate', 28, 'Real estate', 1230984176),
                ('mortgage_debt', 19, 'Mortgage debt', 115057452),
                ('deposits', 6, 'Deposits in financial institutions', 115056048),
                ('net_worth', 27, 'Net worth (total assets less total debt)', 115058316),
            )
        },
        'shs': {
            key: {group: Spec(TABLES['shs'], (1, 1, i + 2, member),
                              ('Canada', 'Average expenditure per household', ORDINALS[i] + ' quintile', label),
                              12, 0, 81, base + stride*i)
                  for i, group in enumerate(GROUPS[1:])}
            for key, member, label, base, stride in (
                ('tax', 40, 'Income taxes', 54529989, 42),
                ('rent', 53, 'Rent', 64472934, 273),
                ('mortgage', 57, 'Mortgage paid for owned living quarters', 64472938, 273),
            )
        },
    }


SERIES = _specs()


def _all_specs(source):
    return [spec for groups in SERIES[source].values() for spec in groups.values()]


def _bounded(source):
    vector_ids = ','.join(str(spec.vector) for spec in _all_specs(source))
    dates = REQUEST_DATES[source]
    return (WDS + f'getDataFromVectorByReferencePeriodRange?vectorIds={vector_ids}'
            f'&startRefPeriod={dates[0]}&endReferencePeriod={dates[-1]}', None)


REQUESTS = {
    'cubes': (WDS + 'getCubeMetadata', [{'productId': pid} for pid in TABLES.values()]),
    'vectors': (WDS + 'getSeriesInfoFromCubePidCoord',
                [{'productId': spec.table, 'coordinate': coordinate(spec.members)}
                 for source in TABLES for spec in _all_specs(source)]),
} | {key: _bounded(key) for key in TABLES}


def _points(spec, observations, dates):
    values = {}
    for row in observations:
        date = row['refPer']
        if date not in dates or date in values or row['refPerRaw'] != date:
            raise ValueError(f'unexpected or duplicate reference period for vector {spec.vector}')
        fields = ('frequencyCode', 'scalarFactorCode', 'symbolCode', 'securityLevelCode')
        if tuple(row[key] for key in fields) != (spec.frequency, spec.scale, 0, 0):
            raise ValueError(f'unexpected observation metadata for vector {spec.vector} at {date}')
        value, status = row['value'], row['statusCode']
        if spec.table == TABLES['dhea'] and date[5:7] != '10':
            if value is not None or status != 1:
                raise ValueError(f'recheck DHEA subannual coverage for vector {spec.vector} at {date}')
            values[date] = None
            continue
        if (status != 0 or type(value) not in (int, Decimal) or not Decimal(value).is_finite()
                or value != int(value)):
            raise ValueError(f'unusable observation for vector {spec.vector} at {date}')
        values[date] = int(value)
    if set(values) != set(dates):
        raise ValueError(f'missing reference period for vector {spec.vector}')
    return values


def _percent(numerator, denominator):
    if denominator <= 0:
        raise ValueError('nonpositive Canadian aggregate in share denominator')
    return 100 * numerator / denominator


def _wealth(rows):
    all_values = rows['all']
    # Sum the component levels before taking ratios. Published CAD millions are rounded.
    for measure, total in all_values.items():
        if abs(sum(rows[g][measure] for g in GROUPS[1:]) - total) > 3:
            raise ValueError(f'income quintile levels do not reconcile with Canada for {measure}')
    for row in rows.values():
        row['real_estate_equity'] = row['real_estate'] - row['mortgage_debt']
        if 'deposits' in row:
            row['equity_plus_deposits'] = row['real_estate_equity'] + row['deposits']
    groups = {'bottom_three': BOTTOM, 'top_two': TOP}
    return {'quintile_values_cad_millions': rows} | {
        f'{name}_share_pct': {measure: _percent(sum(rows[g][measure] for g in quintiles), total)
                             for measure, total in all_values.items()}
        for name, quintiles in groups.items()
    }


def _after_payments(gross, tax, rent, mortgage):
    if min(tax, rent, mortgage) < 0:
        raise ValueError('negative tax, rent or mortgage payment in SHS estimate')
    net = gross - tax
    return {
        'gross_income': gross, 'income_tax': tax, 'rent': rent, 'mortgage_payment': mortgage,
        'after_tax_income': net, 'after_tax_and_rent': net - rent,
        'after_tax_and_full_payments': net - rent - mortgage,
        'full_payments_to_after_tax_pct': _percent(rent + mortgage, net),
    }


def _spending(rows):
    values = {group: _after_payments(SHS_GROSS[group], **row) for group, row in rows.items()}
    groups = {'bottom_three': BOTTOM, 'top_two': TOP}
    return {
        'quintile_values': values, 'income_source': CRTC,
        **{f'{name}_average': _after_payments(mean(SHS_GROSS[g] for g in quintiles), **{
            key: mean(rows[g][key] for g in quintiles) for key in ('tax', 'rent', 'mortgage')})
           for name, quintiles in groups.items()},
    }


def _read(get):
    cubes, vectors = get('cubes'), get('vectors')
    if len(cubes) != len(TABLES) or len(vectors) != sum(len(_all_specs(k)) for k in TABLES):
        raise ValueError('unexpected count of Canadian distribution metadata entries')
    report = {}
    for key, table in TABLES.items():
        cube = unique(cubes, lambda row: int(row['productId']) == table)
        if cube['cubeTitleEn'] != TITLES[key]:
            raise ValueError('changed Statistics Canada distribution table title')
        unit = UNITS[key]
        objects = get(key)
        if len(objects) != len(_all_specs(key)):
            raise ValueError(f'unexpected count of Canadian distribution series for {key}')
        dates = REQUEST_DATES[key]
        rows = {date: {} for date in dates if key != 'dhea' or date[5:7] == '10'}
        for metric, groups in SERIES[key].items():
            for group, spec in groups.items():
                resolve_wds((metric, table, spec.vector, spec.members, spec.labels, spec.frequency,
                             spec.scale, spec.uom, unit), cubes, vectors)
                item = unique(objects, lambda row: row['vectorId'] == spec.vector)
                if (item['productId'], item['coordinate']) != (table, coordinate(spec.members)):
                    raise ValueError(f'changed observation identity for vector {spec.vector}')
                observations = _points(spec, item['vectorDataPoint'], dates)
                for date, values in rows.items():
                    values.setdefault(group, {})[metric] = observations[date]
        summarize = _spending if key == 'shs' else _wealth
        report[key] = {
            'source': f'https://doi.org/10.25318/{table}01-eng',
            'unit': unit,
            'results': {date[:4] + ('Q4' if key == 'dhea' else ''): summarize(values)
                        for date, values in rows.items()},
        }
    return report


def capture(folder: Path):
    """Fetch the date-bounded observations and record publisher responses outside Git."""
    return wds.capture(folder, REQUESTS, _read, allow_existing=True)


def load(folder: Path):
    """Verify and replay the private capture into a JSON-compatible report."""
    wds.outside_repository(folder)
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--replay', action='store_true')
    args = parser.parse_args()
    result = load(args.folder) if args.replay else capture(args.folder)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
