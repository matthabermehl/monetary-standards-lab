import os
import unittest
from pathlib import Path

from . import events


class EventTests(unittest.TestCase):
    def test_no_implementation_no_effect(self):
        self.assertIsNone(events.windows('2026-12-31', None, '2026-10')['post'])
        w = events.windows('2026-07-20', '2026-10-30', '2026-10', '2026-08-22')
        self.assertEqual(w['missing'], ['2026-11', '2026-12', '2027-01'])
        self.assertEqual(w['post'], [])
        self.assertEqual(w['rollout'], ['2026-08', '2026-09', '2026-10'])

    def test_counterfactual_arithmetic(self):
        data = {('2024-01', 'T'): (100, 80), ('2025-01', 'T'): (90, 60)}
        x = events.change(data, ['2025-01'], 'T')
        self.assertEqual(x['gap_pp'], -75)
        self.assertEqual(x['other_change_k'], 10)
        self.assertEqual(x['world_change_k'], -10)
        self.assertEqual(x['offset_pct'], 50)
        data['2025-01', 'T'] = (59, 60)
        with self.assertRaises(ValueError):
            events.change(data, ['2025-01'], 'T')

    @unittest.skipUnless(os.getenv('TRADE_RUN') and os.getenv('dest'), 'private archives')
    def test_real_episodes(self):
        x = events.replay(Path(os.environ['TRADE_RUN']), Path(os.environ['dest'])/'events')
        self.assertEqual(len(x['actions']), 23)
        self.assertEqual(x['watch']['2026-11'], '2027-01-07')
        a = x['episodes']['vehicles']
        self.assertEqual(a['periods']['post']['months'], ['2025-06', '2025-07', '2025-08'])
        self.assertEqual(a['released_by'], '2025-10-07')
        self.assertAlmostEqual(a['periods']['post']['target']['offset_pct'], 87011/647242*100)
        self.assertEqual(a['match'], 'C15')
        self.assertGreater(a['contrast']['gap_pp'], 0)
        self.assertLess(a['periods']['post']['world_all_exports_yoy_pct']['411']['Volume index'], 0)
        self.assertIsNone(x['episodes']['scope']['contrast'])
        self.assertIsNone(x['episodes']['vehicle_notice']['contrast'])
        plan = x['vehicle_expansion_watch']
        self.assertEqual(plan['alternatives_pct']['cusma_automobiles_non_us_content'], 20)
        self.assertFalse(plan['additive'])
        self.assertIsNone(plan['uptake'])
