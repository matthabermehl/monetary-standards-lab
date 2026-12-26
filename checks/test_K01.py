"""Replay the note from the public synthetic inputs through its documented entry point."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "release" / "benchmark"


class ResearchNoteReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.runs = [Path(temporary.name) / name for name in ("run-1", "run-2")]
        for seed, destination in enumerate(cls.runs, 1):
            process = subprocess.run(
                [sys.executable, "-B", "-S", "-m", "release.benchmark.replay",
                 "--output-dir", str(destination)],
                cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": str(seed)},
                capture_output=True, text=True, check=False,
            )
            if process.returncode:
                raise AssertionError(process.stderr)
        cls.report = json.loads((cls.runs[0] / "results.json").read_text(encoding="utf-8"))

    def test_artifacts_reproduce_with_different_hash_seeds(self):
        filenames = {"results.json", "figure.svg"}
        for run in self.runs:
            self.assertEqual({path.name for path in run.iterdir()}, filenames)
        for name in filenames:
            self.assertEqual((self.runs[0] / name).read_bytes(), (self.runs[1] / name).read_bytes())
        self.assertEqual((NOTE / "figure.svg").read_bytes(), (self.runs[0] / "figure.svg").read_bytes())
        figure = ET.parse(self.runs[0] / "figure.svg").getroot()
        labels = list(figure.itertext())
        self.assertTrue(any("Synthetic" in label for label in labels))
        for value in ("−24.245", "−6.325", "−13.635", "−17.705", "+4.55"):
            self.assertIn(value, labels)

    def test_credit_fixture_keeps_all_people_and_detects_move_delay(self):
        cohort = self.report["cohort"]
        arms = cohort["arms"]
        for arm in arms.values():
            self.assertEqual((arm["funded_needs"], arm["eligible_needs"], arm["person_quarters"]),
                             (2, 3, 240))
        self.assertEqual({name: row["mean_shortfall"] for name, row in arms.items()}, {
            "level": "31/96", "cap": "9/40", "extension_only": "37/120", "share": "9/40",
            "cap_40": "9/40", "share_no_rebound": "9/40",
        })
        # Home 2 loses housing after the q6 sale. The q25 rental offer is affordable
        # once wages return, and its one-quarter move delay makes q26 first delivery.
        self.assertEqual(cohort["level_home_2"], {
            "sale_quarter": 6, "sale_ticks": 50_000, "recovery_ticks": 48_000,
            "move_quarter": 25, "first_rental_service_quarter": 26,
            "housing_gap_quarters": list(range(6, 26)),
        })
        cap = arms["cap"]
        self.assertEqual(cap["unsold_face_ticks"], 22_240)
        self.assertEqual(cap["unit_weight_net_baskets"], str(Fraction(179_700 - 205_000, 4_000)))
        self.assertAlmostEqual(cap["discounted_net_baskets"], 4.5497, places=4)

    def test_reference_scores_use_common_origins_and_keep_empirical_exclusions(self):
        forecast = self.report["forecasts"]
        trend = [row for row in forecast["scores"] if row["series"] == "trend"]
        self.assertEqual([(row["horizon"], row["paired_count"]) for row in trend], [(1, 6), (4, 4)])
        for row, expected in zip(trend, (7 / 6, 17 / 4), strict=True):
            self.assertAlmostEqual(row["persistence"]["mae"], expected)
            self.assertEqual(row["ar1"]["mae"], 0)
            self.assertIsNone(row["interval_80_coverage"])
        self.assertEqual(forecast["score_split"], "development")
        self.assertTrue(any(row["score_status"] == "target_unavailable" for row in forecast["forecasts"]))
        exhibits = self.report["benchmark_exhibits"]
        payments = exhibits["fixed_payment"]
        self.assertEqual([row["reference_basket_payment_cad"] for row in payments], [1000, 2500/3])
        self.assertTrue(all(row["observed_value"] is None for row in exhibits["discrepancies"]))
        exclusions = {row["source"] for row in self.report["manifest"]["exclusions"]}
        self.assertIn("sfs-confidential", exclusions)
        self.assertIn("matched-borrower-records", exclusions)
        self.assertIn("evaluation-2022-2025", exclusions)

    def test_sample_projection_is_separate_from_fixture_failure(self):
        inference = self.report["inference"]
        fixture = inference["fixture_analysis"]
        self.assertEqual(fixture["worlds"], 32)
        b = fixture["standards"]["B"]
        self.assertEqual(b["liquidity_counts"], {"neither": 32, "x_only": 0, "c_only": 0, "both": 0})
        self.assertEqual(b["bounds"]["V"]["estimate"], .05)
        limit = b["bounds"]["I"]
        self.assertAlmostEqual(limit["bound"], 1 - .003125 ** (1 / 32))
        self.assertFalse(limit["meets_margin"])
        self.assertFalse(limit["meets_precision"])
        planning = inference["hypothetical_planning"]
        self.assertEqual(planning["first_precision_world_count"], 131_072)
        self.assertIsNone(planning["confirmation_world_count"])
        self.assertAlmostEqual(planning["steps"][-2]["distances"]["B"]["I"], .00259, places=5)
        self.assertGreater(planning["higher_discordance_distance_at_selected_count"],
                           planning["steps"][-1]["distances"]["B"]["I"])
        self.assertEqual(self.report["manifest"]["status"], "draft")


if __name__ == "__main__":
    unittest.main()
