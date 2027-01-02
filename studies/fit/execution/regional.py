"""Retrospective regional spending profiles. Input amounts are cumulative nominal C$ m."""
import argparse
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import mean


def boundary(end, q):
    """Quarter-end dates, including the day before the fiscal year at zero."""
    y, m = divmod(12 * end.year + end.month - 1 - 3 * (4 - q), 12)
    return date(y, m + 1, 30 if m + 1 in (6, 9) else 31)


def panel(rows):
    books = defaultdict(dict)
    for row in rows:
        name = row['issuer']
        end = date.fromisoformat(row['end'])
        q = int(row['quarter'])
        amount = Decimal(row['amount'])
        released = date.fromisoformat(row['released'])
        month = 3 if name in ('BC', 'Halifax', 'QC-net') else 12
        if (not name or end.month != month or end.day != 31 or q not in range(1, 5)
                or released < boundary(end, q) or not amount.is_finite()
                or (q == 4 and amount <= 0) or q in books[name, end]):
            raise ValueError((name, end, q))
        books[name, end][q] = amount, released
    if any(4 not in record for record in books.values()):
        raise ValueError('missing close')
    return books


def replay(books):
    calls = []
    for window, start, stops in [('year', 0, (1, 2, 3, 4)), ('H2', 2, (4,)), ('Q4', 3, (4,))]:
        profiles = {}
        for key, record in sorted(books.items()):
            required = set(stops) | ({start} if start else set())
            if not required <= record.keys():
                continue
            points = [record[q][0] if q else Decimal(0) for q in (start, *stops)]
            flows = [b-a for a, b in zip(points, points[1:])]
            profiles[key] = max(record[q][1] for q in required), points[-1], flows
        for (name, end), (_, annual, flows) in profiles.items():
            issue = boundary(end, start)
            past = defaultdict(list)
            for (issuer, prior), (known, total, parts) in profiles.items():
                if known <= issue and prior < end:
                    past[issuer].append((prior, total, parts))
            if name not in past:
                continue
            history = past.pop(name)
            previous, scale, last = history[-1]
            for j, actual in enumerate(flows):
                share = mean(parts[j]/total for _, total, parts in history)
                # Average issuers equally. Quebec reports net financial requirements.
                peers = [mean(p[j]/t for _, t, p in data) for issuer, data in past.items()
                         if 'QC-net' not in (issuer, name)]
                calls.append(dict(issuer=name, end=end, window=window, stop=stops[j],
                                  issue=issue, previous=previous, history=len(history),
                                  scale=scale, annual=annual, actual=actual,
                                  flat=scale*(2 if window == 'H2' else 1)/4,
                                  local=scale*share, repeat=last[j],
                                  other=scale*mean(peers) if peers else None,
                                  donors=len(peers)))
    return calls


def paired_cities(calls):
    """Two non-overlapping city accounts, same horizon and issue date."""
    pairs = defaultdict(dict)
    for c in calls:
        if c['window'] == 'Q4' and c['issuer'] in ('Toronto', 'Vancouver'):
            pairs[c['issue'], c['end']][c['issuer']] = c
    for (issue, end), members in sorted(pairs.items()):
        if len(members) == 2:
            yield dict(issuer='two cities', issue=issue, end=end, window='Q4', other=None,
                       **{k: sum(c[k] for c in members.values())
                          for k in ('annual', 'actual', 'scale', 'flat', 'local', 'repeat')})


def scores(calls):
    groups = defaultdict(list)
    for c in calls:
        groups[c['window'], c['issuer']].append(c)
        if c['issuer'] != 'QC-net':
            groups[c['window'], 'gross'].append(c)
            if c['other'] is not None:
                groups[c['window'], 'donors available'].append(c)
        if c['window'] == 'Q4' and c['issuer'] != 'QC-net':
            if c['end'].year >= 2020:
                groups['Q4', '2020 onward'].append(c)
            if c['issuer'] != 'BC':
                groups['Q4', 'municipal'].append(c)
    for c in paired_cities(calls):
        groups['Q4', 'two cities'].append(c)
    for (window, issuer), group in sorted(groups.items()):
        for method in ('flat', 'local', 'repeat', 'other'):
            data = [c for c in group if method != 'other' or c['other'] is not None]
            if not data:
                continue

            def errors(key):
                return [abs(c[key]-c['actual']) for c in data]

            by_issuer = defaultdict(list)
            for e, c in zip(errors(method), data):
                by_issuer[c['issuer']].append(e/c['annual'])
            yield dict(window=window, issuer=issuer, method=method, n=len(data),
                       mae=mean(errors(method)),
                       pct_annual=100*mean(e/c['annual'] for e, c in zip(errors(method), data)),
                       equal_issuer=100*mean(mean(v) for v in by_issuer.values()),
                       matched_flat=100*mean(e/c['annual'] for e, c in zip(errors('flat'), data)),
                       timing_pp=100*mean(abs(c[method]/c['scale']-c['actual']/c['annual'])
                                          for c in data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.input.open() as f:
        calls = replay(panel(csv.DictReader(f)))
    args.output.mkdir(parents=True)
    for filename, rows in [('calls.csv', calls), ('scores.csv', list(scores(calls))),
                           ('combined.csv', list(paired_cities(calls)))]:
        if not rows:
            continue
        with (args.output / filename).open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


if __name__ == '__main__':
    main()
