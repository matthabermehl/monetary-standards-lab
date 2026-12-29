"""Replay Canadian releases, the stationary failure and the shared growth study offline."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from studies.fit.canada.crosscheck import compare
from studies.fit.canada.panel import acquire
from studies.fit.search.test_search import SearchTest  # include the synthetic recovery cases

FIT = Path("studies/fit")


class CanadianReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all(os.environ.get(key) for key in ("CANADA_WDS", "CANADA_DAILY")):
            raise RuntimeError("supply CANADA_WDS and CANADA_DAILY as described in studies/fit/README.md")
        cls.wds = Path(os.environ["CANADA_WDS"])
        cls.daily = Path(os.environ["CANADA_DAILY"])

    def command(self, module, *args):
        return subprocess.check_output([sys.executable, "-B", "-m", "studies.fit." + module, *args],
                                       text=True)

    def test_shared_model_reproduction(self):
        if not all(os.environ.get(key) for key in ("CANADA_CPI", "CANADA_SHARES")):
            self.fail("supply CANADA_CPI and CANADA_SHARES as described in studies/fit/README.md")
        expected = json.loads((FIT / "growing/report.json").read_text())
        with TemporaryDirectory() as cache:
            archive = Path(cache) / "search.json"
            result = json.loads(self.command("growing", self.wds, os.environ["CANADA_CPI"],
                                             os.environ["CANADA_SHARES"], archive))
            full = json.loads(archive.read_text())
        self.assertEqual(len(full["fit"]["candidates"]), sum(
            row["searched"] for row in result["specifications"].values()))

        def match(actual, reference, key):
            if isinstance(reference, dict):
                self.assertEqual(actual.keys(), reference.keys(), key)
                for field in reference:
                    match(actual[field], reference[field], f"{key}.{field}")
            elif isinstance(reference, list):
                self.assertEqual(len(actual), len(reference), key)
                for i, entry in enumerate(reference):
                    match(actual[i], entry, f"{key}[{i}]")
            elif isinstance(reference, float):
                self.assertAlmostEqual(actual, reference, places=8, msg=key)
            else:
                self.assertEqual(actual, reference, key)

        match(result, expected, "shared growth")

    def test_separate_archives(self):
        self.command("vintages.daily", "--cache", self.daily)
        coverage = json.loads((self.daily / "coverage.json").read_text())
        self.assertEqual(coverage, json.loads((FIT / "vintages/coverage.json").read_text()))
        rows, _, _ = acquire(self.wds)
        with (self.daily / "observations.csv").open() as source:
            issues = list(csv.DictReader(source))
        result = compare(rows, issues)
        self.assertEqual(result["counts"], {"same_release_volume_ratio": 42, "published_quarter_percent": 210})
        self.assertLessEqual(result["max_absolute_difference_pp"], .05)
        index = next(i for i, r in enumerate(issues) if r["available_at"] == "2014-11-28")
        for key in ("geography", "concept", "vintage"):
            altered = issues.copy()
            altered[index] = altered[index] | {key: "other"}
            with self.assertRaisesRegex(ValueError, "inconsistent release metadata"):
                compare(rows, altered)
        tampered = list(rows)
        tampered[-1] = (*tampered[-1][:-1], tampered[-1][-1] + 1)
        with self.assertRaisesRegex(ValueError, "unreconciled"):
            compare(tampered, issues)

    def test_dated_panel_and_development_scores(self):
        summary = json.loads(self.command("canada.panel", self.wds))
        frozen = json.loads((FIT / "canada/report.json").read_text())
        # A new retrieval can have different timestamps and later revised-only values.
        for key in ("vintages", "growth_rows", "training_rows", "training_pct"):
            self.assertEqual(summary[key], frozen[key])
        actual = json.loads(self.command("origins.score", self.wds / "growth.csv", "--summary"))
        expected = json.loads((FIT / "origins/development-summary.json").read_text())
        self.assertEqual(actual, expected)

    def test_growth_figure(self):
        from xml.etree import ElementTree
        self.command("canada.figure", self.wds)
        svg = ElementTree.parse(self.wds / "growth-gap.svg")
        dots = svg.findall(".//{*}circle")
        self.assertEqual(len(dots), 70)
        self.assertEqual(sum((float(dot.get("cx")) - 310) * (422 - float(dot.get("cy"))) < 0
                             for dot in dots), 5)
        self.assertIn("2009-Q2 · GDP -0.905% · Consumption +0.690%", "".join(svg.getroot().itertext()))

    def test_fixed_candidate_replication(self):
        extra = json.loads(self.command("canada.replication"))
        for mode, mean in (("sticky", .0013810591), ("flexible", .0016480108)):
            self.assertEqual(extra[mode]["worlds"], 64)
            self.assertAlmostEqual(extra[mode]["growth_pct"], mean, places=8)
            self.assertLess(extra[mode]["max_path_mean"], .02)

    def test_training_rejection_and_profiles(self):
        observed = json.loads(self.command("canada.experiment", self.wds))
        expected = json.loads((FIT / "canada/fit-summary.json").read_text())
        self.assertEqual(observed["status"], "no_admissible_fit")
        self.assertEqual(observed["retained"], 0)
        self.assertEqual(observed["failed_paths"], 0)
        trend = observed["trend_sensitivity"]
        self.assertEqual(trend["passing_counts"], expected["trend_sensitivity"]["passing_counts"])
        for key in ("common_volume_growth_pct", "observed_growth_spread_sd_pp",
                    "largest_completed_path_output_consumption_gap"):
            self.assertAlmostEqual(trend[key], expected["trend_sensitivity"][key], places=9)
        self.assertEqual(observed["moments"], expected["moments"])
        self.assertEqual(observed["unique_paths"], expected["unique_paths"])
        for name, row in observed["structures"].items():
            frozen = expected["structures"][name]
            self.assertEqual(row["searched"], row["replayed"])
            self.assertEqual(row["searched"], frozen["searched"])
            for batch in ("search", "replay"):
                actual = row["minimum_search_loss"][batch]
                saved = frozen["minimum_search_loss"][batch]
                self.assertAlmostEqual(actual["domain_equal"], saved["domain_equal"], places=9)
                for cell in saved["by_moment"]:
                    for key in ("residual", "mcse"):
                        self.assertAlmostEqual(actual["by_moment"][cell][key],
                                               saved["by_moment"][cell][key], places=9)
        self.assertEqual(len(observed["diagnostics"]), 4)
        for diag in observed["diagnostics"]:
            self.assertEqual(len(diag["profiles"]), 2)
            self.assertEqual([step["rank"] for step in diag["jacobian"]], [1, 1, 1])
