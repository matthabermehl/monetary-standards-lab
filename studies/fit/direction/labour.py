"""Reconstruct Canada's monthly LFS news available by each industry GDP cutoff."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from statistics import mean
import subprocess

ROOT = 'https://www150.statcan.gc.ca/n1/daily-quotidien/'


def capture(folder):
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)

    def get(key):
        path = folder / key.replace('/', '_')
        if not path.exists():
            raw = subprocess.check_output(['curl', '-fsSL', '--retry', '2', '--max-time', '35', ROOT + key])
            meta = dict(url=ROOT + key, sha256=sha256(raw).hexdigest(),
                        retrieved=datetime.now(timezone.utc).isoformat())
            path.with_suffix('.json').write_text(json.dumps(meta))
            path.write_bytes(raw)
        return path.read_text()

    key = '261204/dq261204a-eng.htm'
    pending = []
    with ThreadPoolExecutor(2) as pool:
        for _ in range(143):
            page = get(key)
            table = re.search(r'href="(t(?:\d{6}[a-z]001|001[a-z])-eng.htm)"', page)
            if table:
                pending.append(pool.submit(get, key[:7] + table[1]))
            else:
                print('missing table', key, flush=True)
            key = re.search(r'href="[^"]*?(\d{6}/dq\d{6}[a-z]-eng.htm)">Previous release', page, re.I)[1]
    for job in pending:
        job.result()


# Hand-read national monthly statements by issue date. Only literal "unchanged"
# codes zero. "Little changed" without a monthly figure is unavailable.
HOURS = {
    '200306': 1.2, '200409': -15.1, '200508': -14.9, '200605': 6.3,
    '201106': .8, '201204': 1.2, '210108': -.3, '210205': .9,
    '210312': 1.4, '210409': 2., '210507': -2.7, '210806': 1.3,
    '211008': 1.1, '211105': 1., '211203': .7, '220204': -2.2,
    '220311': 3.6, '220408': 1.3, '220506': -1.9, '220708': 1.3,
    '220805': -.5, '220909': 0., '221007': -.6, '221104': .7,
    '230210': .8, '230310': .6, '230406': .4, '230609': -.4,
    '230908': .5, '231201': -.7, '240105': .4, '240209': .6,
    '240308': .3, '240510': .8, '240607': 0., '240705': -.4,
    '240809': 1., '240906': -.1, '241011': -.4, '241108': .3,
    '241206': -.2, '250110': .5, '250207': .9, '250307': -1.3,
    '250404': .4, '250509': .4, '250606': 0., '250711': .5,
    '250808': -.2, '250905': .1, '251107': -.2,
}


def read(path):
    meta = json.loads(path.with_suffix('.json').read_text())
    raw = path.read_bytes()
    if meta['sha256'] != sha256(raw).hexdigest() or meta['url'] != ROOT + path.name.replace('_', '/'):
        raise ValueError(f'archive mismatch {path}')
    return raw.decode(), meta['url']


def clean(text):
    return ' '.join(unescape(re.sub('<[^>]+>', '', text)).split())


def parse_table(table, period):
    month = date.fromisoformat(period + '-01').strftime('%B %Y')
    header = re.search(r'id="hdt001r1c3"[^>]*>(.*?)</th>', table, re.S)
    if not header or clean(header[1].replace('<br />', ' ')) != month:
        raise ValueError(f'wrong Table 1 month {period}')
    title = clean(re.search(r'<title>(.*?)</title>', table, re.S)[1]).lower()
    if 'labour force characteristics by age' not in title or 'seasonally adjusted' not in title:
        raise ValueError(title)

    def national(label):
        row = re.search(r'>' + label + r'</th>(.*?)</tr>', table, re.S)
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row[1], re.S)
        last, current, _, change = [float(clean(v).replace(',', '')) for v in cells[:4]]
        if abs(current - last - change) > .11:
            raise ValueError(f'inconsistent {label} {period}')
        return current, change

    jobs, change = national('Employment')
    rate, delta = national('Unemployment rate')
    return dict(employment=change, employed=jobs, unemployment=rate, unemployment_change=delta)


def verify_hours(page, code, hours):
    """Require the directional verb or explicit sign adjacent to the reviewed magnitude."""
    lead = r'(?:hours worked|total actual hours)'
    if hours == 0:
        pattern = lead + ' were unchanged'
    else:
        direction = (r'(?:\b(?:up|rose|increased|grew) (?:by )?|\(\+)' if hours > 0 else
                     r'(?:\b(?:down|fell|decreased|falling) (?:by )?|\(-)')
        pattern = lead + r'.{0,100}?' + direction + re.escape(f'{abs(hours):.1f}%')
    if not re.search(pattern, clean(page), re.I):
        raise ValueError(f'check hours {code}')


def reconstruct(folder):
    records = []
    for i, path in enumerate(sorted(folder.glob('*_dq*.htm'))):
        page, url = read(path)
        code = path.name[:6]
        day = datetime.strptime(code, '%y%m%d').date().isoformat()
        month = date(2015 + i // 12, i % 12 + 1, 1)
        if (not re.search(r'name="dcterms.issued"[^>]*content="' + day + '"', page)
                or 'Labour Force Survey, ' + month.strftime('%B %Y') not in clean(page)):
            raise ValueError(f'wrong bulletin {day} {month}')
        table_path, = folder.glob(code + '_t*.htm')
        table, table_url = read(table_path)
        if table_url.split('/')[-1] not in page:
            raise ValueError(f'unlinked table {day}')
        period = month.isoformat()[:7]
        hours = HOURS.get(code)
        if hours is not None:
            verify_hours(page, code, hours)
        records.append(dict(period=period, released=day, url=url, table_url=table_url,
                            hours=hours, **parse_table(table, period)))
    if len(records) != 143:
        raise ValueError('incomplete LFS archive')
    return records


REQUEST = {'hours': ('https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorsAndLatestNPeriods',
                     [{'vectorId': 4391505, 'latestN': 144}])}


def levels(get):
    obj, = get('hours')
    if obj['productId'] != 14100289 or obj['vectorId'] != 4391505:
        raise ValueError('wrong LFS hours vector')
    return {p['refPer'][:7]: (p['releaseTime'][:10], float(p['value']))
            for p in obj['vectorDataPoint'] if p['statusCode'] == 0 and p['scalarFactorCode'] == 3}


def supplement(records, points):
    for r in records:
        r['hours_source'] = 'bulletin' if r['hours'] is not None else None
        if r['hours'] is not None or r['period'] not in points:
            continue
        start = date.fromisoformat(r['period'] + '-01')
        previous = date.fromordinal(start.toordinal() - 1).isoformat()[:7]
        day, current = points[r['period']]
        if day == r['released'] and previous in points and points[previous][0] <= day:
            r['hours'] = round(100 * (current / points[previous][1] - 1), 1)
            r['hours_source'] = 'v4391505'
    return records


def signal(row, series):
    year, q = map(int, row['target'].split('Q'))
    candidates = [s for s in series if s['released'] <= row['cutoff']
                  and f'{year}-{3*q-2:02}' <= s['period'] <= f'{year}-{3*q:02}']
    record = max(candidates, key=lambda r: r['period'])

    def sign(x):
        return (x > 0) - (x < 0)

    values = dict(employment=-sign(record['employment']),
                  unemployment=sign(record['unemployment_change']))
    if record['hours'] is not None:
        values['hours'] = -sign(record['hours'])
    return dict(period=record['period'], released=record['released'],
                has_hours=record['hours'] is not None,
                scores={'hours': 0, **values, 'balance': mean(values.values())})


def predict(row, history, signals):
    day, target, stage = row['cutoff'], row['target'], row['stage']
    past = [r for r in history if r['stage'] == stage and r['target'] < target
            and r['release'] <= day]
    if len(past) != row['n'] or len({r['target'] for r in past}) != len(past):
        raise ValueError('bridge training sample mismatch')
    event = [row['estimate'] + (r['actual'] - r['estimate']) < 0 for r in past]
    forecast = {'bridge': mean(event)}
    if forecast['bridge'] != row['probabilities']['contraction']:
        raise ValueError('different bridge')
    current = signals[target, stage]
    for name, value in current['scores'].items():
        weights = [1 + .5 * value * signals[r['target'], stage]['scores'][name] for r in past]
        forecast[name] = sum(w*y for w, y in zip(weights, event)) / sum(weights)
    return dict(target=target, cutoff=day, stage=stage, n=len(past), signal=current, forecast=forecast)


def score(rows):
    from studies.fit.pulse.regime import interval
    losses = {key: [(r['forecast'][key] - r['contraction']) ** 2 for r in rows]
              for key in rows[0]['forecast']}
    delta = [a-b for a, b in zip(losses['balance'], losses['bridge'])]
    return dict(n=len(rows), contractions=sum(r['contraction'] for r in rows),
                hours_available=sum(r['signal']['has_hours'] for r in rows),
                brier={k: mean(v) for k, v in losses.items()},
                alerts={k: dict(hits=sum(r['forecast'][k] >= 1/3 and r['contraction'] for r in rows),
                                false_alarms=sum(r['forecast'][k] >= 1/3 and not r['contraction']
                                                 for r in rows)) for k in losses},
                balance_minus_bridge=mean(delta), paired90=interval(delta, 4))


def build(series, history, conditional, regime):
    sample = {}
    signals = {}
    for r in history:
        if r['stage'] < 0:
            continue
        key = r['target'], r['stage']
        if key in sample or r['cutoff'] >= r['release']:
            raise ValueError('duplicate or late GDP issue')
        sample[key] = r
        signals[key] = signal(r, series)
    printed = {r['period']: r for r in regime['activity']['forecasts']}
    rows = []
    for row in conditional['rows']:
        original = sample[row['target'], row['stage']]
        actual = printed[row['target']]
        if (any(original[k] != row[k] for k in ('cutoff', 'estimate', 'release'))
                or actual['release'] != row['release'] or actual['state'] != row['outcome']
                or abs(actual['growth'] - original['actual']) > 1e-10):
            raise ValueError('GDP sources disagree')
        rows.append(dict(predict(row, history, signals), contraction=original['actual'] < 0))
    scores = {}
    for stage in range(3):
        subset = [r for r in rows if r['stage'] == stage]
        scores[stage] = dict(all=score(subset),
                             since_2022=score([r for r in subset if r['target'] >= '2022Q1']),
                             with_hours=score([r for r in subset if r['signal']['has_hours']]))
    return dict(rows=rows, scores=scores)


if __name__ == '__main__':
    import argparse
    from studies.fit.labour import wds
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pulse', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--capture', action='store_true')
    args = parser.parse_args()
    out = args.out
    wds.outside_repository(out)
    if args.capture:
        capture(out / 'raw')
        wds.capture(out / 'vector', REQUEST, levels)
    series = supplement(reconstruct(out / 'raw'), wds.replay(out / 'vector', REQUEST, levels))
    inputs = [json.loads((args.pulse / f).read_text()) for f in
              ('nowcast/history.json', 'conditional/report.json', 'regime/regime.json')]
    report = build(series, *inputs)
    for name, payload in [('series', series), ('report', report)]:
        (out / (name + '.json')).write_text(json.dumps(payload, indent=2, allow_nan=False))
