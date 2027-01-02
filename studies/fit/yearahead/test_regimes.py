"""Synthetic publication, persistence, revision and gap checks."""
import json
import unittest

from studies.fit.rolling.bank import period, quarter_index
from . import regimes


def sample(*business):
    start = quarter_index("2014Q1")
    return {period(start + i): dict(B=b, H=100 + 5*i, CPI=100)
            for i, b in enumerate(business)}


class RegimeTest(unittest.TestCase):
    def test_entry_persistence_and_exit(self):
        history = sample(100, 101, 102, 100, 98, 99, 99)
        cases = [
            ("2015Q1", "normal", "2014Q3"),
            ("2015Q2", "investment_stress", "2015Q1"),
            ("2015Q3", "investment_stress", "2015Q1"),
            ("2015Q4", "normal", "2015Q3"),
        ]
        for issue, state, confirmation in cases:
            row = regimes.assess(history, issue)
            self.assertEqual((row["state"], row["confirmed_through"]), (state, confirmation))
            self.assertEqual(row["features"]["investment_stress"], float(state == "investment_stress"))
        signals = regimes.assess(history, "2015Q2")["features"]
        self.assertAlmostEqual(signals["business_2q_pct"], -400/102)
        self.assertAlmostEqual(signals["housing_2q_pct"], 1000/110)

    def test_only_the_current_vintage_before_issue(self):
        history = sample(100, 101, 102, 100, 98)
        initial = regimes.assess(history, "2015Q2")
        history["2015Q2"] = history["2016Q2"] = None
        self.assertEqual(regimes.assess(history, "2015Q2"), initial)
        history["2014Q4"]["B"] = 97
        self.assertEqual(regimes.assess(history, "2015Q2")["state"], "normal")
        self.assertEqual(initial["state"], "investment_stress")
        with self.assertRaises(ValueError):
            regimes.assess(history, "2015Q5")

    def test_no_guess_across_a_gap(self):
        history = sample(100, 99, 98, 97, 99, 100)
        del history["2014Q3"]
        history["2015Q1"].pop("CPI")
        row = regimes.assess(history, "2015Q2")
        self.assertEqual(row["state"], "unknown")
        self.assertEqual(row["features"], {})
        self.assertIsNone(row["inflation_yoy_pct"])
        self.assertEqual(row["inflation_watch"], "unknown")
        self.assertEqual(regimes.assess(history, "2015Q3")["state"], "normal")
        history["2015Q2"]["H"] = float("nan")
        with self.assertRaises(ValueError):
            regimes.assess(history, "2015Q3")

    def test_pressure_watch_does_not_move_the_forecast(self):
        history = sample(100, 101, 102, 103, 104)
        initial = regimes.assess(history, "2015Q2")
        for price, expected in ((100, "below"), (101, "inside"), (103, "inside"), (104, "above")):
            history["2015Q1"]["CPI"] = price
            row = regimes.assess(history, "2015Q2")
            self.assertEqual(row["inflation_watch"], expected)
            self.assertEqual(row["features"], initial["features"])

    def test_review_dates_not_assumed_releases(self):
        row = regimes.assess(sample(100, 101, 102), "2015Q4")
        json.dumps(row, allow_nan=False)
        self.assertEqual(row["as_of"], "2015-12-31")
        self.assertEqual(row["reference"], "2015Q3")
        checks = {item["event"]: item["review_by"] for item in row["checks"]}
        for event in ("monthly_cpi", "boc_decision", "fiscal_commitment", "monthly_activity"):
            self.assertEqual(checks[event][:3], ["2016-01-31", "2016-02-29", "2016-03-31"])
        self.assertEqual(checks["provincial_plans"], checks["quarterly_accounts"])
        self.assertEqual(checks["quarterly_accounts"][0], "2016-03-31")
        self.assertEqual(checks["annual_revision"], ["2016-12-31"])


class WarningTest(unittest.TestCase):
    def test_onsets_left_boundary_and_unscored_reentry(self):
        history = sample(100, 101, 102, 103, 104, 101, 100, 100, 100, 99, 98)
        issues = [period(quarter_index("2015Q2") + i) for i in range(7)]
        histories = dict.fromkeys(reversed(issues), history)
        actuals = {issue: {"B": b} for issue, b in zip(issues, (-1, 0, -1, 2, 1, 0))}
        report = regimes.warning_report(histories, actuals)
        self.assertEqual(report["paired"], 6)
        self.assertEqual(report["counts"]["alert"], dict(hit=1, false_alarm=1, miss=1, correct_quiet=3))
        self.assertEqual(report["counts"]["quiet"]["miss"], 2)
        self.assertEqual(report["counts"]["persistence"]["hit"], 1)
        self.assertEqual(report["starts"]["alert"], [issues[2], issues[6]])
        self.assertEqual(report["starts"]["decline"], [issues[2]])
        self.assertIsNone(report["issues"][issues[6]]["decline"])
        self.assertEqual(report["issues"][issues[0]]["decline"], True)

    def test_incomplete_coverage_does_not_supply_a_quiet_origin(self):
        first = sample(100, 101, 102, 103, 104)
        later = sample(100, 101, 102, 103, 104, 99, 98)
        del first["2014Q1"]["B"]
        report = regimes.warning_report({"2015Q2": first, "2015Q4": later},
                                         {"2015Q2": {"B": 0}, "2015Q4": {"B": -1}})
        self.assertEqual(report["paired"], 1)
        self.assertEqual(report["starts"]["alert"], [])
        self.assertIsNone(report["issues"]["2015Q2"]["persistence"])
        with self.assertRaises(ValueError):
            regimes.warning_report({"2015Q4": later}, {"2015Q4": {"B": float("nan")}})
