"""Replay checks including independent customs cells from the December file."""
import json
import os
from pathlib import Path
import unittest

from studies.fit.pulse import trade


class TradeTests(unittest.TestCase):
    def test_comparison(self):
        row = trade.compare((100, 70), (80, 60), 200)
        self.assertAlmostEqual(row['other_yoy_pct'], 50)
        self.assertAlmostEqual(row['us_contribution_pp'], 5)
        self.assertAlmostEqual(row['world_yoy_pct'], 25)
        self.assertAlmostEqual(row['us_share_pct'], 70)
        with self.assertRaises(ValueError):
            trade.compare((65, 70), (80, 60), 200)

    def test_rejects_replaced_vintage(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            (Path(tmp)/trade.FILE).write_bytes(b'updated vintage')
            with self.assertRaisesRegex(ValueError, 'different customs vintage'):
                trade.replay(Path(tmp))

    def test_policy(self):
        rows = trade.events()
        self.assertEqual(rows[-1]['announced'], '2026-12-31')
        self.assertIsNone(rows[-1]['effective'])
        dates = [r['effective'] for r in rows]
        self.assertNotIn('2026-08-19', dates)
        self.assertIn('2026-08-22', dates)
        self.assertIn('2025-03-07', dates)

    @unittest.skipUnless(os.environ.get('TRADE_RUN'), 'requires the private December vintage')
    def test_artifact(self):
        root = Path(os.environ['TRADE_RUN'])
        result = json.loads((root / 'trade.json').read_text())
        self.assertEqual(result, trade.replay(root))
        self.assertAlmostEqual(result['ex_energy']['ytd']['us_yoy_pct'], -1.22066, places=4)
        self.assertEqual(len(result['monthly']), 34 * 13)
        latest = {row['code']: row for row in result['latest']}
        self.assertEqual(latest['ALL']['us_k'], 47951818)
        self.assertEqual(latest['C19']['us_k'], 6166434)
        self.assertAlmostEqual(sum(row['us_contribution_pp'] for code, row in latest.items()
                                   if code != 'ALL'), latest['ALL']['us_contribution_pp'], places=4)
