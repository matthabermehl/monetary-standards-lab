"""Post-publication Canadian ETF returns after monthly COA pricing errors."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys

from studies.fit.pulse import pricing, returns
from . import policy


def events(rows, index):
    first = {}
    for day in sorted(index):
        first.setdefault(day[:7], day)
    months, result = set(), []
    for r in rows:
        if r['lead'] != 1 or 'realized' not in r:
            continue
        if r['month'] in months:
            raise ValueError('duplicate reference month')
        months.add(r['month'])
        a, b = first[r['origin'][:7]], r['start']
        prior = pricing.annualized(index[a], index[b], (date.fromisoformat(b)-date.fromisoformat(a)).days)
        result.append(dict(**r, released=r['expiry'], prior_pct=prior,
                           surprise=100*(r['realized']-r['implied']),
                           change=100*(r['realized']-prior), level=100*(r['realized']-2)))
    return sorted(result, key=lambda r: r['released'])


def audit(rows):
    kept = []
    for r in rows:
        if not kept or r['entry'] >= kept[-1]['exit']:
            kept.append(r)
    years = sorted({r['released'][:4] for r in rows})
    active = [r for r in rows if r['volume'] > 0]
    return dict(events=rows, all=policy.score(rows), positive_volume=policy.score(active),
                nonoverlap=policy.score(kept), dropped=[r['month'] for r in rows if r not in kept],
                disagree=[r['month'] for r in rows if r['surprise']*r['change'] < 0],
                omit_year={y: policy.score([r for r in rows if r['released'][:4] != y]) for y in years})


def run(root):
    archive, prices = root/'pricing', root/'returns'
    report = json.loads((archive/'report.json').read_bytes())
    if report != json.loads(json.dumps(pricing.replay(archive))):
        raise ValueError('pricing report differs from raw reconstruction')
    observations = json.loads((archive/'bank.json').read_bytes())['observations']
    index = {r['d']: float(r[pricing.INDEX]['v']) for r in observations
             if r.get(pricing.INDEX, {}).get('v') is not None}
    releases = events(report['rows'], index)
    days, x, _, _ = returns.market(prices, 'XIU')
    other, y, _, _ = returns.market(prices, 'XSB')
    if days != other:
        raise ValueError('different ETF trading calendars')
    third = policy.windows(releases, days, x, y, 3)
    common = {r['month'] for r in third}
    first = policy.windows([r for r in releases if r['month'] in common], days, x, y, 1)
    paths = [archive/'report.json', *(prices/f for f in
                                     ('XIU-full.json', 'XSB-full.json', 'xiu.xls', 'xsb.xls', 'xiu.html'))]
    return dict(inputs={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                last_close=str(days[-1]), excluded=[r['month'] for r in releases if r['month'] not in common],
                first=audit(first), third=audit(third))


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
