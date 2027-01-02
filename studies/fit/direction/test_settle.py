"""Synthetic prospective checks."""
import json
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import settle as s


def clock(day):
    return datetime.fromisoformat(day+'T16:00:00').replace(tzinfo=timezone.utc)


def feed(name, day, observation, metrics):
    latest = dict(id='id', observation=observation, metrics=metrics,
                  retrieved_at=clock(day).isoformat(), publication=day if name == 'mps' else None)
    return {'sources': {name: dict(latest=latest, stale=False, checked_at=latest['retrieved_at'])}}


class Checks(unittest.TestCase):
    def test_hold(self):
        page = '<th data-date="2027-01-27">Jan</th><td>2.50</td>'
        release = ('<meta name="publication_date" content="2027-01-27">'
                   'maintained its target for the overnight rate at 2½%')
        def run(body):
            return s.decisions(lambda name, url: page if name == 'rates.html' else body,
                               date(2027, 1, 28))
        self.assertEqual(run(release)['metrics']['2027-01']['actual_pct'], 2.5)
        for bad in (release.replace('27"', '26"'), release.replace('½', '¼')):
            with self.assertRaises(ValueError):
                run(bad)

    def test_once(self):
        report = feed('mps', '2027-01-02', '2026Q3', {'rate': {'2027-01': 2.25, '2026-12': 2}})
        with TemporaryDirectory() as folder, patch.object(s, 'capture') as fetch:
            def run(day):
                return s.refresh(Path(folder), report, now=clock(day))
            fetch.side_effect = ValueError('failure')
            self.assertEqual(run('2027-01-02')['counts'], {'pending': 1, 'skipped': 1})
            report['sources']['mps']['latest']['metrics']['rate']['2027-01'] = 3
            event = dict(actual_pct=2.5, released='2027-01-27')
            fetch.side_effect = None
            fetch.return_value = dict(status='updated', checked_at=clock('2027-01-28').isoformat(),
                                      latest=dict(id='a', observation='2027-01-27',
                                                  metrics={'2027-01': event}))
            def settled(day):
                return [r for r in run(day)['forecasts'] if r['status'] == 'settled']
            first, = settled('2027-01-28')
            self.assertEqual(first['surprise_bp'], 25)
            event['actual_pct'] = 4
            self.assertEqual(settled('2027-01-29'), [first])

    def test_index(self):
        # Synthetic Friday through Monday, then ordinary business days.
        from datetime import timedelta
        days = [date(2027, 1, 29)+timedelta(days=i) for i in range(32)
                if (date(2027, 1, 29)+timedelta(days=i)).weekday() < 5]
        data = dict(seriesDetail={s.pricing.INDEX: dict(label='CORRA Compounded Index'),
                                  s.pricing.RATE: dict(label='Canadian Overnight Repo Rate Average (CORRA)')},
                    observations=[])
        v = 100
        for i, d in enumerate(days):
            row = {'d': str(d), s.pricing.INDEX: {'v': round(v, 8)}}
            if i+1 < len(days):
                row[s.pricing.RATE] = {'v': 3.65}
                v *= 1+.0001*(days[i+1]-d).days
            data['observations'].append(row)
        def parse():
            return s.corra(lambda *args: json.dumps(data), days[-1])
        snap = dict(parse(), id='test')
        self.assertEqual(set(snap['metrics']), {'2027-02'})
        event = snap['metrics']['2027-02']
        self.assertAlmostEqual(event['actual_pct'], (1.0003**4 * 1.0001**16-1)*36500/28, places=6)
        def grade(day, expiry):
            r = dict(target='2027-02', captured_at=clock(day).isoformat(), forecast_pct=4, expiry=expiry)
            s.grade(r, snap, clock('2027-03-01'))
            return r
        self.assertLess(grade('2027-01-31', '2027-03-01')['surprise_bp'], 0)
        self.assertEqual(grade('2027-02-01', '2027-03-01')['status'], 'skipped')
        self.assertEqual(grade('2027-01-31', '2027-03-02')['status'], 'skipped')
        data['observations'][2][s.pricing.INDEX]['v'] += .01
        with self.assertRaises(ValueError):
            parse()

    def test_stale_and_offline(self):
        report = feed('mps', '2027-01-02', '2026Q3', {'rate': {'2027-01': 2.25}})
        with TemporaryDirectory() as folder, patch.object(s, 'capture') as fetch:
            result = s.refresh(folder, report, True, now=clock('2027-01-02'))
            self.assertFalse(result['forecasts'])
            fetch.assert_not_called()
            fetch.side_effect = ValueError('down')
            report['sources']['mps']['stale'] = True
            result = s.refresh(folder, report, now=clock('2027-01-02'))
            self.assertFalse(result['forecasts'])
            self.assertTrue(result['outcomes']['mps']['stale'])
            self.assertEqual(result['outcomes']['coa']['error'], 'down')
            report['sources']['mps']['stale'] = False
            self.assertFalse(s.refresh(folder, report, now=clock('2027-01-05'))['forecasts'])

    def test_missed_and_late(self):
        snap = dict(id='x', metrics={'2027-03': dict(released='2027-03-03', actual_pct=2.5)})
        for month, reason in [('2027-01', 'missing'), ('2027-03', 'same-day')]:
            row = dict(target=month, forecast_pct=2.25, captured_at=clock('2027-03-03').isoformat())
            s.grade(row, snap, clock('2027-03-05'))
            self.assertEqual(row['status'], 'skipped')
            self.assertIn(reason, row['reason'])
            self.assertNotIn('surprise_bp', row)
