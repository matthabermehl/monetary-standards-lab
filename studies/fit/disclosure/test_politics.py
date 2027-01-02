"""Synthetic examples. No archived spending amounts required."""
import unittest
from dataclasses import replace
from datetime import date

from studies.fit.disclosure import politics as p


class PoliticsTest(unittest.TestCase):
    def test_early_election_not_in_clock(self):
        # Ontario tabled a budget just before the 2014 dissolution.
        self.assertEqual(p.clock("ON", date(2014, 5, 1)), (17, False))
        self.assertEqual(p.clock("ON", date(2016, 2, 25)), (32, False))
        self.assertEqual(p.clock("ON", date(2017, 4, 27)), (14, False))
        self.assertEqual(p.clock("AB", date(2019, 2, 27)), (1, False))

    def test_regular_bc_date_as_known_before_snap_election(self):
        self.assertEqual(p.clock("BC", date(2017, 9, 1)), (44, True))
        self.assertEqual(p.clock("BC", date(2017, 11, 10)), (47, True))

    def test_missing_half_year_schedule(self):
        r = p.Record("BC", "Q2", date(2015, 11, 10), date(2016, 3, 31),
                     100, 20, date(2016, 6, 1), 80, 6, 100, 30)
        self.assertEqual(list(p.concentration([r]))[0]["benchmark"], 70)
        for row in (replace(r, authority=None), replace(r, authority=0), replace(r, scheduled=None)):
            with self.assertRaisesRegex(ValueError, "BC schedule"):
                list(p.concentration([row]))

    def test_before_and_after_transfer(self):
        self.assertEqual(p.clock("BC", date(2017, 2, 21)), (3, False))
        self.assertFalse(p.clock("BC", date(2017, 7, 17))[1])
        self.assertTrue(p.clock("BC", date(2017, 7, 18))[1])
        self.assertFalse(p.clock("BC", date(2018, 7, 18))[1])
        self.assertTrue(p.clock("Vancouver", date(2018, 11, 14))[1])

    def test_frozen_history_and_strict_close(self):
        sample = p.Record("Toronto", "June", date(2015, 9, 1), date(2015, 12, 31),
                          100, 20, date(2016, 6, 1), 80)
        pending = replace(sample, issue=date(2016, 9, 1), end=date(2016, 12, 31),
                          released=date(2017, 6, 1), actual=900)
        later = replace(sample, issue=date(2017, 9, 1), end=date(2017, 12, 31),
                        released=date(2018, 6, 1), actual=60, plan=200, booked=40)
        rows = p.replay([sample, pending, later, replace(later, issue=later.end)])
        self.assertEqual(len(rows), 1)
        for method in p.MODELS:
            self.assertAlmostEqual(rows[0][method], 160)
        altered = p.replay([sample, pending, replace(later, actual=999)])
        self.assertEqual(rows[0]["politics"], altered[0]["politics"])
        with self.assertRaises(ValueError):
            p.replay([sample, replace(later, released=later.issue)])

    def test_target_weight(self):
        rows = [dict(issuer="Toronto", end=2017, actual=100, forecast=x)
                for x in (90, 110)]
        rows.append(dict(issuer="Calgary", end=2017, actual=200, forecast=140))
        self.assertAlmostEqual(p.error(rows, "forecast"), 20)

    def test_september_figures_are_labels(self):
        older = p.Record("Toronto", "September", date(2015, 11, 10), date(2015, 12, 31),
                         110, 60, date(2016, 6, 1), 100, 9)
        newer = replace(older, issue=date(2017, 11, 10), end=date(2017, 12, 31),
                        released=date(2018, 6, 1), booked=70)
        call = dict(issuer="Toronto", stage="May-June", issue=date(2017, 9, 1),
                    end=newer.end, financial=120)
        result, = p.final_quarter([older, newer], [call])
        self.assertEqual((result["flat"], result["seasonal"], result["actual"]), (30, 48, 30))
        call["issue"] = date(2017, 10, 1)
        with self.assertRaises(ValueError):
            list(p.final_quarter([older, newer], [call]))

    def test_turnover_slope_requires_within_stage_contrast(self):
        before = p.Record("Toronto", "May-June", date(2013, 9, 3), date(2013, 12, 31),
                          100, 20, date(2014, 6, 20), 80)
        after = replace(before, issue=date(2015, 9, 3), end=date(2015, 12, 31),
                        released=date(2016, 6, 22), actual=100)
        singleton = p.Record("AB", "closing", date(2016, 2, 24), date(2016, 3, 31),
                             500, None, date(2016, 6, 29), 200)
        later = replace(before, issue=date(2017, 9, 3), end=date(2017, 12, 31),
                        released=date(2018, 6, 29))
        # Slope = .10 / (.50 + 1), intercept = .90 - slope / 2.
        for history in ([before, after], [before, after, singleton]):
            value, = p.predict(history, [later], ("new",))
            self.assertAlmostEqual(value, 90 - 10/3)
