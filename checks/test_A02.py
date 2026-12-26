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

    def test_catalog_rejects_invalid_resolved_records(self):
        mutations = (
            ("policy-rate", {}, ("publisher", "url", "metadata_response_sha256"), "provenance"),
            ("policy-rate", {}, ("metadata_response_sha256",), "provenance"),
            ("gdp-expenditures", {}, ("url", "wds_response_sha256"), "provenance"),
            ("gdp-expenditures", {}, ("wds_response_sha256",), "provenance"),
            ("policy-rate", {"unit": "basis points"}, (), "unit"),
            ("policy-rate", {"frequency": "Monthly"}, (), "frequency"),
            ("cpi-ca-all", {"publisher_id": "11-10-0065-01"}, (), "identity"),
            ("cpi-ca-all", {"unit": "percent"}, (), "unit"),
        )
        for source_id, changes, removed, expected in mutations:
            catalog = json.loads((CATALOG / "sources.json").read_text())
            source = next(row for row in catalog["sources"] if row["source_id"] == source_id)
            source.update(changes)
            for field in removed:
                del source[field]
            with self.subTest(source_id=source_id, changes=changes, removed=removed):
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "sources.json"
                    path.write_text(json.dumps(catalog))
                    for selection in ((source_id,), (), ("--artifact", "instructions")):
                        result = self.run_catalog("--sources", str(path), *selection)
                        self.assertNotEqual(result.returncode, 0, result.stdout[:100])
                        self.assertEqual(result.stdout, "")
                        self.assertIn(expected, result.stderr)

    def test_record_policy_applies_to_all_output_paths(self):
        catalog = json.loads((CATALOG / "sources.json").read_text())
        sources = {row["source_id"]: row for row in catalog["sources"]}
        sources["policy-rate"]["public_artifacts"] = []
        sources["lending-rates"]["public_artifacts"] = ["metadata"]
        sources["sfs-confidential"]["public_artifacts"] = ["metadata", "instructions"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sources.json"
            path.write_text(json.dumps(catalog))
            for source_id, artifact in (("policy-rate", "metadata"), ("policy-rate", "instructions"),
                                        ("lending-rates", "instructions")):
                result = self.run_catalog("--sources", str(path), source_id, "--artifact", artifact)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("not eligible", result.stderr)
            for artifact in ("metadata", "instructions"):
                result = self.run_catalog("--sources", str(path), "--artifact", artifact)
                self.assertEqual(result.returncode, 0, result.stderr)
                by_id = {row["source_id"]: row for row in json.loads(result.stdout)["sources"]}
                self.assertNotIn("policy-rate", by_id)
                self.assertEqual("lending-rates" in by_id, artifact == "metadata")
                self.assertEqual(set(by_id["sfs-confidential"]), {"source_id", "access", "instructions"})
            sources["sfs-confidential"]["public_artifacts"] = ["metadata"]
            path.write_text(json.dumps(catalog))
            result = self.run_catalog("--sources", str(path), "sfs-confidential")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("not eligible", result.stderr)

    def test_unresolved_source_has_instructions_without_a_url(self):
        result = self.run_catalog("durable-goods", "--artifact", "instructions")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["access"], "unresolved")
        self.assertIn("No linked stock-by-age", report["instructions"])
        self.assertNotIn("None", report["instructions"])

    def test_known_public_fields_require_scalar_text_or_documented_arrays(self):
        hidden = {"observations": ["SYNTHETIC"]}
        mutations = (
            ("sfs-confidential", "instructions", hidden),
            ("policy-rate", "parameter_role", hidden),
            ("policy-rate", "parameter_role", None),
            ("policy-rate", "parameter_role", "  "),
            ("policy-rate", "rights", "unknown"),
            ("policy-rate", "rights", ["terms_apply"]),
            ("policy-rate", "public_artifacts", ["metadata", hidden]),
            ("policy-rate", "public_artifacts", ["metadata", "metadata"]),
            ("mortgage-delinquency", "publisher", hidden),
        )
        for source_id, field, value in mutations:
            catalog = json.loads((CATALOG / "sources.json").read_text())
            source = next(row for row in catalog["sources"] if row["source_id"] == source_id)
            source[field] = value
            with self.subTest(source_id=source_id, field=field, value=value):
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "sources.json"
                    path.write_text(json.dumps(catalog))
                    for selection in ((source_id,), (), ("--artifact", "instructions")):
                        result = self.run_catalog("--sources", str(path), *selection)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(result.stdout, "")
                        self.assertNotIn("SYNTHETIC", result.stderr)

    def test_cpi_provenance_and_summary_date_require_scalar_text(self):
        hidden = {"observations": ["SYNTHETIC"]}
        with tempfile.TemporaryDirectory() as tmp:
            metadata = Path(tmp) / "meta.json"
            catalog = Path(tmp) / "sources.json"
            meta = json.loads((CATALOG / "cpi-metadata.json").read_text())
            meta["cube_url"] = hidden
            metadata.write_text(json.dumps(meta))
            sources = json.loads((CATALOG / "sources.json").read_text())
            sources["metadata_checked_date"] = hidden
            catalog.write_text(json.dumps(sources))
            for selection in (("--cpi-metadata", str(metadata)), ("--sources", str(catalog))):
                with self.subTest(selection=selection):
                    result = self.run_catalog(*selection)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("SYNTHETIC", result.stderr)

    def test_partial_and_late_coverage_is_visible(self):
        result = self.run_catalog()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        by_id = {row["source_id"]: row for row in report["sources"]}
        self.assertEqual(by_id["household-income-distribution"]["train"], "outside_cube_range")
        self.assertEqual(by_id["household-wealth-distribution"]["train"], "partial_cube_range")
        self.assertEqual(by_id["lending-rates"]["train"], "unknown")
        self.assertEqual(by_id["cpi-ca-all"]["development"], "within_cube_range")
