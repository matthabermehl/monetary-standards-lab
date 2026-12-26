"""Acceptance cases for synthetic Canadian household-finance measures."""
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FINANCE = ROOT / "evidence" / "finance"
CUTOFF = "2019-07-20T00:00:00Z"


class FinanceAcceptance(unittest.TestCase):
    def run_report(self, cutoff=CUTOFF, *args):
        return subprocess.run([sys.executable, "-B", str(FINANCE / "moments.py"),
                               "--as-of", cutoff, *args],
                              text=True, capture_output=True, cwd=ROOT)

    def report(self, cutoff=CUTOFF, *args):
        run = self.run_report(cutoff, *args)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_unequal_balances_distinguish_delinquency_denominators(self):
        report = self.report()
        self.assertEqual(report["data_class"], "synthetic")
        self.assertEqual(report["geography"], "Ontario, Canada")
        self.assertEqual(report["coverage"], "fictional chartered-bank residential mortgages")
        self.assertEqual(report["period_end"], "2019-06-30")
        arrears = report["delinquency"]
        self.assertEqual(arrears["threshold_calendar_days"], 90)
        self.assertEqual(arrears["eligible_loan_count"], 2)
        self.assertEqual(arrears["delinquent_loan_count"], 1)
        self.assertEqual(arrears["loan_count_rate_pct"], 50)
        self.assertEqual(arrears["balance_rate_pct"], 25)

    def test_volume_weights_and_scheduled_service(self):
        report = self.report()
        self.assertEqual(report["advances"]["total_cents"], 40000000)
        self.assertEqual(report["advances"]["by_event_cents"], {"new_credit": 10000000, "renewal": 30000000})
        self.assertEqual(report["advances"]["weighted_annual_rate_pct"], 5.5)
        self.assertEqual(report["outstanding"]["balance_cents"], 40000000)
        self.assertEqual(report["outstanding"]["weighted_annual_rate_pct"], 5.75)
        self.assertEqual(report["debt_service"]["scheduled_principal_cents"], 300000)
        self.assertEqual(report["debt_service"]["scheduled_interest_cents"], 60000)
        self.assertEqual(report["debt_service"]["disposable_income_cents"], 4000000)
        self.assertEqual(report["debt_service"]["scheduled_service_pct"], 9)

    def test_missing_days_are_unknown_and_only_private_crosswalk_has_loan_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            crosswalk = Path(temp) / "crosswalk.json"
            report = self.report("2019-07-08T00:00:00Z", "--private-crosswalk", str(crosswalk))
            arrears = report["delinquency"]
            self.assertEqual(arrears["status"], "incomplete_days")
            self.assertIsNone(arrears["loan_count_rate_pct"])
            self.assertIsNone(arrears["balance_rate_pct"])
            self.assertEqual(arrears["unknown_day_loan_count"], 1)
            self.assertEqual(arrears["unknown_day_balance_cents"], 10000000)
            self.assertEqual(arrears["count_rate_bounds_pct"], [0, 50])
            self.assertEqual(arrears["balance_rate_bounds_pct"], [0, 25])
            records = json.loads(crosswalk.read_text())["missing_days"]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["loan_id"], "synthetic-a")
            self.assertIsNone(records[0]["days_past_due"])
            self.assertNotIn("synthetic-a", json.dumps(report))
            self.assertEqual(stat.S_IMODE(crosswalk.stat().st_mode), 0o600)

    def test_future_and_missing_validation_series_explicit(self):
        early = self.report("2019-07-01T00:00:00Z")
        self.assertEqual(early["advances"]["status"], "not_yet_available")
        self.assertIsNone(early["advances"]["total_cents"])
        self.assertEqual(early["delinquency"]["status"], "not_yet_available")
        late = self.report()
        self.assertEqual(late["series"]["cmhc_delinquency"]["status"], "unavailable")
        self.assertNotIn("synthetic-a", json.dumps(late))

    def test_invalid_bounds_due_date_and_duplicate_release_fail(self):
        def future_due(fixture):
            next(row for row in fixture["vintages"] if row["series"] == "loan_stock"
                 and row["available_at"].startswith("2019-07-12"))["rows"][0]["oldest_unpaid_due_on"] = "2019-07-03"

        for mutate, expected in (
            (future_due, "after the balance snapshot"),
            (lambda f: f.update(period_start="2020-04-01", period_end="2020-06-30"), "development split"),
            (lambda f: f["vintages"].append(f["vintages"][0].copy()), "duplicate series release vintage"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temp:
                fixture = json.loads((FINANCE / "synthetic-quarter.json").read_text())
                mutate(fixture)
                target = Path(temp) / "fixture.json"
                target.write_text(json.dumps(fixture))
                result = self.run_report(CUTOFF, "--fixture", str(target))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)

    def test_private_crosswalk_refuses_path_in_tracked_area(self):
        target = FINANCE / "crosswalk.json"
        result = self.run_report("2019-07-08T00:00:00Z", "--private-crosswalk", str(target))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("outside the repository", result.stderr)
        self.assertFalse(target.exists())
