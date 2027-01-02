"""Synthetic checks of the release clock, annual growth and empirical tails."""
import unittest

from studies.fit.rolling.targets import quarter
from . import intervals


def example(n=72):
    return {quarter(t): dict(C=100., Y=100.) for t in range(n)}


class BandsTest(unittest.TestCase):
    def test_five_quarters_from_last_observed_level(self):
        panel = example()
        # At t=28 the reference forecast uses growth ending in t=4..23.
        # t=24 is the then-unknown denominator. t=28 is the numerator.
        panel[quarter(23)]["C"] = 120.
        panel[quarter(24)]["C"] = 80.
        panel[quarter(28)].update(C=100., Y=110.)
        errors = intervals.seed_errors(panel, "gap")
        self.assertEqual(len(errors), 44)
        self.assertAlmostEqual(errors[0], 20 / 20 - (25 - 10))

    def test_sparse_tail_and_pooled_sensitivity(self):
        panel = example()
        panel[quarter(71)]["Y"] = 110.
        band = intervals.estimate(panel, "Y", 3., [])
        self.assertEqual((band["n"], band["resolved_n"]), (44, 0))
        self.assertEqual((band["lo80"], band["hi80"]), (3., 3.))
        # One phase maximum is 10, the other three are zero.
        self.assertAlmostEqual(band["lo95"], .5)
        self.assertAlmostEqual(band["hi95"], 5.5)
        self.assertEqual(band["pooled95"], 0.)

    def test_released_errors_only_and_training_cutoff(self):
        panel = example(77)
        panel[quarter(76)]["Y"] = 200.
        band = intervals.estimate(panel, "Y", 1., [-8.])
        self.assertEqual((band["n"], band["seed_n"], band["resolved_n"]), (45, 44, 1))
        self.assertEqual((band["lo95"], band["hi95"]), (-1., 3.))
        with self.assertRaisesRegex(ValueError, "released"):
            intervals.estimate(example(76), "Y", 1., [-8.])
        with self.assertRaises(ValueError):
            intervals.estimate(panel, "Y", 1., [float("nan")])
        del panel[quarter(22)]
        with self.assertRaises(ValueError):
            intervals.estimate(panel, "Y", 1., [])

    def test_revision_uses_both_levels_from_each_vintage(self):
        history = {v: {t: {"Y": 0., "C": 0.} for t in range(1, v + 1)}
                   for v in range(71, 76)}
        history[71][68]["C"] = 10.
        history[71][71]["C"] = 10.
        history[72][71]["C"] = 20.
        history[72][72]["C"] = 90.   # outside the target year
        history[72][70]["Y"] = 5.
        pairs = intervals.revision_pairs(history, ("C", "Y"))
        before = intervals.known_revisions(pairs, "2015-05-28", 1)
        self.assertEqual(before, [])
        first, = intervals.known_revisions(pairs, "2015-05-29", 1)
        self.assertEqual((first["target"], first["first_date"]), ("2014Q4", "2015-03-03"))
        self.assertAlmostEqual(first["first"]["C"], 21.)
        self.assertAlmostEqual(first["later"]["gap"], 15.)
        self.assertAlmostEqual(first["revision"]["gap"], -6.)
        self.assertEqual(intervals.known_revisions(pairs, "2016-02-29", 4), [])
        fourth, = intervals.known_revisions(pairs, "2016-03-01", 4)
        self.assertAlmostEqual(fourth["revision"]["C"], -21.)

    def test_as_of_counts_and_common_sample(self):
        history = {v: {t: dict.fromkeys(intervals.REAL, 0.) for t in range(1, v + 1)}
                   for v in range(71, 91)}
        report = intervals.diagnostics(history)
        self.assertEqual(report["by_issue"]["2015Q1"]["by_lag"]["1"], {"n": 0})
        self.assertEqual(report["scored_targets"]["1"]["n"], 14)
        self.assertEqual(report["scored_targets"]["4"]["n"], 11)
        self.assertEqual(report["common_targets"]["1"]["n"], 11)
        # The 2019Q3 reference release is in November, after the final issue.
        history[90][89]["Y"] = 50.
        changed = intervals.diagnostics(history)
        self.assertEqual(report["by_issue"], changed["by_issue"])
        self.assertGreater(changed["scored_targets"]["1"]["Y"]["mae_pp"], 0)
