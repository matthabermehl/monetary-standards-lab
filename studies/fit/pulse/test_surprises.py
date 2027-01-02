"""Synthetic causal-order checks and optional archived release replay."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import surprises as s


class SurpriseTests(unittest.TestCase):
    def test_clock_and_public_control(self):
        decisions = {"2026-09": ("2026-09-02", 2.25), "2026-10": ("2026-10-28", 2.5),
                     "2026-12": ("2026-12-09", 2.75)}
        issue = dict(issue="2026Q3", published="2026-11-09", field_end="2026-10-01")
        row = s.compare(issue, "rate", "2026-10", 2.25, decisions)
        self.assertEqual((row["status"], row["control"]), ("already_known", 2.25))
        row = s.compare(issue, "rate", "2026-12", 2.50, decisions)
        self.assertEqual((row["status"], row["control"], row["surprise"]), ("scored", 2.5, .25))
        self.assertEqual(row["field_control"], 2.25)
        self.assertIsNone(s.compare(issue, "rate", "2027-01", 2.5, decisions)["surprise"])
        with self.assertRaises(ValueError):
            s.compare(issue, "rate", "2026-09", 2.25, decisions)

    def test_bad_archive_and_missing_outcome(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch) / "archive"
            root.mkdir()
            (root / "manifest.json").write_text('{"files": {"decision": "incorrect"}}')
            (root / "decision").write_text("altered")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                s.replay(root.parent)
        with self.assertRaisesRegex(ValueError, "missing rate"):
            s.compare(dict(field_end="2026-10-01", published="2026-11-09"),
                      "rate", "2026-10", 2.25, {"2026-12": ("2026-12-09", 2.75)})

    def test_signed_error_and_weighting(self):
        rows = [dict(target="2024Q4", median=3, actual=2, control=2, surprise=-1),
                dict(target="2024Q4", median=1, actual=2, control=2, surprise=1)]
        scores = s.score([dict(r, field_control=2) for r in rows])
        self.assertEqual((scores["n"], scores["targets"]), (2, 1))
        self.assertEqual((scores["mae"], scores["bias_actual_minus_median"]), (1, 0))

    @unittest.skipUnless(os.getenv("MPS_ARCHIVE"), "set MPS_ARCHIVE for official data replay")
    def test_capture(self):
        root = Path(os.environ["MPS_ARCHIVE"])
        data = s.replay(root)
        self.assertEqual(data, json.loads((root / "summary.json").read_text()))
        rows = {(r["issue"], r["metric"], r["target"]): r for r in data["rows"]}
        self.assertEqual(rows["2026Q3", "rate", "2026-12"]["surprise"], .25)
        self.assertEqual(rows["2023Q1", "gdp", "2023Q4"]["median"], -.1)
        self.assertEqual(rows["2026Q3", "cpi", "2026Q4"]["median"], 3.)
        self.assertEqual(rows["2023Q1", "gdp", "2023Q4"]["released"], "2024-02-29")
        self.assertAlmostEqual(rows["2023Q1", "gdp", "2023Q4"]["actual"], .927445, places=5)
        self.assertAlmostEqual(rows["2025Q3", "cpi", "2025Q4"]["actual"], 2.24835, places=5)
        self.assertNotIn(("2022Q4", "cpi", "2023Q4"), rows)
        self.assertEqual(rows["2026Q3", "rate", "2026-10"]["status"], "already_known")
