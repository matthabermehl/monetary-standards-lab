"""Deterministic controls for the regional replay."""

import json
import math
import os
from pathlib import Path
import random
import unittest

from . import regions, regions_data


class RegionalTests(unittest.TestCase):
    def setUp(self):
        self.sources = {"oil": 10_001}
        self.suppliers = {"oil": {"factory": 4, "port": 1}}
        self.grants = {"oil": 1, "factory": 1, "port": 1}

    def test_external_cash_settles_with_funded_suppliers_and_government(self):
        out = regions.settle(self.sources, self.suppliers, self.grants)
        self.assertEqual(out.retained, {"oil": 6501, "factory": 0, "port": 0})
        self.assertEqual(out.trade, {("oil", "factory"): 2000, ("oil", "port"): 500})
        self.assertEqual(out.grants, {("oil", "oil"): 333, ("oil", "factory"): 334, ("oil", "port"): 333})
        self.assertEqual(out.income(), {"oil": 6834, "factory": 2334, "port": 833})
        direct = regions.settle(self.sources, self.suppliers, self.grants, input_bps=0, royalty_bps=0)
        self.assertEqual(direct.income(), {"oil": 10_001, "factory": 0, "port": 0})

    def test_oil_income_loss_spreads_but_does_not_multiply(self):
        a = regions.settle(self.sources, self.suppliers, self.grants).income()
        b = regions.settle({"oil": 5000}, self.suppliers, self.grants).income()
        self.assertGreater(a["factory"], b["factory"])
        self.assertGreater(a["port"], b["port"])
        self.assertEqual(sum(a.values()) - sum(b.values()), 5001)
        with self.assertRaises(ValueError):
            regions.settle(self.sources, self.suppliers, self.grants, input_bps=9700, royalty_bps=301)
        with self.assertRaises(ValueError):
            regions.settle(self.sources, {"oil": {"nonparticipant": 4}}, self.grants)

    def test_existing_commitments_keep_completing_when_starts_stop(self):
        self.assertEqual(regions.advance(80, 0, .25), regions.Pipeline(80, 0, 20, 60))
        self.assertEqual(regions.advance(0, 100, 1), regions.Pipeline(0, 100, 0, 100))
        with self.assertRaises(ValueError):
            regions.advance(50, 15, 1.001)

    def test_oil_normalization_matches_export_basket_years(self):
        prices = {"1997Q1": 25.0, "2009Q4": 25.0, "2014Q1": 1_000.0, "2019Q3": 2_000.0}
        prices.update({f"{year}Q{quarter}": 10. * (year - 2009)
                       for year in range(2010, 2014) for quarter in range(1, 5)})
        self.assertEqual(regions.price_reference(prices), 25.0)
        prices["1997Q1"] = 2.0
        prices["2014Q1"] = 9_000.0
        self.assertEqual(regions.price_reference(prices), 25.0)
        prices["2013Q4"] += 10.0
        self.assertEqual(regions.price_reference(prices), 25.625)

    def test_forecast_only_uses_prior_state_and_training_target(self):
        dates = regions_data.quarters(1997, 2019)
        rng = random.Random(81)
        panel = {}
        for place in regions_data.PROVINCES:
            for measure, baseline in (("starts", 50), ("stock", 100), ("completions", 45)):
                panel[measure, place] = {day: baseline + rng.randrange(100) for day in dates}
        basis = regions.Network(
            dict.fromkeys(regions_data.PROVINCES, 1_000_000), dict.fromkeys(regions_data.PRODUCERS, 90_000),
            {source: {sink: 1 for sink in regions_data.PROVINCES if sink != source}
             for source in regions_data.PRODUCERS},
            dict.fromkeys(regions_data.PROVINCES, 1),
        )
        prices = {regions.quarter_label(day): rng.randrange(20, 100) for day in dates}
        initial, before = regions.forecast(panel, prices, basis, pipeline=True)
        # Extreme target and contemporaneous price changes may alter scoring of
        # that quarter. Predictions for the origin and training must be invariant.
        final = ("2019-07-01", "Alberta")
        for measure in ("starts", "stock", "completions"):
            panel[measure, final[1]][final[0]] *= 100
        prices[regions.quarter_label(final[0])] *= 100
        changed, after = regions.forecast(panel, prices, basis, pipeline=True)
        self.assertEqual(initial["quarters"], 19)
        self.assertEqual(initial["coefficients"], changed["coefficients"])
        self.assertEqual({k: row[0] for k, row in before.items()}, {k: row[0] for k, row in after.items()})
        self.assertNotEqual(before[final][1], after[final][1])

        # No observed exposure to completion risk for one training season.
        for day in dates:
            if day <= regions.TRAIN_END and day[5:7] == "10":
                panel["stock", "Alberta"][day] = 0
        self.assertEqual(regions.forecast(panel, prices, basis, pipeline=True)[0]["quarters"], 19)
        with self.assertRaisesRegex(ValueError, "completion rate.*Alberta"):
            regions.forecast(panel, prices, basis, pipeline=True, frozen_hazard=True)

    def test_housing_data_keeps_quarter_convention(self):
        spec = regions_data.SPECS[0]
        point = {"refPer": "2019-07-01", "refPerRaw": "2019-09-01", "frequencyCode": 9, "scalarFactorCode": 0,
                 "symbolCode": 0, "statusCode": 0, "securityLevelCode": 0, "value": 40,
                 "refPer2": "", "refPerRaw2": "", "releaseTime": "2019-10-30T08:30"}
        row = {"productId": spec.table, "coordinate": spec.coord, "vectorDataPoint": [point]}
        self.assertEqual(regions_data.read_points(row, spec, ("2019-07-01",)), {"2019-07-01": 40})
        for bad in ("2019-07-01", "2019-12-01"):
            row["vectorDataPoint"] = [point | {"refPerRaw": bad}]
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                regions_data.read_points(row, spec, ("2019-07-01",))

    def test_capture_reproduces_regional_benchmark_if_available(self):
        data = os.environ.get("REGIONAL_CAPTURE")
        oil = os.environ.get("REGIONAL_OIL")
        if not data or not oil:
            self.skipTest("private regional and oil captures required")
        paths = Path(data), Path(oil)
        observed = regions_data.load(paths[0])
        self.assertEqual((len(observed), sum(map(len, observed.values()))), (103, 3303))
        for place, total in (("Canada", 195535), ("Ontario", 70156), ("British Columbia", 31446)):
            self.assertEqual(sum(n for day, n in observed["starts", place].items() if day[:4] == "2015"), total)
        report = regions.run(*paths)
        published = json.loads(Path(__file__).with_name("regions-report.json").read_text())

        def verify(calculated, frozen):
            if isinstance(frozen, dict):
                self.assertEqual(calculated.keys(), frozen.keys())
                for key in frozen:
                    verify(calculated[key], frozen[key])
            elif isinstance(frozen, list):
                self.assertEqual(len(calculated), len(frozen))
                for a, b in zip(calculated, frozen, strict=True):
                    verify(a, b)
            elif type(frozen) is float:
                self.assertTrue(math.isclose(calculated, frozen, rel_tol=1e-10, abs_tol=1e-8))
            else:
                self.assertEqual(calculated, frozen)

        verify(report, published)
