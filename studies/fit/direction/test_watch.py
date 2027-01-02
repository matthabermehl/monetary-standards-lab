import json
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.fit.direction import watch


class Watch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = datetime(2027, 1, 2, 9, tzinfo=watch.EAST)
        self.period, self.released = '2026-10', '2026-12-22'

    def get(self, url, body=None):
        if body:
            return json.dumps([dict(status='SUCCESS', object=dict(productId='23100216',
                              cubeEndDate=self.period+'-01', releaseTime=self.released+'T08:30'))]).encode()
        if 'c-eng.htm' not in url:
            return b'<h1>Other report</h1>'
        month = datetime.strptime(self.period, '%Y-%m').strftime('%B %Y')
        return (f'<meta name="dcterms.issued" content="{self.released}" />'
                f'<h1>Railway carloadings, {month}</h1> Released: {self.released} '
                'Railway carloadings, total tonnage 12.3 million tonnes +2.7% (12-month change)').encode()

    def run_watch(self, offline=False):
        with patch.object(watch, '_now', return_value=self.now):
            return watch.refresh(self.root, offline)

    def test_bad_ratios_do_not_hide_other_releases(self):
        original = watch._capture

        def capture(folder, key, *args):
            if key == 'orders':
                raise ZeroDivisionError("unavailable prior orders")
            return original(folder, key, *args)

        with patch.object(watch, '_get', side_effect=self.get), \
             patch.object(watch, '_release', return_value=(self.period, self.released)), \
             patch.object(watch, '_capture', side_effect=capture):
            result = self.run_watch()
            self.assertTrue(result['orders']['stale'])
            self.assertIn('ZeroDivisionError', result['orders']['error'])
            self.assertEqual(result['rail']['metrics'], {'rail_yoy': 2.7})

    def test_editions_and_failure(self):
        with patch.object(watch, '_get', side_effect=self.get) as get:
            first = self.run_watch()
            self.assertEqual(first['rail']['metrics'], {'rail_yoy': 2.7})
            self.assertTrue(first['orders']['error'])
            self.assertFalse(first['rail']['stale'])
            get.reset_mock()
            self.assertEqual(first, self.run_watch())
            get.assert_not_called()
            self.now += timedelta(days=1)
            self.run_watch()
            self.assertEqual(get.call_count, 1)
            self.now += timedelta(days=25)
            self.period, self.released = '2026-11', '2027-01-27'
            with patch.object(watch, '_get', side_effect=lambda u, body=None:
                              self.get(u, body) if body else b'<h1>Railway carloadings, November 2026</h1>'):
                result = self.run_watch()['rail']
                self.assertTrue(result['error'])
                self.assertEqual(result['period'], '2026-10')
            self.now += timedelta(days=1)
            self.assertEqual(self.run_watch()['rail']['period'], self.period)
            self.assertEqual(len(list((self.root/'watch'/'rail').glob('*/edition.json'))), 2)
            get.reset_mock()
            self.now += timedelta(days=50)
            self.assertTrue(self.run_watch(True)['rail']['stale'])
            get.assert_not_called()

    def test_date_guard_archive_and_retry(self):
        with patch.object(watch, '_get', side_effect=self.get) as get:
            self.assertTrue(self.run_watch(True)['rail']['stale'])
            get.assert_not_called()
            self.released = '2027-01-03'
            self.assertIsNone(self.run_watch()['rail']['period'])
            self.now += timedelta(days=1)
            self.assertTrue(self.run_watch()['rail']['metrics'])
            self.now += timedelta(hours=3)
            with patch.object(watch, '_get', side_effect=OSError):
                failed = self.run_watch()['rail']
                self.assertTrue(failed['stale'])
                self.assertEqual(failed['period'], self.period)
            get.reset_mock()
            self.now += timedelta(hours=1)
            self.assertEqual(self.run_watch()['rail'], failed)
            get.assert_not_called()
            self.now += timedelta(hours=2)
            self.assertIsNone(self.run_watch()['rail']['error'])
            (self.root/'watch'/'rail'/self.period/'bulletin.htm').write_bytes(b'changed')
            self.assertFalse(self.run_watch(True)['rail']['metrics'])
