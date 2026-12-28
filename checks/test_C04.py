"""Exercise the forecast, exhibit and publisher spot-check entrypoints."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASELINES = ROOT / "evidence" / "baselines"


class ForecastAcceptance(unittest.TestCase):
    def command(self, script, *args, raw=None):
        return subprocess.run([sys.executable, "-B", str(BASELINES / script), *args],
                              cwd=ROOT, input=raw, capture_output=True, text=True)

    def scores(self, *args):
        result = self.command("score.py", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_training_fit_constant_and_trend_at_both_horizons(self):
        score = self.scores()
        first = {(row["series"], row["horizon"]): row for row in score["forecasts"]
                 if row["origin"] == "2015-Q1"}
        self.assertEqual((first["trend", 1]["persistence"], first["trend", 1]["ar1"]), (14, 15))
        self.assertEqual((first["trend", 4]["persistence"], first["trend", 4]["ar1"]), (14, 18))
        for horizon in (1, 4):
            self.assertEqual((first["constant", horizon]["persistence"], first["constant", horizon]["ar1"]), (7, 7))
        self.assertEqual(score["fit"]["trend"]["intercept"], 1)
        self.assertEqual(score["fit"]["trend"]["slope"], 1)
        self.assertEqual(score["fit"]["constant"]["slope"], 0)
        self.assertTrue(any(row["score_status"] == "target_unavailable" for row in score["forecasts"]))
        paired = {(row["series"], row["horizon"]): row for row in score["scores"]}
        self.assertEqual(paired["trend", 1]["paired_count"], 6)
        self.assertAlmostEqual(paired["trend", 1]["persistence"]["mae"], 7/6)
        self.assertEqual(paired["trend", 4]["paired_count"], 4)
        self.assertEqual(paired["trend", 4]["persistence"]["mae"], 17/4)
        self.assertEqual(paired["trend", 4]["ar1"]["mae"], 0)
        self.assertIsNone(paired["trend", 4]["interval_80_coverage"])

    def test_future_factor_cannot_change_an_earlier_forecast(self):
        baseline = self.scores()
        fixture = json.loads((BASELINES / "synthetic-quarterly.json").read_text())
        fixture["factors"].append({"id": "late", "value": 2, "available_at": "2015-06-01T00:00:00Z"})
        fixture["observations"].append({"series": "trend", "quarter": "2015-Q1",
                                         "released_at": "2015-05-01T00:00:00Z",
                                         "value": 1000, "factor_id": "late"})
        fixture["observations"].append({"series": "trend", "quarter": "2015-Q2",
                                        "released_at": "2015-07-16T00:00:00Z",
                                        "value": 1000, "factor_id": "late"})
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            path.write_text(json.dumps(fixture))
            challenged = self.scores("--fixture", str(path))
        for earlier, later in zip(baseline["forecasts"], challenged["forecasts"], strict=True):
            if earlier["origin"] == "2015-Q1":
                self.assertEqual(earlier, later)
        self.assertEqual(baseline["fit"], challenged["fit"])
        self.assertTrue(any(earlier != later for earlier, later in
                            zip(baseline["forecasts"], challenged["forecasts"], strict=True)
                            if earlier["origin"] == "2015-Q2"))

    def test_invalid_window_and_vintage_fail_closed(self):
        for move, expected in (({"quarter": "2020-Q1"}, "outside"),
                               ({"released_at": "2013-02-01T00:00:00Z"}, "chronology")):
            fixture = json.loads((BASELINES / "synthetic-quarterly.json").read_text())
            fixture["observations"][0].update(move)
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "fixture.json"
                path.write_text(json.dumps(fixture))
                result = self.command("score.py", "--fixture", str(path))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)

    def test_exhibits_use_upstream_synthetic_outputs_and_keep_gaps(self):
        result = self.command("exhibits.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["data_class"], "synthetic")
        self.assertEqual(report["fixed_payment"][0]["reference_basket_payment_cad"], 1000)
        self.assertEqual(report["fixed_payment"][1]["reference_basket_payment_cad"], 2500/3)
        self.assertIsNone(report["fixed_payment"][0]["actual_debt_service_pct"])
        self.assertTrue(report["buffer_margins"])
        self.assertTrue(all(row["observed_value"] is None for row in report["discrepancies"]))

    def test_joint_exposure_comes_from_both_population_weights(self):
        from contextlib import redirect_stdout
        from dataclasses import replace
        from io import StringIO
        from unittest.mock import patch
        from evidence.baselines import exhibits
        from evidence.population import synthetic_population

        # Both structures have the same single-variable margins. Count secured
        # debt only, even though the renter also carries unsecured debt.
        def population(structure):
            original = synthetic_population(structure)
            together = 2 if structure == "concentrated" else 1
            cells = []
            for cell in original.cells:
                owner = cell.household.tenure == "owner"
                empty = cell.household.liquid_buffer_ticks == 0
                cells.append(replace(cell, weight=together if owner == empty else 3 - together))
            return replace(original, cells=tuple(cells))

        output = StringIO()
        with patch.object(exhibits, "synthetic_population", population), redirect_stdout(output):
            exhibits.main()
        gaps = json.loads(output.getvalue())["discrepancies"]
        joint = next(row for row in gaps if row["catalog_source"] == "sfs-pumf")
        self.assertEqual(joint["synthetic_zero_buffer_and_secured_debt_share_range"], [1/6, 2/6])

    def test_spot_check_rejects_wrong_values_dates_and_identity_without_echo(self):
        rows = [{"refPer": f"{year}-{month:02d}-01", "frequencyCode": 6, "scalarFactorCode": 0,
                 "decimals": 1, "statusCode": 0, "securityLevelCode": 0, "value": 800.1}
                for year in range(2015, 2020) for month in range(1, 13)]
        for mutation, expected in (
            (None, "publisher comparison failed"),
            ("outside", "invalid CPI slice"),
            ("vector", "invalid CPI slice"),
        ):
            entries = [dict(row) for row in rows]
            if mutation == "outside":
                entries[-1]["refPer"] = "2020-01-01"
            body = [{"status": "SUCCESS", "object": {
                "responseStatusCode": 0, "productId": 18100004,
                "coordinate": "2.2.0.0.0.0.0.0.0.0", "vectorId": 1 if mutation == "vector" else 41690973,
                "vectorDataPoint": entries,
            }}]
            result = self.command("spot_check.py", "--stdin", raw=json.dumps(body))
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn(expected, result.stderr)
            self.assertNotIn("800.1", result.stderr)
