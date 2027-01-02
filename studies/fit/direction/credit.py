"""Offline replay of Bank of Canada survey warnings against first-release GDP."""
import argparse
import json
import re
from datetime import date, datetime
from pathlib import Path
from statistics import mean


def quarter(index):
    return f"{index // 4}Q{index % 4 + 1}"


def releases(path, kind):
    html = path.read_text()
    pairs = re.findall(r"""media-date pull-right'>([^<]+)</span>.*?<a href="([^"]+)" data-content-type="([^"]+)"[^>]*>([^<]+)""", html, re.S)
    return [(datetime.strptime(day, "%B %d, %Y").date(), url)
            for day, url, label, title in pairs
            if label == kind and (kind != 'Upcoming events' or 'Senior Loan Officer Survey' in title)]


def calendar(root):
    def archive(prefix, kind, pages, end):
        items = [i for p in range(1, pages + 1)
                 for i in releases(root / f"{prefix}{p}.html", kind)]
        dates = {}
        for offset, (day, url) in enumerate(items):
            index = end - offset
            lag = (day - date(index // 4, index % 4 * 3 + 1, 1)).days
            if not 75 <= lag <= 125:
                raise ValueError(f"Check archive order for {url}")
            dates[quarter(index)] = day.isoformat(), url
        return dates

    bos = archive("bos", "Business Outlook Survey", 4, 2026*4+2)
    slos = archive("bank", "Senior Loan Officer Survey", 2, 2019*4+2)
    for day, url in releases(root / "events1.html", "Upcoming events"):
        if day.year == 2026:
            slos[quarter(day.year*4 + (day.month - 1)//3 - 1)] = day.isoformat(), url
    return bos, slos


def build(root):
    bos, banks = calendar(root)
    events = {}
    for name in ("Business_Outlook_Survey", "slos"):
        seen = set()
        for obs in json.loads((root / f'{name}.json').read_text())['observations']:
            first = date.fromisoformat(obs['d'])
            index = first.year*4 + (first.month-1)//3
            period = quarter(index)
            if not '2016Q4' <= period <= '2026Q3':
                continue
            if period in seen:
                raise ValueError(f"Duplicate {period}")
            seen.add(period)
            if name == 'slos':
                if period in banks:
                    day, url = banks[period]
                else:
                    # End of next quarter, not a reported release.
                    following = index + 1
                    day = date(following//4, following%4*3+3, [31,30,30,31][following%4]).isoformat()
                    url = None
                fields = dict(slos_period=period, slos=float(obs['SLOS_BUS_LEND']['v']),
                              slos_date_proxy=url is None, slos_url=url, slos_date=day)
            else:
                day, url = bos[period]
                fields = dict(bos_period=period, bos_credit=float(obs['CREDIT']['v']),
                              bos_sales=float(obs['FSI']['v']), bos_url=url, bos_date=day)
            events.setdefault(day, {}).update(fields)
        if len(seen) != 40:
            raise ValueError(f"Incomplete {name} history")
    rows, state = [], {}
    for day, fields in sorted(events.items()):
        state.update(fields)
        period = max(state['bos_period'], state['slos_period'])
        rows.append(dict(state, released=day, period=period, warning=signals(state)['warning']))
    return rows


def signals(row):
    flags = dict(slos=row['slos'] > 0, bos_credit=row['bos_credit'] > 0,
                 bos_sales=row['bos_sales'] < 0)
    return dict(flags, warning=sum(flags.values()) >= 2)


def match(row, series, actual):
    survey = max((s for s in series if s['released'] <= row['cutoff']), key=lambda s: s['released'])
    if actual['release'] != row['release'] or row['release'] <= row['cutoff']:
        raise ValueError("GDP timing mismatch")
    decline = actual['growth'] < 0
    if decline != (row['outcome'] == 'contraction'):
        raise ValueError("GDP sign mismatch")
    return dict(target=row['target'], cutoff=row['cutoff'], stage=row['stage'],
                decline=decline, p=row['probabilities']['contraction'], negative=row['estimate'] < 0,
                survey=survey['released'], proxy=survey['slos_date_proxy'] or (
                    survey['slos_period'] == '2019Q3' and row['cutoff'] >= '2020-01-01'), **signals(survey))


def score(rows, key):
    if not rows:
        return None
    base = mean((r['p'] - r['decline'])**2 for r in rows)
    adjusted = mean(((2*r['p']/(1+r['p']) if r[key] else r['p']) - r['decline'])**2 for r in rows)
    extra = [r for r in rows if r[key] and not r['negative']]
    return dict(n=len(rows), declines=sum(r['decline'] for r in rows),
                warnings=sum(r[key] for r in rows), hits=sum(r[key] and r['decline'] for r in rows),
                missed_by_bridge=[r['target'] for r in rows if r['decline'] and not r['negative']],
                extra_hits=[r['target'] for r in extra if r['decline']],
                extra_false=sum(not r['decline'] for r in extra), bridge=base,
                adjusted=adjusted, delta=adjusted-base)


def run(root, pulse):
    series = build(root)
    bridge = json.loads((pulse/'conditional/report.json').read_text())
    activity = json.loads((pulse/'regime/regime.json').read_text())['activity']
    actual = {r['period']: r for r in activity['forecasts']}
    rows = [match(r, series, actual[r['target']]) for r in bridge['rows']]
    report = {'basis':'Current survey histories, first-release GDP. Some SLOS dates imputed.',
              'rows':rows, 'latest':max((s for s in series if s['released'] <= bridge['latest']['cutoff']),
                                       key=lambda s:s['released'])}
    for name, sample in [('all', rows), ('since_2022', [r for r in rows if r['target'] >= '2022Q1']),
                         ('dated_only', [r for r in rows if not r['proxy']])]:
        report[name] = [{key:score([r for r in sample if r['stage']==stage], key)
                         for key in signals(series[-1])} for stage in range(3)]
    for name, obj in [('series', series), ('report', report)]:
        (root/f'{name}.json').write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('pulse', type=Path)
    args = parser.parse_args()
    run(args.root, args.pulse)
