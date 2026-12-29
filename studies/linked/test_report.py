"""Serial execution, paired contrasts and deliberate trace damage."""
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import followup, report, run
from .model import Scenario


class Evidence(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "run"
        self.cases = (("base-2.1", Scenario()), ("base-1.6", Scenario(1.6)))
        for module in (run, report):
            self.enterContext(patch.multiple(module, design=lambda: iter(self.cases),
                                             WORLDS=(53211, 53212), QUARTERS=12))

    def reseal(self, name):
        path = self.root / "complete.json"
        manifest = json.loads(path.read_text())
        manifest["hashes"][name] = run.digest(self.root / name)
        run.persist(path, manifest)

    def test_integration_and_missing_path(self):
        run.run(self.root)
        with self.assertRaises(FileExistsError):
            run.run(self.root)
        report.report(self.root, self.base / "output")
        annual = json.loads((self.base / "output/annual.json").read_text())
        low = annual["cases"][1]
        people = low["B"]["series"]["population_pct"]
        self.assertEqual(len(people), 3)
        self.assertEqual(people[0], 100.)
        with gzip.open(self.root / "quarters.csv.gz", "rt") as fp:
            totals = [int(r["output"]) for r in csv.DictReader(fp)
                      if r["case"] == "base-1.6" and r["arm"] == "B"]
        self.assertEqual(len(totals), 24)
        self.assertAlmostEqual(low["B"]["series"]["cumulative_output_pct"][-1], sum(totals) / 240000)
        self.assertLess(people[1], 100.)
        f = self.root / "worlds.csv"
        lines = f.read_text().splitlines()
        f.write_text("\n".join(lines[:-1]) + "\n")
        with self.assertRaisesRegex(ValueError, "changed worlds"):
            report.read_run(self.root)
        self.reseal("worlds.csv")
        with self.assertRaisesRegex(ValueError, "missing or reordered path"):
            report.read_run(self.root)

    def test_missing_bad_quarter_is_detected_even_after_hash_update(self):
        run.run(self.root)
        path = self.root / "quarters.csv.gz"
        with gzip.open(path, "rt") as src:
            lines = src.readlines()
        with gzip.open(path, "wt") as dest:
            dest.writelines(lines[:7] + lines[8:])
        self.reseal("quarters.csv.gz")
        with self.assertRaisesRegex(ValueError, "trace order"):
            report.report(self.root, self.base / "no")

    def test_paired_interaction_and_incomplete_path(self):
        # Under lower fertility B minus F is [3, 9], at replacement [1, 3].
        rows = {}
        for name, deltas in (("base-1.6", (3, 9)), ("base-2.1", (1, 3))):
            for i, w in enumerate(report.WORLDS):
                for arm in "FB":
                    value = 100 * i + (deltas[i] if arm == "B" else 0)
                    rows[name, w, arm] = dict(stop="", test=str(value))
        self.assertEqual(report.contrast(rows, "base-1.6", "test", "base-2.1"), (4, 2.))
        rows["base-2.1", 53212, "B"]["stop"] = "unfunded production"
        self.assertEqual(report.contrast(rows, "base-1.6", "test", "base-2.1"), (None, None))
        self.assertEqual(report.contrast(rows, "base-1.6", "test")[0], 6)

    def test_series_requires_every_path_at_the_horizon(self):
        point = dict.fromkeys(report.METRICS, 1.)
        with self.assertRaisesRegex(ValueError, "missing matched"):
            report.series([[point]])
        self.assertEqual(report.series([[point], [point] * 3])["gap_pct"], [1., None, None])

    def test_nonzero_twin_error(self):
        run.run(self.root)
        table = self.root / "worlds.csv"
        with table.open() as fp:
            rows = list(csv.DictReader(fp))
        rows[-1]["missing"] = str(int(rows[-1]["missing"]) + 1)
        with table.open("w", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        self.reseal("worlds.csv")
        with self.assertRaisesRegex(ValueError, "twin"):
            report.read_run(self.root)

    def test_birth_control_uses_both_matched_pairs(self):
        cases = (("stress_births-1.6", Scenario(1.6, stress=True, feedback=True)),
                 ("stress-1.6", Scenario(1.6, stress=True)), ("base-1.6", Scenario(1.6)))
        for module in (run, report):
            self.enterContext(patch.multiple(module, design=lambda: iter(cases), QUARTERS=104))
        with patch.multiple(followup, WORLDS=run.WORLDS, QUARTERS=104,
                            controls=lambda: iter([("births-1.6", Scenario(1.6, feedback=True))])):
            run.run(self.root)
            followup.control(self.root, self.base / "extra")
        primary = report.read_run(self.root)
        with (self.base / "extra/controls.csv").open() as fp:
            rows = list(csv.DictReader(fp))
        self.assertEqual(len(rows), 6)
        for row in rows:
            add = float(row["interaction_population_pct"])
            series = [float(primary[k, int(row["world"]), row["arm"]]["population_pct"]) for k, _ in cases]
            self.assertAlmostEqual(add + series[1] + float(row["population_pct"]), series[0] + series[2])
