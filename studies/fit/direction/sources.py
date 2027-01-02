"""Incremental public releases. No grading or forecast writes."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import fcntl
from hashlib import sha256
import json
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import sleep
from zoneinfo import ZoneInfo

from .events import WATCH
from studies.fit.labour.wds import outside_repository
from studies.fit.pulse import pricing, surprises, trade as customs

# Table 12-10-0175-01. Canada, domestic exports, NAPCS member, destination member.
VECTORS = {1567083280: ('total', 1), 1567083338: ('energy', 3), 1567083541: ('vehicles', 10)}
TORONTO = ZoneInfo('America/Toronto')


def trade(get, day):
    ids = {v+i: (name, i, f'1.2.{member}.{i+1}'+'.0'*6)
           for v, (name, member) in VECTORS.items() for i in (0, 1)}
    url = ('https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?vectorIds='
           + ','.join(map(str, ids)) + f'&startRefPeriod={day.year-2}-01-01&endReferencePeriod={day}')
    rows = {}
    for result in json.loads(get('vectors.json', url)):
        obj = result['object']
        name, partner, coord = ids.pop(obj['vectorId'])
        if (result['status'] != 'SUCCESS' or obj['productId'] != 12100175
                or obj['coordinate'] != coord):
            raise ValueError('wrong trade series')
        for r in obj['vectorDataPoint']:
            month = date.fromisoformat(r['refPer'])
            release = datetime.fromisoformat(r['releaseTime']).date()
            key = name, partner
            cells = rows.setdefault(month, {})
            if (month.day != 1 or not month < release <= day or key in cells
                    or r['frequencyCode'] != 6 or r['scalarFactorCode'] != 3
                    or r['securityLevelCode'] or r['statusCode'] or r['symbolCode']
                    or r['value'] is None or int(r['value']) != r['value']):
                raise ValueError(f'unusable trade cell {month} {key}')
            cells[key] = (int(r['value']), release)
    latest = max(rows)
    prior = latest.replace(year=latest.year-1)
    if ids or any(len(c) != 6 for c in rows.values()) or len([m for m in rows if m >= prior]) != 13:
        raise ValueError('incomplete trade window')
    def levels(m):
        data = {name: tuple(rows[m][name, i][0] for i in (0, 1)) for name, _ in VECTORS.values()}
        data['ex_energy'] = tuple(a-b for a, b in zip(data['total'], data['energy']))
        return data
    now, before = levels(latest), levels(prior)
    metrics = {k: customs.compare(now[k], before[k], before['total'][0]) for k in now}
    published = max(d for m in (latest, prior) for _, d in rows[m].values())
    return dict(observation=str(latest)[:7], publication=str(published), metrics=metrics,
                units='Domestic exports, customs basis, unadjusted current CAD thousands and y/y %',
                table='12-10-0175-01', comparison=str(prior)[:7])


def coa(get, day):
    start = day-timedelta(days=10)
    url = f'{pricing.MX}?from={start}&symbol=COA&to={day}&dnld=1'
    rows = list(csv.DictReader(get('sessions.csv', url).splitlines()))
    session = max(date.fromisoformat(r['Date']) for r in rows)
    if not start <= session <= day:
        raise ValueError('outside requested dates')
    metrics = {}
    for lead in (1, 2, 3):
        symbol, month, following = pricing.contract(session, lead)
        row, = [r for r in rows if r['Date'] == str(session) and r['Symbol'] == symbol]
        expiry = date.fromisoformat(row['Expiry Date'])
        pricing.check_expiry(str(expiry), following, None)
        price, volume = float(row['Settlement Price']), int(row['Volume'])
        if row['Root Symbol'] != 'COA' or volume < 0:
            raise ValueError('invalid futures summary')
        metrics[month] = dict(symbol=symbol, expiry=str(expiry), volume=volume,
                              settlement=price, implied_pct=round(pricing.implied(price), 8))
    return dict(observation=str(session), publication=None, metrics=metrics,
                units='Implied annualized compounded CORRA %, settlement points, contracts traded')


class SurveyIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag != 'a':
            return
        fields = dict(attrs)
        url = urlsplit(urljoin(surprises.BANK, fields.get('href') or ''))
        link = url._replace(query='', fragment='').geturl().rstrip('/')+'/'
        if link in surprises.survey_links(link):
            self.links.add(link)
        elif fields.get('data-content-type') == 'Market Participants Survey':
            raise ValueError('unrecognized survey listing')


def mps(get, day):
    index = SurveyIndex()
    index.feed(get('index.html', surprises.INDEX))
    index.close()
    if not index.links:
        raise ValueError('no survey listings')
    # Each quarterly release has its publication year and month in its path.
    url = max(index.links)
    filename = url.split('/')[-2]+'.html'
    path = get(filename, url, path=True)
    meta, entries = surprises.survey(path)
    if meta['published'][:7].replace('-', '/') != url.split('.ca/')[1][:7]:
        raise ValueError('survey publication disagrees with index')
    metrics = {k: {t: x for key, t, x in entries if key == k} for k in ('gdp', 'cpi', 'rate')}
    if (date.fromisoformat(meta['modified']) > day or date.fromisoformat(meta['published']) > day
            or [len(d) for d in metrics.values()] != [2, 2, 8]):
        raise ValueError('invalid survey edition')
    return dict(observation=meta['issue'], publication=meta['published'], modified=meta['modified'],
                field_start=meta['field_start'], field_end=meta['field_end'], metrics=metrics,
                units='Median %, Q4/Q4 real GDP growth and total CPI inflation, decision-month policy rate')


FEEDS = dict(mps=mps, coa=coa, trade=trade)
MAX_AGE_DAYS = dict(mps=120, coa=5, trade=45)


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, indent=2)+'\n'


def capture(folder, fetch, day, previous, now):
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp)
        provenance = {}
        def get(name, url, path=False):
            target = stage/name
            if provenance:
                sleep(1)
            run = subprocess.run(['curl', '-fsSL', '--proto', '=https', '--max-time', '30',
                                  '--max-filesize', '5000000', url, '-o', str(target)], capture_output=True)
            if run.returncode:
                raise ValueError(f'{name}: {run.stderr.decode(errors="replace").strip()[:200]}')
            provenance[name] = dict(url=url, sha256=sha256(target.read_bytes()).hexdigest())
            return target if path else target.read_text(encoding='utf-8-sig')
        facts = fetch(get, day)
        if previous and (facts['observation'] < previous['observation'] or
                         (facts['publication'] or '') < (previous['publication'] or '')):
            raise ValueError('upstream observation regressed')
        key = sha256(encoded(facts).encode()).hexdigest()
        dest = folder/key
        if not dest.exists():
            snapshot = dict(**facts, retrieved_at=now.isoformat(), provenance=provenance, id=key)
            (stage/'snapshot.json').write_text(encoded(snapshot))
            stage.rename(dest)
        latest = json.loads((dest/'snapshot.json').read_text())
        if latest['id'] != key or {k: latest[k] for k in facts} != facts:
            raise ValueError('snapshot metadata mismatch')
        return dict(latest=latest, status='unchanged' if latest == previous else 'updated',
                    checked_at=now.isoformat())


def refresh(root, offline=False, *, now=None):
    root = Path(root)
    outside_repository(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = now or datetime.now(timezone.utc)
        day = now.astimezone(TORONTO).date()
        target = root/'report.json'
        old = json.loads(target.read_text())['sources'] if target.exists() else {}
        report = dict(as_of=now.isoformat(), offline=offline, sources={})
        for name, fetch in FEEDS.items():
            row = old.get(name, dict(latest=None, checked_at=None, status='missing'))
            elapsed = now-datetime.fromisoformat(row['checked_at']) if row['checked_at'] else timedelta.max
            cached = offline or timedelta(0) <= elapsed < timedelta(hours=1)
            if not cached:
                try:
                    row = capture(root/name, fetch, day, row['latest'], now)
                except Exception as exc:
                    row = dict(latest=row['latest'], status='failed', checked_at=now.isoformat(),
                               error=f'{type(exc).__name__}: {exc}')
            latest = row['latest']
            age = (day-date.fromisoformat(latest['publication'] or latest['observation'])).days if latest else None
            if name == 'trade':
                due = max((m for m, d in WATCH.items()
                           if now >= datetime.fromisoformat(d+'T08:30').replace(tzinfo=TORONTO)),
                          default=None)
                row['overdue_observation'] = due if due and (not latest or latest['observation'] < due) else None
            row.update(cached=cached, age_days=age,
                       stale=bool(row.get('error') or row.get('overdue_observation')
                                  or not latest or age > MAX_AGE_DAYS[name]
                                  or (offline and elapsed > timedelta(days=1))))
            report['sources'][name] = row
        tmp = root/'report.tmp'
        tmp.write_text(encoded(report))
        tmp.replace(target)
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    print(encoded(refresh(args.root, args.offline)))
