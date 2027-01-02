"""Single-account Canadian release replay. See portfolio.md."""
from bisect import bisect_left
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import sys

from studies.fit.pulse.returns import market

RULES = ('surprise', 'change', 'level')
END_BEFORE = '2026-11-30'


def votes(family, row):
    if family in ('policy', 'priced'):
        day = row['released']
        prior = row['published' if family == 'policy' else 'origin']
        values = [-row[k] for k in RULES]
    else:
        day, prior = row['release'], row['cutoff']
        actual = row['actual']
        values = [actual-row['proxy'], actual, actual]
    if prior >= day or not all(map(isfinite, values)):
        raise ValueError('invalid signal or late reference')
    return day, {k: 1 if v > 0 else 0 if v < 0 else .5
                 for k, v in zip(RULES, values, strict=True)}


def schedule(events, days, delay, start, stop):
    pending = {}
    for family, rows in events.items():
        for row in rows:
            day, weights = votes(family, row)
            i = days.index(day) + delay
            if i >= stop:
                continue
            updates = pending.setdefault(i, {})
            if family in updates:
                raise ValueError('duplicate release')
            updates[family] = dict(day=day, weights=weights)
    latest, result = {}, {}
    for i in sorted(set(pending) | {start}):
        latest.update(pending.get(i, {}))
        if i < start:
            continue
        if latest.keys() != events.keys():
            raise ValueError('missing initial vote')
        result[i] = dict(releases={k: v['day'] for k, v in
                                   (latest if i == start else pending[i]).items()},
                         targets={r: mean(v['weights'][r] for v in latest.values()) for r in RULES})
    return result


def rebalance(x, b, w, c):
    # Solve new wealth = old wealth minus fees on both absolute changes.
    sign = 1 if w*(x+b) >= x else -1
    new = (x+b+c*sign*(x-b))/(1+c*sign*(2*w-1))
    return w*new, (1-w)*new


def account(stock, bond, start, stop, targets, bp):
    c = bp/10000
    invested = 1/(1+c)
    x, b = invested*targets[start], invested*(1-targets[start])
    traded = invested
    peak, drawdown, exposure = 1, 0, []
    for i in range(start, stop):
        if i > start and i in targets:
            nx, nb = rebalance(x, b, targets[i], c)
            traded += abs(nx-x)+abs(nb-b)
            x, b = nx, nb
        exposure.append(x/(x+b))
        peak = max(peak, x+b)
        drawdown = min(drawdown, (x+b)/peak-1)
        x *= stock[i+1]/stock[i]
        b *= bond[i+1]/bond[i]
    traded += x+b
    cash = (x+b)*(1-c)
    return dict(net_return=cash-1, max_drawdown=min(drawdown, cash/peak-1),
                average_XIU=mean(exposure), initial_XIU=targets[start],
                traded_per_initial_dollar=traded, fees_per_initial_dollar=c*traded)


def compare(stock, bond, start, stop, plan, bp):
    def hold(w):
        return account(stock, bond, start, stop, {start: w}, bp)

    results = dict(equal=hold(.5), XIU=hold(1), XSB=hold(0))
    for rule in RULES:
        targets = {i: p['targets'][rule] for i, p in plan.items()}
        results[rule] = account(stock, bond, start, stop, targets, bp)
        # Hindsight diagnostic only. Buy-and-hold weights drift with relative prices.
        lo, hi = 0, 1
        for _ in range(40):
            mid = (lo+hi)/2
            if hold(mid)['average_XIU'] < results[rule]['average_XIU']:
                lo = mid
            else:
                hi = mid
        results['matched_'+rule] = hold((lo+hi)/2)
    return results


def run(root, prices):
    hashes, reports = {}, {}
    for name in ('growth', 'priced', 'policy'):
        raw = (root/name/'report.json').read_bytes()
        hashes[name+'/report.json'] = sha256(raw).hexdigest()
        reports[name] = json.loads(raw)
    for file in ('XIU-full.json', 'XSB-full.json', 'xiu.xls', 'xsb.xls', 'xiu.html'):
        digest = sha256((prices/file).read_bytes()).hexdigest()
        hashes['returns/'+file] = digest
        for name, report in reports.items():
            if report['inputs'][('returns/' if name == 'growth' else '')+file] != digest:
                raise ValueError('market snapshot mismatch')
    dates, stock, _, _ = market(prices, 'XIU')
    other, bond, _, _ = market(prices, 'XSB')
    if dates != other or dates != sorted(set(dates)):
        raise ValueError('calendar mismatch')
    days = list(map(str, dates))
    events = {f: reports[f]['first']['events'] for f in ('policy', 'priced')}
    for f in ('monthly', 'quarterly'):
        events[f] = reports['growth'][f]['events']
    start = max(min(days.index(votes(f, r)[0]) for r in rows) for f, rows in events.items())+3
    stop = bisect_left(days, END_BEFORE)-1
    if not start < stop or days[stop+1] != END_BEFORE:
        raise ValueError('missing common interval')
    output = dict(inputs=hashes, start=days[start], end=days[stop], sessions=stop-start)
    for label, delay in [('first', 1), ('third', 3)]:
        plan = schedule(events, days, delay, start, stop)
        output[label] = dict(plan={days[i]: p for i, p in plan.items()},
                             costs_bp={str(bp): compare(stock, bond, start, stop, plan, bp)
                                       for bp in (0, 10, 25)})
    return output


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
