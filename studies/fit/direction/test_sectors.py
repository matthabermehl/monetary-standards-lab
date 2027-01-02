import unittest
from datetime import date

from .sectors import correct, contrast, groups


class SectorTest(unittest.TestCase):
    def test_no_future_state(self):
        rows = [dict(release=f'2020-0{m}-01', state=s) for m, s in
                [(1, 'recovery'), (4, 'slowdown'), (7, 'expansion')]]
        self.assertEqual(groups(rows), [1, 0])
        self.assertAlmostEqual(contrast([.05, -.02], groups(rows), [0, 1]), .07)
        with self.assertRaises(ValueError):
            groups(rows[::-1])

    def test_reit_split_and_cash(self):
        d = date(2021, 12, 30)
        closes = [20/.988, 20]
        cash = {d: .051}
        correct('XRE', [date(2021, 12, 29), d], closes, cash, {d: .29646})
        self.assertAlmostEqual(closes[0], 20)
        self.assertEqual(cash[d], .051)

    def test_no_duplicate_repair(self):
        t = date(2016, 3, 28)
        with self.assertRaises(ValueError):
            correct('ZIN', [t], [10], {t: .10}, {})

    def test_bank_events(self):
        a, b, c = date(2016, 5, 24), date(2016, 5, 26), date(2023, 9, 27)
        cash = {a: .072, b: .072}
        correct('ZEB', [a, b, c], [10]*3, cash, {})
        self.assertEqual(cash, {b: .072, c: .14})
        with self.assertRaises(ValueError):
            correct('ZEB', [a, b, c], [10]*3, cash, {})

    def test_real_replay_when_archived(self):
        import os
        from pathlib import Path
        from .sectors import run
        if not os.getenv('SECTOR_ARCHIVE'):
            self.skipTest('requires private sector and pulse archives')
        result = run(Path(os.environ['SECTOR_ARCHIVE']), Path(os.environ['GDP_PULSE']))
        for delay, data in result['delays'].items():
            self.assertEqual(data['marks'][0], f'2015-12-0{delay+1}')
            self.assertEqual(len(data['strong']), 44)
            self.assertEqual(sum(data['strong']), 27)
            for fund in data['funds'].values():
                self.assertAlmostEqual(fund['spread'], fund['means'][1]-fund['means'][0])
                for sector, xiu, excess in zip(fund['sector'], data['XIU'], fund['excess'], strict=True):
                    self.assertAlmostEqual(sector-xiu, excess)
                self.assertLess(fund['cagr'][25]['rule'], fund['cagr'][0]['rule'])
