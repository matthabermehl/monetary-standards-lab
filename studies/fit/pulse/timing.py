"""Compare quarterly decisions at fixed monthly GDP information stages."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .returns import market, portfolio, run


def align(row, issue):
    if (not issue['release'] == row['previous_release'] <= row['cutoff'] < row['release']
            or issue['period'] != row['previous'] or issue['target'] != row['target']
            or issue['probabilities'] != row['matched']):
        raise ValueError('unavailable or inconsistent quarterly comparator')
    common = dict(period=row['previous'], target=row['target'], release=row['cutoff'],
                  state=issue['state'])
    return (dict(common, probabilities=row['probabilities']),
            dict(common, probabilities=row['matched']))


def march_stress(intervals, bp):
    """Post hoc, neutralize the entire holding window containing March 23, 2020."""
    x, y = [1.], [1.]
    for row in intervals:
        omit = row['entry'] <= '2020-03-23' < row['exit']
        for series, key in ((x, 'stock'), (y, 'bond')):
            series.append(series[-1] * (1 if omit else 1 + row[key]))
    n = len(intervals)
    w = [r['equity'] for r in intervals]
    choices = dict(signal=w, matched=[sum(w)/n]*n,
                   transition=[r['transition_equity'] for r in intervals])
    return {k: portfolio(x, y, list(range(n+1)), path, bp)['multiple']
            for k, path in choices.items()}


def compare(source, regime, folder):
    rows = json.loads(source.read_text())['rows']
    issues = {r['target']: r for r in json.loads(regime.read_text())['activity']['forecasts']}
    days, x, *_ = market(folder, 'XIU')
    other, y, *_ = market(folder, 'XSB')
    if days != other:
        raise ValueError('inconsistent calendars')
    files = [source, regime, *(folder / f for f in
                              ('XIU-full.json', 'XSB-full.json', 'xiu.xls', 'xsb.xls', 'xiu.html'))]
    result = dict(inputs={('conditional.json' if p == source else p.name):
                          sha256(p.read_bytes()).hexdigest() for p in files}, stages={})
    targets = sorted({row['target'] for row in rows})
    for stage in range(3):
        subset = [row for row in rows if row['stage'] == stage]
        if [r['target'] for r in subset] != targets or len(subset) < 2:
            raise ValueError('inconsistent or missing stage coverage')
        bridge, transition = zip(*(align(r, issues[r['target']]) for r in subset))
        scores = {}
        for delay in (3, 10):
            for cost in (0, 5, 10, 25):
                detail = (delay, cost) == (3, 10)
                trial = run(days, x, y, bridge, delay, cost, detail)
                control = run(days, x, y, transition, delay, cost, detail)
                trial['transition'] = control['signal']
                trial['transition_mix'] = control['matched']
                if detail:
                    for row, old in zip(trial['intervals'], control['intervals'], strict=True):
                        row['transition_equity'] = old['equity']
                    # A 2020 entry-year omission misses the December 2019 position.
                    trial['march_stress'] = march_stress(trial['intervals'], cost)
                scores[f'{delay}d-{cost}bp'] = trial
        result['stages'][stage] = scores
    return result


if __name__ == '__main__':
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))
