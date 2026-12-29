"""Worked cases for the lagged birth sensitivity."""

import unittest

from studies.grid.demography import ADULT_SURVIVAL

from .feedback import opening_cohorts, snapshot, transition
from .population import population


class FeedbackTests(unittest.TestCase):
    def test_no_shortfall_matches_all_years_of_original_path(self):
        for fertility in (1.6, 2.1):
            cohorts = opening_cohorts()
            for year in range(101):
                with self.subTest(fertility=fertility, year=year):
                    expected = population(4 * year + 1, fertility, "zero", "stable")
                    self.assertEqual(snapshot(cohorts), expected)
                cohorts = transition(cohorts, fertility, 0, 100)

    def test_years_use_only_last_years_realized_shortfall(self):
        opening = opening_cohorts()
        high = transition(opening, 2.1, 0, 100)
        low = transition(opening, 2.1, 25, 100)
        self.assertAlmostEqual(high[0], 1.0)
        self.assertAlmostEqual(low[0], 0.75)
        self.assertEqual(high[1:], low[1:])
        self.assertEqual(snapshot(high).workers, snapshot(low).workers)
        self.assertEqual(snapshot(high).retirees, snapshot(low).retirees)
        self.assertEqual(snapshot(high).children - snapshot(low).children, 0.25)
        self.assertLess(sum(snapshot(low).needs), sum(snapshot(high).needs))
        recovered = transition(low, 2.1, 0, 100)
        self.assertEqual(recovered[0], high[0])
        self.assertEqual(recovered[1], low[0])

    def test_zero_need_and_complete_shortfall(self):
        opening = opening_cohorts()
        self.assertEqual(transition(opening, 1.6, 0, 0), transition(opening, 1.6, 0, 100))
        self.assertEqual(transition(opening, 1.6, 100, 100)[0], 0)
        self.assertEqual(opening_cohorts(), opening)

    def test_age_twenty_mortality_and_last_age_exit(self):
        cohort = [0.0] * 85
        cohort[19] = 21.0
        cohort[84] = 20.0
        after = transition(tuple(cohort), 2.0, 0, 37)
        self.assertEqual(after[0], 1.0)
        self.assertEqual(after[20], 21.0 * ADULT_SURVIVAL)
        self.assertEqual(snapshot(after).retirees, 0)

    def test_missing_births_reduce_labor_and_later_retirees(self):
        higher = lower = opening_cohorts()
        for year in range(1, 67):
            higher = transition(higher, 2.1, 0, 100)
            lower = transition(lower, 2.1, 25 if year == 1 else 0, 100)
            with self.subTest(year=year):
                if year < 21:
                    self.assertEqual(snapshot(higher).workers, snapshot(lower).workers)
                if year == 21:
                    self.assertAlmostEqual(snapshot(higher).workers - snapshot(lower).workers,
                                           0.25 * ADULT_SURVIVAL)
                if year < 66:
                    self.assertEqual(snapshot(higher).retirees, snapshot(lower).retirees)
                if year == 66:
                    self.assertAlmostEqual(snapshot(higher).retirees - snapshot(lower).retirees,
                                           0.25 * ADULT_SURVIVAL)

    def test_reject_bad_shortfalls_or_cohorts(self):
        for missing, required in ((1, 0), (11, 10), (1, -1), (-1, 10), (0.5, 1), (True, 1)):
            with self.subTest(missing=missing, required=required), self.assertRaises(ValueError):
                transition(opening_cohorts(), 2.1, missing, required)
        with self.assertRaises(ValueError):
            snapshot((0.9, 0.0))
        with self.assertRaises(ValueError):
            transition(opening_cohorts(), float("nan"), 0, 1)


if __name__ == "__main__":
    unittest.main()
