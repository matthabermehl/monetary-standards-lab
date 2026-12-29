"""Regenerate the published diagnostics from complete, ordered experiment tables."""
import csv
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
import sys

from .runner import modules, verify


def rows(directory, name):
    with (directory / (name + '.csv')).open(encoding='utf-8', newline='') as inp:
        yield from csv.DictReader(inp)


def demographics(directory):
    totals = defaultdict(Counter)
    fields = ('fertility', 'migration', 'productivity', 'longevity', 'pension', 'housing', 'mortgage')
    for _, block in groupby(rows(directory, 'demography'), key=lambda r: tuple(r[k] for k in fields)):
        cases = {(row['money'], row['credit'], row['years']): row for row in block}
        if len(cases) != 27:
            raise ValueError('incomplete demographic comparison')
        for (standard, credit, years), a in cases.items():
            if standard != 'fiat':
                continue
            for other in ('btc', 'btc_backed'):
                b = cases[other, credit, years]
                for key in ('workers', 'retirees', 'real_output_index', 'real_output_per_capita_index',
                            'housing_shortfall_share', 'pension_unpaid_share'):
                    if a[key] != b[key]:
                        raise ValueError(f'common real path changed at {a["id"]}, {key}')
                delta = float(b['mortgage_service_share']) - float(a['mortgage_service_share'])
                label = 'same' if abs(delta) <= 1e-10 else ('higher' if delta > 0 else 'lower')
                if a['mortgage'] != 'fixed_nominal' and label != 'same':
                    raise ValueError('unexpected dependence on units')
                totals[other + '_' + a['mortgage']][label] += 1
                if a['mortgage'] == 'fixed_nominal':
                    peak = float(b['peak_mortgage_service_share']) - float(a['peak_mortgage_service_share'])
                    totals[other + '_fixed_peak']['same' if abs(peak) <= 1e-10 else
                                                   ('higher' if peak > 0 else 'lower')] += 1
                if a['mortgage'] == 'fixed_nominal' and float(a['fertility']) < 2.1:
                    totals[other + '_fixed_below_replacement'][label] += 1
    return totals


def summarize(directory):
    count = verify(directory, modules())
    plan = json.loads((directory / 'plan.json').read_text())
    results = json.loads((directory / 'complete.json').read_text())
    beliefs = list(rows(directory, 'expectations'))
    for row in beliefs:
        failed = json.loads(row['failure_histories'])
        if len(failed) != int(row['failed_pairs']):
            raise ValueError('lost failure record')
        for year in (1, 5, 10):
            unavailable = row[f'complete_pairs_y{year}'] != row['worlds']
            for arm in ('b', 'f', 'k', 'b_minus_f'):
                for metric in ('inflation', 'consumption', 'output'):
                    if unavailable != (row[f'{arm}_{metric}_y{year}'] == 'unavailable'):
                        raise ValueError('unpaired horizon')
    for name, arm, twin in (('credit', 'standard', 'fixed_twin'), ('liquidity', 'regime', 'fixed_conventional')):
        pairs = defaultdict(dict)
        for row in rows(directory, name):
            if row[arm] in ('btc', twin):
                fields = results['families'][name]
                key = tuple(row[k] for k in fields['conditions'] if k != arm)
                pairs[key][row[arm]] = tuple(row[k] for k in fields['outputs'])
        if not pairs or any(pair['btc'] != pair[twin] for pair in pairs.values()):
            raise ValueError('fixed-stock twin mismatch')
    return {
        'scope': 'Synthetic sensitivity cases. Counts are neither independent draws nor probabilities.',
        'rows': count, 'grid_sha256': plan['grid_sha256'],
        'files': {key: {k: part[k] for k in ('rows', 'sha256')}
                  for key, part in results['families'].items()},
        'verified_comparisons': ['matched fixed-base labels in bank and credit cases',
                                 'common physical and pension paths in demographic cases'],
        'expectation_rows_with_estimates': {
            str(y): sum(r[f'complete_pairs_y{y}'] == r['worlds'] for r in beliefs) for y in (1, 5, 10)},
        'expectation_row_world_pairs_stopped': sum(int(r['failed_pairs']) for r in beliefs),
        'anchor_bound_pairs': sum(int(r['bound_failures']) for r in beliefs),
        'mortgage_burden_compared_with_fiat': demographics(directory),
    }


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2, sort_keys=True))
