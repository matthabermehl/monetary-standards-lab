"""Synthetic arithmetic, deliberate timing violations and reported anchors."""
import unittest

from studies.fit.execution.flexibility import airline, autumn, contractor, oil, second_half


class FlexibilityTest(unittest.TestCase):
    def test_separate_cash_from_orders(self):
        self.assertEqual(second_half(23000, 10000, 8, 7), (13, 1))
        with self.assertRaises(ValueError):
            second_half(10000, 23000, 8, 7)

    def test_only_uncommitted_part_cut(self):
        row = autumn(2016, "2015-11-07", 90, 80, 120, 70, "2017-02-03")
        self.assertEqual(row["financial"], 120)
        self.assertEqual(row["half_cut"], 100)
        self.assertEqual(row["gap_to_committed"], -10)
        for date, amount in [("2016-01-01", 80), ("2015-10-11", 130)]:
            with self.assertRaises(ValueError):
                autumn(2016, date, 90, amount, 120, 70, "2017-02-03")

    def test_rank_depends_on_denominator_and_year(self):
        pair15, pair16, oil15, oil16, *_ = oil()
        self.assertGreater(pair15["actual_over_plan_pct"], oil15["actual_over_plan_pct"])
        self.assertLess(pair16["actual_over_plan_pct"], oil16["actual_over_plan_pct"])
        self.assertLess(pair16["yoy_pct"], oil16["yoy_pct"])

    def test_reported_anchor(self):
        rows = list(contractor())
        self.assertEqual([r["year"] for r in rows], list(range(2015, 2019)))
        r = rows[2]
        self.assertEqual((r["financial"], r["actual"], r["awards"]), (17.32, 20.45, 1327))
        self.assertAlmostEqual(r["schedule"], 17.32 * 1304 / 1975)
        self.assertAlmostEqual(r["change"], 15.588)
        self.assertEqual([r["gap_to_committed"] for r in airline()],
                         [413, 735, 879, 368, 477, 531])
