import os
import unittest
from pathlib import Path

from . import priced


class PricedTests(unittest.TestCase):
    def test_gap_and_change_can_disagree(self):
        r = dict(lead=1, realized=4.25, implied=4.5, origin='2024-01-31',
                 start='2024-02-01', expiry='2024-03-01', month='2024-02')
        event, = priced.events([dict(r, lead=2), r, dict(lead=1)],
                               {'2024-01-02': 100, '2024-02-01': 100+4*30/365})
        self.assertEqual(event['released'], '2024-03-01')
        self.assertEqual(event['surprise'], -25)
        self.assertAlmostEqual(event['change'], 25)
        self.assertEqual(event['level'], 225)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            priced.events([r, r], {'2024-01-02': 100, '2024-02-01': 101})

    @unittest.skipUnless(os.getenv('GDP_PULSE'), 'needs private COA and ETF archives')
    def test_archive(self):
        report = priced.run(Path(os.environ['GDP_PULSE']))
        first, third = [report[k]['events'] for k in ('first', 'third')]
        self.assertEqual([r['month'] for r in first], [r['month'] for r in third])
        self.assertEqual(len(first) + len(report['excluded']), 46)
        for a, b in zip(first, third, strict=True):
            self.assertTrue(a['origin'] < a['start'] < a['released'] < a['entry'] <
                            b['entry'] < a['exit'] < b['exit'])
        self.assertEqual(report['excluded'], ['2026-11'])
        self.assertEqual((first[0]['entry'], first[0]['exit']), ('2023-03-02', '2023-03-30'))
        self.assertEqual((third[0]['entry'], third[0]['exit']), ('2023-03-06', '2023-04-03'))
        for name, rows in [('first', first), ('third', third)]:
            audit = report[name]
            self.assertEqual(audit['positive_volume']['n'], 9)
            self.assertEqual(audit['nonoverlap']['n'], 41)
            winners = [r['XSB'] if r['realized'] > 100-r['settlement'] else r['XIU'] for r in rows]
            excess = [v-(r['XIU']+r['XSB'])/2 for v, r in zip(winners, rows, strict=True)]
            self.assertAlmostEqual(audit['all']['surprise']['net_vs_balanced_bp']['10'],
                                   sum(excess)/len(rows) - 20)
