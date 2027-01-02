"""Synthetic refresh checks. Public data checks are described in sources.md."""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import sources as s


class Sources(unittest.TestCase):
    def test_session(self):
        csv = ('Date,Symbol,Root Symbol,Expiry Date,Settlement Price,Volume\n'
               '2026-12-31,COAF27,COA,2027-02-01,97.22,0\n'
               '2026-12-31,COAG27,COA,2027-03-01,97.195,455\n'
               '2026-12-31,COAH27,COA,2027-04-01,97.11,25\n')
        def read(text):
            return s.coa(lambda name, url: text, date(2027, 1, 2))
        result = read(csv)
        self.assertIsNone(result['publication'])
        self.assertEqual(result['metrics']['2027-01']['implied_pct'], 2.78)
        for broken in (csv.replace('97.22', '0'), csv.replace('COAH27', 'COAF27'),
                       csv.replace('2027-03-01', '2027-02-01')):
            with self.assertRaises(ValueError):
                read(broken)

    def test_refresh(self):
        clock = datetime(2027, 1, 2, 14, tzinfo=timezone.utc)
        with TemporaryDirectory() as folder, patch.object(s, 'FEEDS', {}) as feeds:
            root = Path(folder)
            calls = []
            def good(get, day):
                calls.append(day)
                return dict(observation='2026-12-31', publication=None, metrics=dict(price=97))
            def bad(get, day):
                raise ValueError('missing month')
            def run(hours, offline=False):
                return s.refresh(root, offline, now=clock + timedelta(hours=hours))['sources']
            feeds.update(coa=good, trade=bad)
            self.assertTrue(run(0)['trade']['stale'])
            run(0.1)
            run(10, True)
            self.assertEqual(len(calls), 1)
            self.assertEqual(run(24)['coa']['status'], 'unchanged')
            self.assertEqual(len(list((root/'coa').glob('*/snapshot.json'))), 1)
            feeds['coa'] = bad
            failed = run(48)['coa']
            self.assertTrue(failed['stale'])
            self.assertEqual(failed['latest']['metrics']['price'], 97)
            self.assertTrue(run(48.1)['coa']['stale'])
            feeds['coa'] = lambda *args: dict(good(*args), metrics=dict(price=98))
            self.assertEqual(run(72)['coa']['latest']['metrics']['price'], 98)
            self.assertEqual(len(list((root/'coa').glob('*/snapshot.json'))), 2)
            feeds['coa'] = lambda *args: dict(good(*args), observation='2026-12-30')
            self.assertTrue(run(96)['coa']['stale'])

    def test_trade(self):
        series = []
        for vector, code, values in [(1567083280, 1, (1100, 800)), (1567083338, 3, (300, 200)),
                                      (1567083541, 10, (50, 40))]:
            for i, level in enumerate(values):
                points = [dict(refPer=f'{2025+n//12}-{n%12+1:02}-01', releaseTime='2026-03-01T08:30',
                               frequencyCode=6, scalarFactorCode=3, securityLevelCode=0, statusCode=0,
                               symbolCode=0, value=level+(100 if n == 12 and code == 1 else 0))
                          for n in range(13)]
                series.append(dict(status='SUCCESS', object=dict(productId=12100175, vectorId=vector+i,
                                   coordinate=f'1.2.{code}.{i+1}'+'.0'*6, vectorDataPoint=points)))
        def read():
            return s.trade(lambda *args: json.dumps(series), date(2026, 3, 2))
        result = read()
        self.assertEqual(result['observation'], '2026-01')
        self.assertEqual(result['metrics']['ex_energy']['world_k'], 900)
        self.assertAlmostEqual(result['metrics']['ex_energy']['us_yoy_pct'], 100/6)
        points[-1]['releaseTime'] = '2026-03-03T08:30'
        with self.assertRaisesRegex(ValueError, 'unusable'):
            read()
        points.pop()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            read()

    def test_survey(self):
        url = 'https://www.bankofcanada.ca/2028/02/market-participants-survey-fourth-quarter-of-2027/'
        older = url.replace('2028/02', '2027/11').replace('fourth', 'third')
        def get(name, source, path=False):
            if path:
                self.assertEqual(source, url)
                return Path(name)
            return (f'<a href="{older}" data-content-type="Market Participants Survey">'
                    f'<a class="new" data-content-type="Market Participants Survey" href="{url}">')
        meta = dict(issue='2027Q4', published='2028-02-03', modified='2028-02-03',
                    field_start='2027-12-01', field_end='2027-12-08')
        entries = [('rate', f'2028-{m:02}', 3) for m in range(1, 9)]
        entries += [(k, t, 2) for k in ('cpi', 'gdp') for t in ('2028Q4', '2029Q4')]
        with patch.object(s.surprises, 'survey', return_value=(meta, entries)):
            self.assertEqual(s.mps(get, date(2028, 2, 4))['metrics']['gdp']['2029Q4'], 2)
            with self.assertRaisesRegex(ValueError, 'invalid survey'):
                s.mps(get, date(2028, 2, 2))

    def test_trade_due(self):
        with TemporaryDirectory() as folder, patch.object(s, 'FEEDS', {}) as feeds:
            def run(month, time):
                feeds['trade'] = lambda *args: dict(observation=month, publication='2026-12-08',
                                                     metrics={})
                return s.refresh(folder, now=datetime.fromisoformat(time+'+00:00'))['sources']['trade']
            self.assertFalse(run('2026-10', '2027-01-07T13:29')['stale'])
            self.assertTrue(run('2026-10', '2027-01-07T13:30')['stale'])
            self.assertFalse(run('2026-11', '2027-01-07T15:00')['stale'])
            self.assertEqual(run('2026-11', '2027-02-04T15:00')['overdue_observation'], '2026-12')
