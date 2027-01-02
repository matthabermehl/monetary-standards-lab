"""Synthetic dated forecasts, including deliberate calendar and leakage failures."""
from copy import deepcopy
import unittest

from studies.fit.yearahead import accounts
from . import combine


def example():
    calls, panels = {}, {}
    outcomes = {k: {} for k in ("first", "revised", "staff", "dates")}
    for t in accounts.ISSUES:
        q = accounts.quarter(t)
        panels[t - 1] = [{"Y": 100}] * t
        methods = {k: {"Y": 0} for k in ("integrated", "bias", "persist", "core", "mean")}
        methods["baseline"] = {"Y": t - 72}
        calls[q] = dict(issue=q, target=accounts.quarter(t + 4), methods=methods,
                        structural={"baseline": methods["baseline"]},
                        watch={"state": "investment_stress" if t == 75 else "normal"})
        if t in accounts.SCORED:
            outcomes["dates"][q] = accounts.released(q)
            outcomes["first"][q] = {"Y": 1}
            outcomes["revised"][q] = {"Y": -1}
            outcomes["staff"][q] = {"Y": 2}
    return calls, outcomes, panels


class TestCombine(unittest.TestCase):
    def test_recenter_and_sign(self):
        self.assertEqual(combine.forecast(3, 4, None), 3)
        self.assertEqual(combine.forecast(3, 4, 6), 1)
        self.assertEqual(combine.forecast(3, 6, 4), 5)
        with self.assertRaises(ValueError):
            combine.forecast(3, float("nan"), None)

    def test_only_matured_pairs(self):
        calls, outcome, panels = example()
        rows = combine.issue(calls, outcome["first"], panels)
        self.assertEqual(rows["2016Q2"]["weight"], 0)
        self.assertAlmostEqual(rows["2016Q3"]["weight"], 1 / 3)
        self.assertEqual(rows["2016Q3"]["points"]["trailing"], 2.5)
        self.assertEqual(rows["2016Q3"]["bands"]["primary"]["resolved_n"], 2)
        self.assertEqual(rows["2016Q3"]["bands"]["primary"]["seed_n"], 44)
        altered = deepcopy(outcome["first"])
        altered["2015Q2"]["Y"] = -99
        rerun = combine.issue(calls, altered, panels)
        for q in rows:
            if q <= "2016Q2":
                self.assertEqual(rows[q], rerun[q])
        self.assertEqual(rerun["2016Q3"]["weight"], 0)
        altered["2015Q2"]["Y"] = 99
        self.assertEqual(combine.issue(calls, altered, panels)["2016Q3"]["weight"], 1)

    def test_keep_opening_and_never_bridge(self):
        calls, outcome, panels = example()
        rows = combine.issue(calls, outcome["first"], panels)
        scores = combine.score(rows, outcome)
        first = scores["first"]
        self.assertEqual(first["all"]["primary"]["n"], 15)
        self.assertEqual(first["paired"]["primary"]["n"], 14)
        self.assertEqual(first["paired"]["primary"]["mae"], 0)
        self.assertEqual(first["paired"]["primary"]["adjacent"]["n"], 14)
        self.assertEqual(first["omit_stress"]["primary"]["adjacent"]["n"], 12)
        self.assertEqual(first["omit_2017"]["primary"]["adjacent"]["n"], 9)
        self.assertEqual(first["paired"]["primary"]["bands"][80]["hits"], 14)
        self.assertEqual(scores["revised"]["paired"]["primary"]["mae"], 2)

    def test_wrong_endpoints_or_calibration(self):
        calls, outcome, panels = example()
        rows = combine.issue(calls, outcome["first"], panels)
        for q, row in rows.items():
            calls[q]["interval"] = {"Y": row["bands"]["integrated"]}
        for t in accounts.SCORED:
            panels[t + 4] = [{"Y": 100}] * (t + 5)
            panels[t + 4][-1] = {"Y": 101}
            outcome["revised"][accounts.quarter(t)]["Y"] = 0
        outcome["revised"]["2018Q3"]["Y"] = 1
        combine.verify(outcome, panels, calls, rows)
        outcome["revised"]["2015Q1"]["Y"] = 1
        with self.assertRaisesRegex(ValueError, "revised GDP"):
            combine.verify(outcome, panels, calls, rows)
        outcome["revised"]["2015Q1"]["Y"] = 0
        calls["2016Q4"]["interval"]["Y"] = {}
        with self.assertRaisesRegex(ValueError, "integrated band"):
            combine.verify(outcome, panels, calls, rows)

    def test_late_release_wrong_vintage_gap(self):
        calls, outcome, panels = example()
        outcome["dates"]["2015Q1"] = "2016-03-30"
        with self.assertRaisesRegex(ValueError, "release"):
            combine.score(combine.issue(calls, outcome["first"], panels), outcome)
        calls["2015Q2"]["target"] = "2016Q1"
        with self.assertRaisesRegex(ValueError, "target"):
            combine.issue(calls, outcome["first"], panels)
        del calls["2015Q2"]
        with self.assertRaisesRegex(ValueError, "calendar"):
            combine.issue(calls, outcome["first"], panels)
