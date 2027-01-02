"""Retrospective first-public-date Canadian policy event study. See policy.md."""
from datetime import date
import json
from pathlib import Path
from statistics import correlation, mean
import sys

from studies.fit.pulse import returns, surprises


def decisions(rows):
    actual, latest = {}, {}
    for r in rows:
        day = r['released']
        if r['metric'] != 'rate' or not day:
            continue
        if actual.setdefault(day, r['actual']) != r['actual']:
            raise ValueError('conflicting decisions')
        if r['published'] < day and (day not in latest or latest[day]['published'] < r['published']):
            latest[day] = r
    events = []
    previous = None
    for day, target in sorted(actual.items()):
        if day in latest:
            r = latest[day]
            events.append(dict(released=day, published=r['published'], modified=r['modified'],
                               issue=r['issue'], median_pct=r['median'], target_pct=target,
                               surprise=round(100*(target-r['median']), 8),
                               change=round(100*(target-previous), 8), level=100*(target-2)))
        previous = target
    return events


def windows(events, days, stock, bond, delay):
    result = []
    for event in events:
        i = days.index(date.fromisoformat(event['released']))
        start, end = (i+delay, i+delay+20) if delay else (i-1, i)
        if start < 0 or end >= len(days):
            continue
        x, y = [10000*(p[end]/p[start]-1) for p in (stock, bond)]
        result.append(dict(**event, entry=str(days[start]), exit=str(days[end]),
                           XIU=x, XSB=y, spread=x-y))
    return result


def signal(rows, key):
    values = [r[key] for r in rows]
    spread = [r['XIU']-r['XSB'] for r in rows]
    tilts = [.5 if v < 0 else -.5 if v > 0 else 0 for v in values]
    active = sum(t != 0 for t in tilts)
    edge = [t*s for t, s in zip(tilts, spread, strict=True)]
    hits = sum(e > 0 for e in edge)
    return dict(active=active, hits=hits, negative=sum(v < 0 for v in values),
                accuracy=(hits + .5*edge.count(0))/len(rows),
                mean_stock_weight=.5+mean(tilts),
                gross_vs_matched_bp=mean(edge)-mean(tilts)*mean(spread),
                net_vs_balanced_bp={str(c): mean(edge)-2*c*active/len(rows) for c in (0, 10, 25)},
                correlations={k: correlation(values, v) if len(set(values)) > 1 and len(set(v)) > 1
                              else None for k, v in [('spread', spread),
                                                     ('XIU', [r['XIU'] for r in rows]),
                                                     ('XSB', [r['XSB'] for r in rows])]})


def score(rows):
    x, y = [mean(r[k] for r in rows) for k in ('XIU', 'XSB')]
    return dict(n=len(rows), XIU=x, XSB=y, balanced=(x+y)/2,
                **{k: signal(rows, k) for k in ('surprise', 'change', 'level')})


def audit(rows):
    kept = []
    for r in rows:
        if not kept or r['entry'] >= kept[-1]['exit']:
            kept.append(r)
    strict = [r for r in rows if r['modified'] < r['released']]
    years = sorted({r['released'][:4] for r in rows})
    active_issues = sorted({r['issue'] for r in rows if r['surprise']})
    different = [r['released'] for r in rows if
                 (r['surprise'] > 0) - (r['surprise'] < 0) != (r['change'] > 0) - (r['change'] < 0)]
    return dict(events=rows, all=score(rows), active_issues=active_issues,
                different_from_change=different, strict_dates=[r['released'] for r in strict],
                nonoverlap=score(kept), excluded=[r['released'] for r in rows if r not in kept],
                omit_year={year: score([r for r in rows if not r['released'].startswith(year)])
                           for year in years})


def run(root):
    archive, prices = root/'surprises', root/'returns'
    survey = json.loads((archive/'summary.json').read_text())
    if survey != surprises.replay(archive):
        raise ValueError('survey summary differs from archive')
    events = decisions(survey['rows'])
    inputs = {p.name: surprises.digest(p) for p in
              [archive/'summary.json', *(prices/f for f in ('XIU-full.json', 'XSB-full.json',
                                                           'xiu.xls', 'xsb.xls', 'xiu.html'))]}
    days, stock, _, _ = returns.market(prices, 'XIU')
    other, bond, _, _ = returns.market(prices, 'XSB')
    if days != other:
        raise ValueError('mismatched trading calendars')
    return dict(inputs=inputs, last_close=str(days[-1]), decisions=len(events),
                **{name: audit(windows(events, days, stock, bond, delay))
                   for name, delay in [('reaction', 0), ('first', 1), ('third', 3)]})


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
