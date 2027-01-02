"""Check Canadian monthly releases without changing the historical experiments."""
from datetime import date, datetime, timedelta
from fcntl import LOCK_EX, flock
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zoneinfo import ZoneInfo

from studies.fit.direction import industry, labour
from studies.fit.labour import wds

EAST = ZoneInfo('America/Toronto')
URL = 'https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata'
SERIES = {'employment': (14100287, 'Labour Force Survey'),
          'orders': (16100047, 'Monthly Survey of Manufacturing'),
          'rail': (23100216, 'Railway carloadings')}
REQUEST = [dict(productId=i) for i, _ in SERIES.values()]


def _now():
    return datetime.now(EAST)


def _get(url, body=None):
    args = ['curl', '-fsS', '--max-time', '20', '--max-filesize', '5000000', url]
    if body:
        args.extend(['-H', 'Content-Type: application/json', '-d', json.dumps(body)])
    return subprocess.check_output(args, stderr=subprocess.PIPE)


def _release(raw, key, now):
    product, _ = SERIES[key]
    item, = [r['object'] for r in json.loads(raw) if r['status'] == 'SUCCESS'
             and int(r['object']['productId']) == product]
    end = date.fromisoformat(item['cubeEndDate'])
    stamp = datetime.fromisoformat(item['releaseTime'])
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=EAST)
    if stamp > now or end.strftime('%Y-%m') >= stamp.strftime('%Y-%m'):
        raise ValueError('premature issue')
    return end.isoformat()[:7], stamp.date().isoformat()


def _capture(folder, key, raw, period, day):
    code = date.fromisoformat(day).strftime('%y%m%d')
    base = labour.ROOT + code + '/'
    month = datetime.strptime(period, '%Y-%m').strftime('%B %Y')
    title = SERIES[key][1] + ', ' + month
    # Issue letters vary with the order of releases on the publication day.
    for letter in 'abcdefghijklmnopqrstuvwxyz':
        source = base + f'dq{code}{letter}-eng.htm'
        bulletin = _get(source)
        page = bulletin.decode()
        heading = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
        if heading and labour.clean(heading[1]).removesuffix(' (final)') == title:
            break
    else:
        raise ValueError('missing bulletin')
    if not re.search(r'name="dcterms.issued"[^>]*content="' + day + '"', page):
        raise ValueError('issue date mismatch')
    files = {'metadata.json': raw, 'bulletin.htm': bulletin}
    table = None
    if key == 'rail':
        metrics = dict(rail_yoy=industry.rail(industry.plain(page).split('Released:')[-1]))
    else:
        name = (re.search(r'href="(t(?:\d{6}[a-z]001|001[a-z])-eng\.htm)"', page)[1]
                if key == 'employment' else industry.table_name(page))
        table = base + name
        files['table.htm'] = _get(table)
        html = files['table.htm'].decode()
        metrics = labour.parse_table(html, period) if key == 'employment' else industry.orders(html, month)
    row = dict(period=period, released=day, metrics=metrics, source=source, table=table,
               retrieved=_now().isoformat(), request=REQUEST, url=URL,
               sha256={k: sha256(v).hexdigest() for k, v in files.items()})
    payload = json.dumps(row, allow_nan=False, indent=2)
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for name, data in files.items():
            (Path(tmp)/name).write_bytes(data)
        (Path(tmp)/'edition.json').write_text(payload)
        Path(tmp).rename(folder/period)
    return row


def refresh(root, offline=False):
    folder = Path(root)/'watch'
    wds.outside_repository(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder/'.lock').open('a') as lock:
        flock(lock, LOCK_EX)
        return _refresh(folder, offline)


def _refresh(folder, offline):
    report = folder/'report.json'
    previous = json.loads(report.read_text()) if report.exists() else {}
    now = _now()
    # A check before the release hour must not suppress the morning release.
    boundary = now.replace(hour=8, minute=30, second=0, microsecond=0)
    if now < boundary:
        boundary -= timedelta(days=1)

    def needs_check(row):
        if not row.get('checked'):
            return True
        checked = datetime.fromisoformat(row['checked'])
        return checked < boundary or (row.get('error') and now - checked >= timedelta(hours=3))

    due = not offline and any(needs_check(previous.get(k, {})) for k in SERIES)
    raw = None
    if due:
        try:
            raw = _get(URL, REQUEST)
        except (OSError, subprocess.SubprocessError):
            pass
    result = {}
    for key in SERIES:
        old = previous.get(key, {})
        checked = now.isoformat() if due else old.get('checked')
        error = old.get('error')
        row = dict(period=None, released=None, source=None, table=None, metrics={})
        try:
            latest = max((folder/key).glob('????-??/edition.json'), default=None)
            if latest:
                edition = json.loads(latest.read_text())
                for name, digest in edition['sha256'].items():
                    if sha256((latest.parent/name).read_bytes()).hexdigest() != digest:
                        raise ValueError('archive mismatch')
                row = edition
            if due:
                if raw is None:
                    raise ValueError('metadata unavailable')
                period, day = _release(raw, key, now)
                if not latest or period > row['period']:
                    if latest and day <= row['released']:
                        raise ValueError('non-increasing release')
                    row = _capture(folder/key, key, raw, period, day)
                elif (period, day) != (row['period'], row['released']):
                    raise ValueError('metadata changed for archived issue')
                error = None
            elif not latest:
                error = error or 'No archived edition'
        except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
            error = ('Statistics Canada metadata unavailable' if raw is None and due else
                     f'Cannot verify {key} release ({type(exc).__name__})')
        stale = (bool(error) or not row['released'] or (now.date()-date.fromisoformat(row['released'])).days > 45
                 or not checked or now - datetime.fromisoformat(checked) > timedelta(hours=36))
        result[key] = dict(row, checked=checked, stale=stale, error=error)
    if result != previous and not offline:
        with NamedTemporaryFile(mode='w', dir=folder, delete=False) as f:
            json.dump(result, f, indent=2, allow_nan=False)
        Path(f.name).replace(report)
    return result
