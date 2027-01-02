import unittest
from datetime import date

from . import pricing as p


class TestPricing(unittest.TestCase):
    def test_weekend_and_rate_units(self):
        days = [date(2024, 3, d) for d in (1, 4, 5)]
        ratio = (1 + .05 * 3 / 365) * (1 + .05 / 365)
        self.assertAlmostEqual(p.flat(days, 5), (ratio - 1) * 36500 / 4)
        self.assertAlmostEqual(p.annualized(105, 105 * ratio, 4), p.flat(days, 5))
        self.assertAlmostEqual(p.implied(97.22), 2.78)
        with self.assertRaises(ValueError):
            p.implied(0)

    def test_contract_and_information_boundary(self):
        self.assertEqual(p.contract(date(2026, 12, 31), 3), ('COAH27', '2027-03', '2027-04'))
        fix = {date(2026, 12, 30): 2.87, date(2026, 12, 31): 8}
        self.assertEqual(p.available(fix, date(2026, 12, 31)), 2.87)
        with self.assertRaises(ValueError):
            p.check_expiry('2027-04-02', '2027-04', date(2027, 4, 1))

    def test_errors_in_basis_points(self):
        rows = [dict(implied=3, corra=3.5, policy=3.25, realized=3.25),
                dict(implied=4, corra=3.5, policy=3.25, realized=3.5)]
        self.assertEqual(p.errors(rows)['mae_bp'], 37.5)
        self.assertEqual(p.errors(rows)['bias_implied_minus_realized_bp'], 12.5)

    def test_snapshot_when_supplied(self):
        import os
        from pathlib import Path
        if 'COA_SNAPSHOT' not in os.environ:
            self.skipTest('set COA_SNAPSHOT to a private price input directory')
        report = p.replay(Path(os.environ['COA_SNAPSHOT']))
        self.assertEqual([r['all']['n'] for r in report['results'].values()], [46, 45, 44])
        self.assertEqual([r['implied'] for r in report['latest']], [2.78, 2.805, 2.89])
        self.assertEqual([r['volume'] for r in report['latest']], [0, 455, 25])
        self.assertEqual(len(report['rows']), 144)
        self.assertTrue(all('realized' not in r for r in report['latest']))
        self.assertEqual({(r['symbol'], r['expiry']) for r in report['rows']
                          if r['quoted_expiry'] != r['expiry']}, {('COAU23', '2023-10-03')})
