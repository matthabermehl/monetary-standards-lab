"""Invented nominal survey releases. No later outcomes enter an earlier issue."""
from datetime import date
from unittest import TestCase

from . import provinces as p


def example():
    data = {}
    for y in p.DATES:
        for province in p.PROVINCES:
            for asset in p.ASSETS:
                data[y, province, asset] = {y - 1: 100, y: 110}
                if y > 2015:
                    data[y, province, asset][y - 2] = 120
    return data


class ProvinceTests(TestCase):
    def test_cadence(self):
        data = example()
        rows, _ = p.replay(data)
        self.assertEqual(len(rows), 19)
        self.assertEqual(rows["2015Q2"], {})
        self.assertAlmostEqual(rows["2015Q3"]["province_execution"], 10)
        self.assertEqual(rows["2015Q3"], rows["2016Q1"])
        self.assertAlmostEqual(rows["2016Q2"]["province_execution"], 0)
        self.assertEqual(p.latest(date(2016, 5, 9)), 2015)
        self.assertEqual(p.latest(date(2016, 5, 10)), 2016)

    def test_same_day_learning_and_no_future_outcomes(self):
        data = example()
        province, asset = p.PROVINCES[0], p.ASSETS[0]
        before = p.predict(data, 2016, province, asset, "partial")
        self.assertAlmostEqual(before["opening"], 120)
        self.assertAlmostEqual(before["first"], 100)
        self.assertAlmostEqual(before["actual"], 120)
        data[2017, province, asset][2016] = 999
        data[2017, province, asset][2015] = 500
        self.assertEqual(p.predict(data, 2016, province, asset, "partial"), before)

    def test_local_and_other_provinces_have_different_experience(self):
        data = example()
        province, asset = p.PROVINCES[0], p.ASSETS[0]
        data[2016, province, asset][2015] = 130
        calls = {m: p.predict(data, 2016, province, asset, m)["first"]
                 for m in ("local", "pooled", "others", "partial")}
        self.assertAlmostEqual(calls["local"], 130)
        self.assertAlmostEqual(calls["others"], 100)
        self.assertAlmostEqual(calls["pooled"], 103)
        self.assertAlmostEqual(calls["partial"], 110)

    def test_incomplete_year_is_unavailable(self):
        data = example()
        data[2017, p.PROVINCES[0], p.ASSETS[0]][2017] = None
        rows, _ = p.replay(data)
        self.assertEqual(rows["2017Q1"], {})
        self.assertIn("province_execution", rows["2018Q1"])

    def test_timing_and_revision_identity(self):
        data = example()
        _, annual = p.replay(data)
        report = p.diagnostics(annual)
        # 20 asset cells. Plan 110 vs provisional 100. Actual 120 vs 120.
        parts = report["components"][2015]["aggregate"]
        self.assertEqual(parts, dict(opening_revision=400, first_less_plan=-200,
                                     revision=400, change_surprise=-200))
        self.assertIsNone(report["components"][2018]["aggregate"]["revision"])
        self.assertEqual(report["provinces"]["opening"]["n"], 40)
        self.assertEqual(report["provinces"]["growth"]["n"], 30)
        self.assertEqual(report["aggregate"]["growth"]["n"], 3)
        self.assertEqual(report["after_cold_start"]["growth"]["n"], 20)

    def test_new_release_changes_only_later_features(self):
        data = example()
        before, _ = p.replay(data)
        for (year, province, asset), levels in data.items():
            if year >= 2017:
                levels[year] = 250
                levels[year - 1] = 130
                levels[year - 2] = 90
        after, _ = p.replay(data)
        self.assertEqual([k for k in before if before[k] != after[k]],
                         [k for k in before if k >= "2017Q1"])

    def test_asset_shares_determine_revision_effect_on_growth(self):
        data = example()
        province, asset = p.PROVINCES[0], p.ASSETS[0]
        for area in p.PROVINCES:
            data[2016, area, asset][2014] = 90
        data[2016, province, asset][2016] = 220
        _, annual = p.replay(data)
        call = annual[2016]["provinces"][province]["partial"]
        self.assertAlmostEqual(call["opening"], 90 + 120)
        self.assertAlmostEqual(call["first"], 200 + 100)
        self.assertAlmostEqual(call["actual"], 180 + 120)
        self.assertAlmostEqual(call["growth"], 100 * (300 / 210 - 1))

    def test_wrong_release_or_reference_year_rejected(self):
        coord = "2.2.1.1.0.0.0.0.0.0"
        row = {"productId": p.TABLE, "vectorId": 1, "coordinate": coord,
               "vectorDataPoint": [{"refPer": "2016-01-01"}]}
        with self.assertRaisesRegex(ValueError, "survey issue"):
            p._observations(lambda _: [row], {1: (2016, coord)})
        with self.assertRaisesRegex(ValueError, "survey period"):
            p._observations(lambda _: [row], {1: (2015, coord)})
