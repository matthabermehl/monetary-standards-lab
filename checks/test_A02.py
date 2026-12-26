"""Exercise the metadata catalog through its public command."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "evidence" / "catalog"


class CatalogAcceptance(unittest.TestCase):
    def run_catalog(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(CATALOG / "inventory.py"), *args],
            cwd=ROOT, capture_output=True, text=True,
        )

    def test_cpi_has_one_publisher_key_per_development_month(self):
        result = self.run_catalog("cpi-ca-all")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        rows = report["development_month_keys"]
        self.assertEqual(
            [row["month"] for row in rows],
            [f"{year}-{month:02}" for year in range(2015, 2020) for month in range(1, 13)],
        )
        for row in rows:
            self.assertEqual(row, {
                "month": row["month"], "geo_id": 2, "product_group_id": 2,
                "vector": 41690973, "unit": "index (2002=100)",
            })
        self.assertEqual(report["observation_status"], "development_keys_verified_values_discarded")

    def test_restricted_source_only_returns_access_instructions(self):
        result = self.run_catalog("sfs-confidential")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(set(report), {"source_id", "access", "instructions"})
        self.assertIn("approved research", report["instructions"])
        blocked = self.run_catalog("sfs-confidential", "--artifact", "observations")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("not eligible", blocked.stderr)

    def test_cpi_public_observations_are_denied(self):
        result = self.run_catalog("cpi-ca-all", "--artifact", "observations")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not eligible", result.stderr)

    def test_missing_provenance_or_undeclared_units_stop_output(self):
        original = json.loads((CATALOG / "cpi-metadata.json").read_text())
        for change, expected in (
            ({"series_sha256": ""}, "provenance"),
            ({"unit": "percent"}, "unit"),
            ({"member_uom_code": 1}, "unit"),
            ({"coordinate": "3.2.0.0.0.0.0.0.0.0"}, "series identity"),
        ):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                metadata = Path(tmp) / "cpi.json"
                metadata.write_text(json.dumps(original | change))
                result = self.run_catalog("cpi-ca-all", "--cpi-metadata", str(metadata))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)

    def test_duplicate_or_missing_development_month_fails_closed(self):
        original = json.loads((CATALOG / "cpi-development-keys.json").read_text())
        for rows, expected in (
            (original["reference_dates"][1:], "missing"),
            (original["reference_dates"] + original["reference_dates"][:1], "duplicate"),
            (original["reference_dates"] + ["2020-01-01"], "out-of-window"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp:
                keys = Path(tmp) / "keys.json"
                keys.write_text(json.dumps(original | {"reference_dates": rows}))
                result = self.run_catalog("cpi-ca-all", "--cpi-keys", str(keys))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)

    def test_source_report_drops_unknown_fields(self):
        catalog = json.loads((CATALOG / "sources.json").read_text())
        for source in catalog["sources"]:
            source["observations"] = [{"value": "unpublished test data"}]
        with tempfile.TemporaryDirectory() as tmp:
            sources = Path(tmp) / "sources.json"
            sources.write_text(json.dumps(catalog))
            for source_id in ("policy-rate", "sfs-confidential", "cpi-ca-all"):
                with self.subTest(source_id=source_id):
                    result = self.run_catalog(source_id, "--sources", str(sources))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertNotIn("unpublished test data", result.stdout)

    def test_partial_and_late_coverage_is_visible(self):
        result = self.run_catalog()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        by_id = {row["source_id"]: row for row in report["sources"]}
        self.assertEqual(by_id["household-income-distribution"]["train"], "outside_cube_range")
        self.assertEqual(by_id["household-wealth-distribution"]["train"], "partial_cube_range")
        self.assertEqual(by_id["lending-rates"]["train"], "unknown")
        self.assertEqual(by_id["cpi-ca-all"]["development"], "within_cube_range")
