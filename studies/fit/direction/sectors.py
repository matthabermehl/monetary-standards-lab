"""Quarterly Canadian sector replay. See sectors.md for snapshot and assumptions."""
from bisect import bisect_right
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
import sys

from ..pulse.returns import execution, issuer, market, portfolio, wealth

FUNDS = ('XEG', 'ZEB', 'ZIN', 'XRE')
BMO = {'ZEB': [30.38, 34.99, 18.36, 15.03], 'ZIN': [28.39, 22.41, 13.51, 12.23]}


def groups(rows):
    dates = [date.fromisoformat(r['release']) for r in rows]
    if dates != sorted(set(dates)) or any(not 60 < (b-a).days < 120 for a, b in zip(dates, dates[1:])):
        raise ValueError('missing or out-of-order quarter')
    codes = dict(recovery=1, expansion=1, slowdown=0, contraction=0)
    return [codes[r['state']] for r in rows[:-1]]


def correct(symbol, days, close, cash, events):
    if symbol == 'ZEB':
        if cash.pop(date(2016, 5, 24), None) != .072 or cash.get(date(2016, 5, 26)) != .072:
            raise ValueError('check May 2016 payment')
    if symbol in BMO:
        t, amount = ((date(2016, 3, 28), .10) if symbol == 'ZIN' else (date(2023, 9, 27), .14))
        if t in cash:
            raise ValueError('payment already present')
        cash[t] = amount
        return
    if symbol == 'XRE':
        for i in range(days.index(date(2021, 12, 30))):
            close[i] *= .988
    for t, amount in cash.items():
        if abs(events[t]-amount) <= .00051:
            cash[t] = events[t]
        elif t.month != 12:
            raise ValueError('unexpected distribution discrepancy')


def sector(folder, symbol, days):
    raw = json.loads((folder / f'{symbol}-full.json').read_text())['chart']['result'][0]

    def day(t):
        return datetime.fromtimestamp(t, timezone.utc).date()

    events = raw['events']
    splits = [(day(e['date']), e['splitRatio']) for e in events.get('splits', {}).values()]
    if (raw['meta']['symbol'] != symbol+'.TO' or raw['meta']['currency'] != 'CAD'
            or list(map(day, raw['timestamp'])) != days or set(events)-{'splits', 'dividends'}
            or splits != ([(date(2021, 12, 30), '988:1000')] if symbol == 'XRE' else [])):
        raise ValueError('review identity, dates or corporate actions')
    quote = raw['indicators']['quote'][0]
    close = quote['close']
    adj = raw['indicators']['adjclose'][0]['adjclose']
    if (any(len(a) != len(days) for a in (adj, close, quote['volume']))
            or not all(x and x > 0 and math.isfinite(x) for x in adj+close)):
        raise ValueError('invalid prices')
    cash = {day(e['date']): e['amount'] for e in events['dividends'].values()}
    if symbol in BMO:
        amounts = {}
    else:
        nav, monthly, amounts = issuer(folder / (symbol.lower()+'.xls'))
    correct(symbol, days, close, cash, amounts)
    if cash.keys()-set(days):
        raise ValueError('distribution outside calendar')
    levels = wealth(close, [cash.get(t, 0) for t in days])
    if symbol in BMO:
        # Issuer NAV versus exchange price, annualized through November 2026.
        errors = {}
        for years, published in zip((1, 3, 5, 10), BMO[symbol], strict=True):
            i = bisect_right(days, date(2026-years, 11, 30))-1
            multiple = levels[days.index(date(2026, 11, 30))]/levels[i]
            errors[years] = 10000*(multiple**(1/years)-1-published/100)
    else:
        errors = {}
        for end, published in monthly.items():
            if date(2015, 12, 1) <= end <= date(2026, 11, 30):
                first = end.replace(day=1)
                ratio = nav[max(t for t in nav if t <= end)] / nav[max(t for t in nav if t < first)]
                ratio *= math.prod(1+v/nav[t] for t, v in cash.items() if first <= t <= end)
                errors[str(end)] = 10000*(ratio-1-published/100)
        if len(errors) != 132 or max(map(abs, errors.values())) > 1:
            raise ValueError('review issuer NAV reconciliation')
    return levels, adj, quote['volume'], errors


