"""Record public expectations, then check independent Bank outcomes."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import fcntl
import html
import json
from math import isfinite
from pathlib import Path
import re

from studies.fit.labour.wds import outside_repository
from studies.fit.pulse import pricing, surprises
from .sources import capture, encoded, TORONTO


def decisions(get, day, previous=None):
    page = get('rates.html', surprises.RATES)
    table = surprises.rate_table(page)
    if not table or len(table) != page.count('<th data-date="'):
        raise ValueError('missing or duplicate policy table entries')
    if previous and table == previous['table']:
        return {
            k: previous[k] for k in ('observation', 'publication', 'metrics', 'table')}
    metrics = {}
    for stamp, target in sorted(table.items()):
        month = stamp[:7]
        if month in metrics or date.fromisoformat(stamp) > day:
            raise ValueError('ambiguous or future decision')
        url = f'{surprises.BANK}/{month.replace("-", "/")}/fad-press-release-{stamp}/'
        release = html.unescape(get(stamp+'.html', url))
        dates = re.findall(r'name="publication_date" content="([^"]+)"', release)
        levels = {float(n) + {'': 0, '¼': .25, '½': .5, '¾': .75}[part]
                  for n, part in re.findall(
                      r'target for the overnight rate (?:by \d+\s+basis points )?(?:at|to) '
                      r'([\d.]+)([¼½¾]?)%', release)}
        if dates != [stamp] or levels != {float(target)}:
            raise ValueError(f'decision mismatch {stamp}')
        metrics[month] = dict(released=stamp, actual_pct=float(target), url=url)
    return dict(observation=max(table), publication=max(table), metrics=metrics, table=table)


def corra(get, day):
    url = (f'{surprises.BANK}/valet/observations/{pricing.RATE},{pricing.INDEX}/json'
           f'?start_date={day-timedelta(days=550)}&end_date={day}')
    data = json.loads(get('index.json', url))
    for key, label in [(pricing.INDEX, 'CORRA Compounded Index'),
                       (pricing.RATE, 'Canadian Overnight Repo Rate Average (CORRA)')]:
        if data['seriesDetail'][key]['label'] != label:
            raise ValueError('unexpected CORRA series')
    index, fixes = {}, {}
    for row in data['observations']:
        d = date.fromisoformat(row['d'])
        if d > day or d in index or d in fixes:
            raise ValueError('duplicate or future index date')
        for key, series in [(pricing.INDEX, index), (pricing.RATE, fixes)]:
            if row.get(key, {}).get('v') is not None:
                value = float(row[key]['v'])
                if not isfinite(value) or (key == pricing.INDEX and value <= 0):
                    raise ValueError('invalid data')
                series[d] = value
    days = sorted(index)
    if len(days) < 2 or any(d < days[-1] and d not in index for d in fixes):
        raise ValueError('incomplete index')
    for a, b in zip(days, days[1:]):
        if a not in fixes or abs(pricing.annualized(index[a], index[b], (b-a).days)-fixes[a]) > .0005:
            raise ValueError(f'unverified compounding at {a}')
    # Discard the partial leading month. A preceding observation anchors each start.
    first = {}
    for d in days:
        first.setdefault(str(d)[:7], d)
    first.pop(str(days[0])[:7])
    metrics = {}
    for month, start in first.items():
        end = first.get(pricing.contract(start, 1)[1])
        if end:
            metrics[month] = dict(start=str(start), released=str(end), start_index=index[start],
                                  end_index=index[end], actual_pct=pricing.annualized(
                                      index[start], index[end], (end-start).days))
    return dict(observation=str(days[-1]), publication=str(days[-1]), metrics=metrics,
                starts={m: str(d) for m, d in first.items()})


def register(rows, source_report, now):
    seen = {(r['source'], r['observation'], r['target']) for r in rows}
    day = now.astimezone(TORONTO).date()
    for name in ('mps', 'coa'):
        row = source_report['sources'].get(name)
        if not row or row['stale'] or not row['latest'] or row.get('error'):
            continue
        snap = row['latest']
        if (not timedelta(0) <= now-datetime.fromisoformat(row['checked_at']) <= timedelta(days=1)
                or datetime.fromisoformat(snap['retrieved_at']) > now
                or date.fromisoformat(snap['publication'] or snap['observation']) > day):
            continue
        metrics = snap['metrics']['rate'] if name == 'mps' else snap['metrics']
        for month, item in sorted(metrics.items()):
            if (name, snap['observation'], month) in seen:
                continue
            r = dict(source=name, observation=snap['observation'], target=month,
                     source_id=snap['id'], retrieved_at=snap['retrieved_at'],
                     captured_at=now.isoformat(), status='pending',
                     forecast_pct=item if name == 'mps' else item['implied_pct'])
            if name == 'coa':
                r.update(symbol=item['symbol'], expiry=item['expiry'], volume=item['volume'])
            if month < str(day)[:7]:
                r.update(status='skipped', reason='target month already passed')
            rows.append(r)


def grade(r, snapshot, now):
    month = r['target']
    origin = datetime.fromisoformat(r['captured_at']).astimezone(TORONTO).date().isoformat()
    event = snapshot['metrics'].get(month)
    start = snapshot.get('starts', {}).get(month)
    if start and origin >= start:
        r.update(status='skipped', reason='contract already started')
    elif not event:
        if snapshot['metrics'] and month < max(snapshot['metrics']):
            r.update(status='skipped', reason='verified outcome missing after later release')
    elif origin >= event['released']:
        r.update(status='skipped', reason='late or same-day capture')
    elif r.get('expiry', event['released']) != event['released']:
        r.update(status='skipped', reason='contract expiry disagrees with index calendar')
    else:
        r.update(**event, status='settled', settled_at=now.isoformat(), outcome_id=snapshot['id'],
                 surprise_bp=round(100*(event['actual_pct']-r['forecast_pct']), 6))


def refresh(folder, source_report, offline=False, *, now=None):
    folder = Path(folder)
    outside_repository(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = now or datetime.now(timezone.utc)
        day = now.astimezone(TORONTO).date()
        path = folder/'report.json'
        report = json.loads(path.read_text()) if path.exists() else dict(outcomes={}, forecasts=[])
        if report.get('as_of') and now < datetime.fromisoformat(report['as_of']):
            raise ValueError('settlement clock regressed')
        rows = report['forecasts']
        report.update(as_of=now.isoformat(), offline=offline)

        def save():
            report['counts'] = dict(Counter(r['status'] for r in rows))
            temp = folder/'report.tmp'
            temp.write_text(encoded(report))
            temp.replace(path)

        if not offline:
            register(rows, source_report, now)
            save()
        for name, limit in [('mps', 75), ('coa', 5)]:
            row = report['outcomes'].get(name, dict(status='missing', checked_at=None, latest=None))
            checked = row['checked_at']
            cached = offline or bool(checked and now-datetime.fromisoformat(checked) < timedelta(hours=1))
            if not cached:
                previous = row['latest']
                fetch = corra if name == 'coa' else lambda get, d: decisions(get, d, previous)
                try:
                    row = capture(folder/name, fetch, day, previous, now)
                except Exception as exc:
                    row = dict(status='failed', error=str(exc), checked_at=now.isoformat(), latest=previous)
            latest = row['latest']
            age = (day-date.fromisoformat(latest['observation'])).days if latest else None
            row.update(cached=cached, age_days=age, stale=bool(row.get('error') or not latest
                       or age > limit or now-datetime.fromisoformat(row['checked_at']) > timedelta(days=1)))
            report['outcomes'][name] = row
            if not offline and not row['stale']:
                for r in rows:
                    if r['source'] == name and r['status'] == 'pending':
                        grade(r, latest, now)
        save()
        return report
