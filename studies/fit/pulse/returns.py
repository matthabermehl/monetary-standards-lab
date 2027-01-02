"""Retrospective CAD ETF comparison. See returns.md for acquisition and limits."""
from bisect import bisect_right
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import math
import re
from pathlib import Path
from statistics import mean
import sys
import xml.etree.ElementTree as ET


def decision(p):
    if (set(p) != {'expansion', 'recovery', 'slowdown', 'contraction'}
            or not math.isclose(sum(p.values()), 1) or min(p.values()) < 0):
        raise ValueError('invalid regime probabilities')
    return int(p['expansion'] + p['recovery'] > .5)


def execution(days, release, delay):
    i = bisect_right(days, release) + delay - 1
    if delay < 1 or release < days[0] or i >= len(days):
        raise ValueError('missing execution window')
    return i


def wealth(closes, dividends):
    levels = [1.]
    for prev, current, amount in zip(closes[:-1], closes[1:], dividends[1:], strict=True):
        levels.append(levels[-1] * (current + amount) / prev)
    return levels


def portfolio(stock, bond, marks, weights, bp):
    """Self-financing two-leg rebalancing at close. Turnover counts both sides."""
    c = bp / 10000
    value = 1 / (1 + c)
    turnover = value
    peak, drawdown = 1., value - 1
    for j, (start, end, w) in enumerate(zip(marks[:-1], marks[1:], weights, strict=True)):
        x, y = value * w / stock[start], value * (1-w) / bond[start]
        for i in range(start+1, end+1):
            value = x * stock[i] + y * bond[i]
            peak = max(peak, value)
            drawdown = min(drawdown, value / peak - 1)
        if j == len(weights)-1:
            traded = value
        else:
            # For a net stock buy, traded = 2*(target stock - current stock) + costs.
            u = weights[j+1]
            gap = u * value - x * stock[end]
            sign = 1 if gap >= 0 else -1
            traded = 2 * abs(gap) / (1 + sign * c * (2*u - 1))
        turnover += traded / value
        value -= c * traded
        drawdown = min(drawdown, value / peak - 1)
    return dict(multiple=value, drawdown=drawdown, turnover=turnover)


def issuer(path):
    # The issuer's XML title contains an unescaped ampersand.
    tree = ET.fromstring(path.read_text().lstrip('\ufeff').replace('S&P', 'S&amp;P'))
    sheets = {tab.get('{urn:schemas-microsoft-com:office:spreadsheet}Name'):
              [[cell.text for cell in row.findall('.//{*}Data')]
               for row in tab.findall('.//{*}Row')] for tab in tree.findall('{*}Worksheet')}

    def series(sheet, first, col):
        return {datetime.strptime(r[0], '%b %d, %Y').date(): float(r[col])
                for r in sheets[sheet][first:] if int(r[0][-4:]) >= 2015}
    return series('Historical', 1, 2), series('Performance', 6, 1), series('Distributions', 1, 3)


def market(folder, symbol):
    raw = json.loads((folder / f'{symbol}-full.json').read_text())['chart']['result'][0]
    if (raw['meta']['currency'] != 'CAD' or raw['meta']['symbol'] != symbol + '.TO'
            or set(raw['events']) != {'dividends'}):
        raise ValueError('check currency, ticker or corporate actions')

    def day(t):
        return datetime.fromtimestamp(t, timezone.utc).date()
    days = list(map(day, raw['timestamp']))
    close = raw['indicators']['quote'][0]['close']
    adjusted = raw['indicators']['adjclose'][0]['adjclose']
    if (days != sorted(set(days)) or len(days) != len(adjusted) or len(close) != len(days)
            or not all(v and math.isfinite(v) and v > 0 for v in close + adjusted)):
        raise ValueError('incomplete or unordered prices')
    cash = {day(v['date']): v['amount'] for v in raw['events']['dividends'].values()}
    nav, monthly, events = issuer(folder / f'{symbol.lower()}.xls')
    if symbol == 'XIU' and date(2026, 8, 31) not in monthly:
        # The XLS omits August. Use the same issuer's reinvested growth chart.
        page = (folder / 'xiu.html').read_text()
        line = next(line for line in page.splitlines() if 'var performanceData = [' in line)
        levels = dict(re.findall(r'Date.UTC\(2026,([67]),31\),y:Number\(\(([.\d]+)\)', line))
        monthly[date(2026, 8, 31)] = 100 * (float(levels['7']) / float(levels['6']) - 1)
    # Annual noncash reinvestments with unit consolidation add no cash.
    if symbol == 'XIU':
        cash[date(2016, 3, 16)] = events[date(2016, 3, 16)]
    for t, amount in cash.items():
        if t not in days or t not in nav or t not in events:
            raise ValueError(f'unmatched event {t}')
        if symbol == 'XIU' and t == date(2015, 12, 29):
            continue  # mixed cash and reinvested distribution, retain cash only
        if abs(events[t] - amount) > .00051:
            raise ValueError(f'check distribution {t}')
        cash[t] = events[t]
    # Verify ex-date interpretation including every month of the scored span.
    errors = {}
    for end, actual in sorted(monthly.items()):
        if date(2015, 12, 1) <= end <= date(2026, 11, 30):
            first = end.replace(day=1)
            prior = max(t for t in nav if t < first)
            last = max(t for t in nav if t <= end)
            factor = nav[last] / nav[prior] * math.prod(
                1 + v / nav[t] for t, v in cash.items() if first <= t <= end)
            errors[str(end)] = 10000 * (factor - 1 - actual / 100)
    if len(errors) != 132 or max(map(abs, errors.values())) > 1:
        raise ValueError('monthly NAV total return discrepancy over 1 bp or missing month')
    return days, wealth(close, [cash.get(t, 0) for t in days]), adjusted, errors


