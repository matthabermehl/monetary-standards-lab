"""December forecasts from the federal QFR archive. Nominal CAD."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median


def timely(r, year):
    close = ('06-30', '09-30', '12-31')[r['quarter']-1]
    return f"{r['year']}-{close}" < (r['modified'] or '') < f'{year}-12-31'


def forecasts(reports):
    groups = defaultdict(list)
    for r in reports:
        org = int(r['source'].split('_')[0][1:])
        if r['quarter'] in (2, 3) and (org, r['year']) != (237, 2024):
            groups[r['year'], org, r['vote'], r['quarter']].append(r)
    unique = {k: g[0] for k, g in groups.items() if len(g) == 1}
    out = {}
    for (year, org, vote, q), now in unique.items():
        if q != 2 or not 2022 <= year <= 2025 or not timely(now, year):
            continue
        history = []
        for (y, o, v, quarter), half in unique.items():
            if y >= year or v != vote or quarter != 2 or not timely(half, year):
                continue
            if org == o == 237 and y < 2024 <= year:
                continue
            third = unique.get((y, o, v, 3))
            if not third or not timely(third, year):
                continue
            left = half['reference'] - half['ytd']
            if left <= 0 or abs(third['ytd'] - half['ytd'] - third['used']) > 1:
                continue
            history.append(dict(year=y, org=o, sources=[half['source'], third['source']],
                                fraction=1-third['used']/left))
        balance = (now['reference'] - now['ytd'])*1000
        pred = dict(repeat=now['used']*1000, pace=now['ytd']*500, even=balance/2)
        own = [h for h in history if h['org'] == org]
        peers = [h for h in history if h['org'] != org]
        if own:
            pred['own'] = balance*median(h['fraction'] for h in own)
            pred['last'] = balance*max(own, key=lambda h: h['year'])['fraction']
        if peers:
            pred['peers'] = balance*median(h['fraction'] for h in peers)
        out[year, org, vote] = dict(key=[year, org, vote], q2=now, predictions=pred, history=history)
    return out


def legacy(panel, key):
    year, org, vote = key
    eligible = [r for r in panel if r['vote'] == vote and
             r['year'] <= year-2 and not (org == r['org'] == 237 and r['year'] < 2024 <= year)
             and r['reports'][1]['reference'] > r['reports'][1]['ytd']
             and all(timely(q, year) for q in r['reports'])]
    prior = [r for r in eligible if r['org'] == org]
    peers = [r for r in eligible if r['org'] != org]
    if not prior or not peers:
        return {}
    def ratio(r):
        q2 = r['reports'][1]
        return r['quarters'][3] / (1000*(q2['reference'] - q2['ytd']))

    return dict(years=sorted(r['year'] for r in prior),
                repeat_q4=max(prior, key=lambda r: r['year'])['quarters'][3],
                fraction=median(r['shares'][3] for r in prior),
                peer_keys=sorted([r['year'], r['org']] for r in peers),
                peer_utilization=median(map(ratio, peers)),
                utilization=median(map(ratio, prior)))


def metrics(rows, retrospective=False):
    if not rows:
        return {}
    values = [r['predictions'] | (r['controls'] if retrospective else {}) for r in rows]
    result = {}
    for name in values[0]:
        errors = [abs(v[name]-r['actual']) for v, r in zip(values, rows)]
        result[name] = dict(mae=mean(errors), medae=median(errors),
                            bias=mean(v[name]-r['actual'] for v, r in zip(values, rows)),
                            own_wins=sum(abs(v['own']-r['actual']) < e
                                         for v, r, e in zip(values, rows, errors)))
    timing = {name: mean(abs(2*v['even'] - v[name] - r['q3'])
                         for v, r in zip(values, rows)) for name in ('own', 'even', 'peers')}
    return dict(q3_mae=timing, annual_gap_mae=mean(abs(r['annual_gap']) for r in rows),
                n=len(rows), institutions=len({r['key'][1] for r in rows}), errors=result)


def analyse(data):
    calls = forecasts(data['quarterly'])
    panel = {(r['year'], r['org'], r['vote']): r for r in data['panel'] if 2022 <= r['year'] <= 2025}
    rows, missed = [], []
    for key in sorted(set(calls) | set(panel)):
        if key not in calls or key not in panel:
            missed.append(dict(key=key, reason='no matched outcome' if key in calls else 'no timely Q2',
                               call=calls.get(key), modified=panel[key]['reports'][1]['modified'] if key in panel else None))
            continue
        row = calls[key]
        target = panel[key]
        if row['q2'] != target['reports'][1]:
            raise ValueError(f"September report differs between forecast and outcome for {key}")
        row['actual'] = target['annual'] - target['reports'][2]['ytd']*1000
        row['q3'] = (target['reports'][2]['ytd'] - row['q2']['ytd'])*1000
        row['annual_gap'] = target['annual'] - row['q2']['reference']*1000
        row['q3_source'] = target['reports'][2]['source']
        row['legacy'] = old = legacy(data['panel'], key)
        if old:
            row['controls'] = dict(repeat_q4=old['repeat_q4'],
                                   peer_balance=old['peer_utilization']*2*row['predictions']['even'],
                                   balance_q4=old['utilization']*2*row['predictions']['even'],
                                   share_q4=old['fraction']*row['q2']['reference']*1000)
        rows.append(row)
    summary = {}
    for vote in (1, 5, 10):
        available = [r for r in rows if r['key'][2] == vote]
        sample = [r for r in available if {'own', 'peers'} <= r['predictions'].keys()]
        subsets = dict(all=sample, no_defence=[r for r in sample if r['key'][1] != 133],
                       no_transfer=[r for r in sample if not (r['key'][0] == 2025 and r['key'][1] in (125,133))],
                       legacy=[r for r in sample if 'controls' in r])
        for year in range(2022, 2026):
            subsets[str(year)] = [r for r in sample if r['key'][0] == year]
        for org in {r['key'][1] for r in sample}:
            subsets[f'without_{org}'] = [r for r in sample if r['key'][1] != org]
        summary[vote] = dict(available=len(available), legacy_checks={
            k: metrics([r for r in group if 'controls' in r], True)
            for k, group in subsets.items() if k != 'legacy'}, **{
            k: metrics(group, k == 'legacy') for k, group in subsets.items()})
    return dict(rows=rows, missed=missed, summary=summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    raw = args.profiles.read_bytes()
    result = analyse(json.loads(raw))
    result['profiles_sha256'] = hashlib.sha256(raw).hexdigest()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/'closing.json').write_text(json.dumps(result, indent=1, allow_nan=False))
