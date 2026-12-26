"""Run the metadata and synthetic as-of workflows through their CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INGEST = ROOT / "evidence" / "ingest"


class IngestionAcceptance(unittest.TestCase):
    def command(self, program, *args):
        return subprocess.run([sys.executable, "-B", str(INGEST / program), *args],
                              cwd=ROOT, capture_output=True, text=True)

    def snapshot(self, as_of, *args):
        result = self.command("quarterly.py", "--as-of", as_of, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        panel = json.loads(result.stdout)
        self.assertEqual(panel["data_class"], "synthetic")
        return panel["quarters"]

    def test_rebuild_two_quarters(self):
        first, second = self.snapshot("2016-10-01T00:00:00Z")
        self.assertEqual(first["quarter"], "2016-Q1")
        self.assertEqual(first["cpi_index"], 110)
        self.assertAlmostEqual(first["cpi_inflation_yoy_pct"], 10)
        self.assertEqual(first["gdp_quarterly_cad"], 100000000)
        self.assertEqual(first["unemployment_pct"], 0)
        self.assertEqual(first["policy_rate_mean_pct"], 1)
        self.assertEqual(second["quarter"], "2016-Q2")
        self.assertEqual(second["cpi_index"], 132)
        self.assertAlmostEqual(second["cpi_inflation_yoy_pct"], 10)
        self.assertEqual(second["gdp_quarterly_cad"], 120000000)
        self.assertEqual(second["unemployment_pct"], None)
        self.assertIn("suppressed", second["unemployment_status"])
        self.assertEqual(second["policy_rate_mean_pct"], 2)

    def test_late_release_and_revision_preserve_earlier_information(self):
        first, second = self.snapshot("2016-07-31T13:00:00Z")
        self.assertEqual(first["gdp_quarterly_cad"], 100000000)
        self.assertIsNone(second["gdp_quarterly_cad"])
        self.assertIsNone(second["cpi_index"])
        self.assertEqual(second["gdp_status"], ["not_yet_available"])
        first_revision = self.snapshot("2017-01-01T00:00:00Z")[0]
        self.assertEqual(first_revision["gdp_quarterly_cad"], 110000000)
        self.assertEqual(self.snapshot("2016-07-31T13:00:00Z")[0], first)

    def mutate_fixture(self, change, expected):
        fixture = json.loads((INGEST / "synthetic-development.json").read_text())
        change(fixture)
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "fixture.json"
            cache.write_text(json.dumps(fixture))
            result = self.command("quarterly.py", "--as-of", "2016-10-01T00:00:00Z",
                                  "--cache", str(cache))
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn(expected, result.stderr)

    def test_cache_rejects_cross_split_future_and_duplicate_vintage(self):
        self.mutate_fixture(lambda f: f["rows"][0].update(period="2020-01-01"), "development")
        self.mutate_fixture(lambda f: f["rows"][0].update(available_at="2014-01-01T00:00:00Z"), "chronology")
        self.mutate_fixture(lambda f: f["rows"].append(f["rows"][0].copy()), "duplicate")

    def test_observation_rows_keep_as_of_provenance_and_status(self):
        result = self.command("quarterly.py", "--as-of", "2016-10-01T00:00:00Z", "--include-observations")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = {(row["measure"], row["reference_period"]): row for row in
                json.loads(result.stdout)["observations"]}
        self.assertEqual(rows["unemployment", "2016-05-01"]["status"], "suppressed")
        self.assertIsNone(rows["unemployment", "2016-05-01"]["raw_value"])
        self.assertEqual(rows["unemployment", "2016-02-01"]["raw_value"], 0)
        gdp = rows["gdp", "2016-01-01"]
        self.assertEqual(gdp["first_known_at"], "2016-05-09T12:30:00+00:00")
        self.assertEqual(gdp["available_at"], gdp["first_known_at"])
        self.assertEqual(gdp["raw_value"], 400)
        self.assertEqual(gdp["scalar_factor_code"], 6)
        self.assertEqual(gdp["transform_id"], "annual_rate_to_quarterly_flow")

    def test_wrong_unit_or_unrecognized_status_fails(self):
        self.mutate_fixture(lambda f: f["rows"][0].update(unit="percent"), "unit")
        self.mutate_fixture(lambda f: f["rows"][0].update(status_code=99), "status")

    def test_metadata_snapshot_identifies_all_five_series(self):
        result = self.command("metadata.py", "--snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["data_class"], "publisher_metadata")
        self.assertEqual({item["measure"] for item in report["series"]},
                         {"cpi", "gdp", "gdp_real", "unemployment", "policy"})
        self.assertEqual(next(s["vector"] for s in report["series"] if s["measure"] == "cpi"), 41690973)
        self.assertEqual(next(s["series_id"] for s in report["series"] if s["measure"] == "policy"), "V39079")
        self.assertTrue(all(len(item["body_sha256"]) == 64 for item in report["requests"]))
        self.assertTrue(all("value" not in item for item in report["series"]))