def run(days, stock, bond, forecasts, delay, bp, detail=False):
    releases = [date.fromisoformat(row['release']) for row in forecasts]
    marks = [execution(days, t, delay) for t in releases]
    if any(a >= b or left['target'] != right['period'] for a, b, left, right
           in zip(marks, marks[1:], forecasts, forecasts[1:])):
        raise ValueError('unordered or skipped GDP issues')
    weights = [decision(row['probabilities']) for row in forecasts[:-1]]
    n = len(weights)
    years = (days[marks[-1]] - days[marks[0]]).days / 365.2425

    def score(path):
        result = portfolio(stock, bond, marks, path, bp)
        result['cagr'] = result['multiple'] ** (1/years) - 1
        return result

    controls = dict(signal=weights, stock=[1]*n, bond=[0]*n, balanced=[.5]*n,
                    matched=[mean(weights)]*n,
                    observed=[int(r['state'] in ('expansion', 'recovery')) for r in forecasts[:-1]])
    result = {k: score(w) for k, w in controls.items()}
    if detail:
        result['equity_intervals'] = sum(weights)
        result['switches'] = sum(a != b for a, b in zip(weights, weights[1:]))
        result['rotations'] = [score(weights[i:] + weights[:i])['multiple'] for i in range(n)]
        result['intervals'] = [
            dict(release=str(releases[i]), entry=str(days[a]), exit=str(days[b]),
                 stock=stock[b]/stock[a]-1, bond=bond[b]/bond[a]-1, equity=weights[i])
            for i, (a, b) in enumerate(zip(marks, marks[1:]))]
        result['wins'] = {asset: sum(t[asset] > t[other] for t in result['intervals']
                                    if t['equity'] == is_stock)
                          for asset, other, is_stock in [('stock', 'bond', 1), ('bond', 'stock', 0)]}
        # Remove entry-year returns only, keeping the same decisions and trading costs.
        result['omit_year'] = {}
        for year in sorted({days[m].year for m in marks[:-1]}):
            x, y = [1.], [1.]
            for a, b in zip(marks, marks[1:]):
                for series, values in ((x, stock), (y, bond)):
                    series.append(series[-1] * (1 if days[a].year == year else values[b]/values[a]))
            result['omit_year'][year] = {k: portfolio(x, y, list(range(n+1)), controls[k], bp)['multiple']
                                         for k in ('signal', 'matched')}
    return result


def compare(folder, source):
    forecasts = json.loads(source.read_text())['activity']['forecasts']
    days, x, raw_x, audit_x = market(folder, 'XIU')
    other, y, raw_y, audit_y = market(folder, 'XSB')
    if days != other:
        raise ValueError('mismatched trading calendars')
    files = [source, *(folder / f for f in ('XIU-full.json', 'XSB-full.json', 'xiu.xls', 'xsb.xls', 'xiu.html'))]
    return dict(inputs={p.name: sha256(p.read_bytes()).hexdigest() for p in files},
                nav_error_bp=dict(XIU=audit_x, XSB=audit_y),
                adjusted=run(days, raw_x, raw_y, forecasts, 3, 10),
                corrected={f'{d}d-{c}bp': run(days, x, y, forecasts, d, c, (d, c) == (3, 10))
                           for d in (3, 10) for c in (0, 5, 10, 25)})


if __name__ == '__main__':
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
