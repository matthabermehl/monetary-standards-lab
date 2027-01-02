"""Canadian first GDP prints, independently scored by release family."""
from bisect import bisect_left
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys

from studies.fit.pulse.returns import market


def event(days, x, y, target, cutoff, release, actual, proxy):
    t = date.fromisoformat(release)
    if date.fromisoformat(cutoff) >= t:
        raise ValueError('proxy unavailable before release')
    i = bisect_left(days, t)
    if i < 21 or i + 23 >= len(days):
        return None
    if days[i] != t:
        raise ValueError('missing release close')

    def interval(a, b):
        return dict(start=str(days[a]), end=str(days[b]),
                    stock=x[b]/x[a]-1, bond=y[b]/y[a]-1)

    return dict(target=target, cutoff=cutoff, release=release, actual=actual, proxy=proxy,
                growth=int(actual > 0), surprise=int(actual > proxy),
                before=interval(i-21, i-1), reaction=interval(i-1, i),
                first=interval(i+1, i+21), third=interval(i+3, i+23))


def edge(row, bp):
    c = bp / 10000
    return 10000 * ((1 + row['stock']) * ((1-c)/(1+c))**2 - (1 + row['bond']))


def independent(rows):
    kept = []
    for row in rows:
        if not kept or row['start'] >= kept[-1]['end']:
            kept.append(row)
    return kept


def paired(rows, bp):
    returns = [edge(r, bp) for r in rows]
    s = [r['surprise'] for r in rows]
    g = [r['growth'] for r in rows]
    a = mean(v*w for v, w in zip(returns, s))
    b = mean(v*w for v, w in zip(returns, g))
    return dict(surprise_vs_bond=a, growth_vs_bond=b, vs_growth=a-b,
                vs_matched=a-mean(s)*mean(returns),
                vs_static_matched=a-mean(s)*mean(edge(r, 0) for r in rows))


def band(rows, bp):
    years = sorted({r['release'][:4] for r in rows})
    totals = []
    for y in years:
        group = [r for r in rows if r['release'][:4] == y]
        totals.append((sum(edge(r, bp)*(r['surprise']-r['growth']) for r in group), len(group)))
    rng = Random(26)
    draws = []
    for _ in range(5000):
        v, n = zip(*rng.choices(totals, k=len(years)))
        draws.append(sum(v)/sum(n))
    draws.sort()
    return dict(years=years, interval=[draws[125], draws[4874]],
                omit_year={y: paired([r for r in rows if r['release'][:4] != y], bp)['vs_growth']
                           for y in years})


def score(events, key):
    rows = [dict(**e[key], release=e['release'], surprise=e['surprise'], growth=e['growth'])
            for e in events]
    kept = independent(rows)
    delayed = key in ('first', 'third')
    bp = 10 if delayed else 0
    result = dict(n=len(rows), differences=sum(r['growth'] != r['surprise'] for r in rows),
                  overlap_pairs=sum(a['end'] > b['start'] for i, a in enumerate(rows)
                                    for b in rows[i+1:]),
                  nonoverlap=dict(n=len(kept), **paired(kept, bp)),
                  costs={str(c): paired(rows, c) for c in ([0, 10, 25] if delayed else [0])},
                  **band(rows, bp))
    for rule in ('growth', 'surprise'):
        signed = [(edge(r, 0)*(2*r[rule]-1), r['release']) for r in rows]
        result[rule] = dict(equity=sum(r[rule] for r in rows),
                            hits=sum(v > 0 for v, _ in signed),
                            misses=[t for v, t in signed if v < 0],
                            worst=min(signed),
                            spread_bp={w: mean(edge(r, 0) for r in rows if r[rule] == w)
                                       for w in (0, 1)})
    return result


def run(folder):
    m = folder/'advance/report.json'
    q = folder/'nowcast/history.json'
    prices = folder/'returns'
    days, x, *_ = market(prices, 'XIU')
    other, y, *_ = market(prices, 'XSB')
    if days != other:
        raise ValueError('calendar mismatch')
    files = [m, q, *(prices/name for name in
                     ('XIU-full.json', 'XSB-full.json', 'xiu.xls', 'xsb.xls', 'xiu.html'))]
    result = dict(inputs={str(p.relative_to(folder)): sha256(p.read_bytes()).hexdigest()
                          for p in files})
    monthly = [(r['target'], r['published'], r['released'], r['actual'], r['advance'])
               for r in json.loads(m.read_text())['rows']
               if r['kind'] in ('numeric', 'manual') and r['released']]
    quarterly = [(r['target'], r['cutoff'], r['release'], r['actual'], r['estimate'])
                 for r in json.loads(q.read_text()) if r['stage'] == 2]
    for family, candidates in [('monthly', monthly), ('quarterly', quarterly)]:
        events, skipped = [], []
        for args in candidates:
            e = event(days, x, y, *args)
            if e is None:
                skipped.append(args[2])
            else:
                events.append(e)
        dates = [e['release'] for e in events]
        if dates != sorted(set(dates)):
            raise ValueError('duplicate or unordered releases')
        result[family] = dict(events=events, outside_window=skipped,
                              **{k: score(events, k) for k in ('before','reaction','first','third')})
    return result


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])), allow_nan=False, indent=2))
