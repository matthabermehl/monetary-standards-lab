"""Checks for the synthetic screening exercise. The historical gate stays open."""
from dataclasses import replace
from fractions import Fraction
import unittest

from .recovery import RECHECK, SEARCH, compare, exercise, simulate, truth


class RecoveryTest(unittest.TestCase):
    def test_recovery_and_information(self):
        self.assertFalse(set(SEARCH) & set(RECHECK))
        results = exercise()
        self.assertEqual(len(results), 27)
        self.assertEqual(len({r.rules for r in results}), 27)
        reference, = [r for r in results if r.rules == truth()]
        self.assertEqual(reference.fit, (0, 0))
        self.assertEqual(reference.replay, (0, 0))
        self.assertTrue(any(r.fit[0] != 0 for r in results))
        self.assertEqual(sum(row.fit[0] == 0 for row in results), 6)
        self.assertEqual(sum(row.replay[0] == 0 for row in results), 4)
        self.assertEqual([r for r in results if r.fit[1] == 0], [reference])
        for row in results:
            if row.fit[1] == 0:
                self.assertEqual(row.fit[0], 0)
            for initial, later in zip(row.fit, row.replay):
                if initial != 0:
                    self.assertIsNone(later)

    def test_missingness_and_weighting(self):
        data = simulate(truth(), SEARCH)
        self.assertEqual(len(data.output), 24)
        self.assertEqual(len(data.payroll), 12)
        self.assertIn(None, data.cpi)
        self.assertIsNotNone(data.cpi[0])
        missing = replace(data, cpi=(None,) + data.cpi[1:])
        self.assertEqual(compare(data, missing), (0, None))
        self.assertEqual(compare(missing, data), (0, None))
        self.assertIsNone(compare(missing, replace(missing, payroll=()))[1])
        masked = replace(data, cpi=(None,) * len(data.cpi))
        self.assertIsNone(compare(masked, masked)[1])
        patch = replace(data, output=(data.output[0] + 2,) + data.output[1:],
                        payroll=tuple(x + 3 for x in data.payroll))
        self.assertEqual(compare(data, patch), (Fraction(1, 6), Fraction(55, 18)))

    def test_distinct_shocks_need_not_change_observations(self):
        panel = simulate(truth(), SEARCH)
        self.assertEqual(panel.output, (9, 6, 7, 2, 1, 1) * 4)
        self.assertEqual(panel.payroll, (320, 88, 40) * 4)
        frozen_wages = simulate(replace(truth(), wage=Fraction(0)), SEARCH)
        self.assertEqual(panel.output, frozen_wages.output)
        self.assertEqual(panel.cpi, frozen_wages.cpi)
        self.assertEqual(frozen_wages.payroll[:3], (304, 80, 40))
        self.assertEqual(compare(panel, frozen_wages), (0, Fraction(320, 9)))
        fixed_beliefs = simulate(replace(truth(), expectation=Fraction(0)), SEARCH)
        self.assertEqual(panel.output, fixed_beliefs.output)
        self.assertEqual(panel.payroll, fixed_beliefs.payroll)
        self.assertEqual(fixed_beliefs.cpi[2], 336)
        self.assertEqual(compare(panel, fixed_beliefs), (0, Fraction(64, 9)))