def contrast(x, flags, indices):
    return (fmean(x[i] for i in indices if flags[i])
            - fmean(x[i] for i in indices if not flags[i]))


def evaluate(days, rows, delay, funds, benchmark):
    flags = groups(rows)
    marks = [execution(days, date.fromisoformat(r['release']), delay) for r in rows]
    years = (days[marks[-1]]-days[marks[0]]).days / 365.2425
    n = len(flags)
    rng = Random(704)
    samples = []
    for _ in range(5000):
        starts = [rng.randrange(n) for _ in range(math.ceil(n/4))]
        idx = [(i+j) % n for i in starts for j in range(4)][:n]
        if 0 < sum(flags[i] for i in idx) < n:
            samples.append(idx)
    controls = dict(rule=flags, mix=[fmean(flags)]*n, XIU=[0]*n, sector=[1]*n)
    results = {}

    def changes(level):
        return [level[j]/level[i]-1 for i, j in zip(marks, marks[1:])]

    def diffs(a, b):
        return [u-v for u, v in zip(changes(a), changes(b), strict=True)]

    for symbol, (levels, adjusted, volumes, _) in funds.items():
        x = diffs(levels, benchmark[0])
        alt = diffs(adjusted, benchmark[1])
        qs = quantiles([contrast(x, flags, i) for i in samples], n=320)
        loo = {year: contrast(x, flags, [i for i in range(n) if days[marks[i]].year != year])
               for year in sorted({days[t].year for t in marks[:-1]})}
        available = [i for i in range(n) if volumes[marks[i]] and volumes[marks[i+1]]]
        results[symbol] = dict(
            sector=changes(levels), excess=x, adjusted_excess=alt,
            means=[fmean(v for v, f in zip(x, flags) if f == group) for group in (0, 1)],
            spread=contrast(x, flags, range(n)), adjusted_spread=contrast(alt, flags, range(n)),
            interval95=[qs[7], qs[-8]], bonferroni95=[qs[0], qs[-1]],
            omit_year=loo, both_quotes_n=len(available),
            both_quotes_spread=contrast(x, flags, available),
            no_volume=[str(days[t]) for t in marks if not volumes[t]],
            cagr={bp: {name: portfolio(levels, benchmark[0], marks, w, bp)['multiple']**(1/years)-1
                       for name, w in controls.items()} for bp in (0, 10, 25)})
    return dict(marks=[str(days[t]) for t in marks], strong=flags, XIU=changes(benchmark[0]),
                draws=len(samples), funds=results)


def run(folder, pulse):
    source = pulse/'regime/regime.json'
    rows = json.loads(source.read_text())['activity']['forecasts']
    days, xiu, adj, audit = market(pulse/'returns', 'XIU')
    funds = {s: sector(folder, s, days) for s in FUNDS}
    files = [source, *(pulse/'returns'/s for s in ('XIU-full.json', 'xiu.xls', 'xiu.html')),
             *(folder/f'{s}-full.json' for s in FUNDS),
             *(folder/s for s in ('xre.xls', 'xeg.xls', 'ZEB.pdf', 'ZIN.pdf', '2016-03-18.html',
                                   '2016-05-18.html', '2023-09-20.html', 'design.txt'))]
    return dict(sha256={f.name: sha256(f.read_bytes()).hexdigest() for f in files},
                releases=[(r['period'], r['release'], r['state']) for r in rows],
                errors_bp={'XIU': audit, **{s: v[3] for s, v in funds.items()}},
                delays={d: evaluate(days, rows, d, funds, (xiu, adj)) for d in (1, 3)})


if __name__ == '__main__':
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))
