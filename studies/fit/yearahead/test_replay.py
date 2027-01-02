"""Publication dates and source integrity for the joint forecast."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import accounts, model, replay
from .test_model import sample


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.histories = {accounts.quarter(i): sample(i) for i in accounts.ISSUES}
        self.outcomes = {
            accounts.quarter(i): dict.fromkeys(model.KEYS, 0.0) for i in accounts.SCORED
        }
        self.signals = {q: {} for q in self.histories}

    def test_results_cannot_change_the_past(self):
        args = self.histories, self.outcomes, self.signals
        selected, trials, calls = replay.run(*args)
        self.assertEqual(len(calls), 19)
        self.assertEqual(calls["2019Q3"]["target"], "2020Q3")
        self.assertEqual(calls["2018Q3"]["resolved"], 10)
        self.assertEqual(calls["2019Q3"]["resolved"], 14)
        self.assertEqual(trials["Y"]["mean"]["n"], 35)
        self.assertEqual(accounts.released("2015Q1"), "2016-05-31")
        self.outcomes["2015Q1"]["Y"] = -120.0
        choice2, trials2, after = replay.run(*args)
        self.assertEqual((selected, trials), (choice2, trials2))
        for q in list(calls)[:5]:
            self.assertEqual(after[q], calls[q])
        self.assertAlmostEqual(
            after["2016Q2"]["point"]["Y"] - calls["2016Q2"]["point"]["Y"], -120 / 9
        )
        self.assertEqual(after["2016Q2"]["core"], calls["2016Q2"]["core"])
        self.assertTrue(all("actual" not in item for item in calls.values()))

    def test_closed_window(self):
        self.outcomes["2018Q4"] = {}
        with self.assertRaises(ValueError):
            replay.run(self.histories, self.outcomes, self.signals)
        self.outcomes.pop("2018Q4")
        self.signals.pop("2016Q4")
        with self.assertRaises(ValueError):
            replay.run(self.histories, self.outcomes, self.signals)

    def test_source_and_missingness(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "structural.json").write_text('{"Y":1,"Y":2}')
            with self.assertRaises(ValueError):
                replay.read(p / "structural.json")
        with self.assertRaises(ValueError):
            model.forecast(
                sample(), "2015Q1", dict.fromkeys(model.KEYS, "mean"), {"investment_stress": 0}, []
            )

    def test_structural_archive(self):
        from hashlib import sha256
        import json
        from studies.fit.fiscal import replay as fiscal

        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "engine"
            archive.mkdir()
            frozen = (fiscal.HERE / "calibration.json").read_bytes()
            fit = json.loads(frozen)
            (root / "capture.json").write_text("{}")
            worlds = fiscal.DEVELOPMENT[:1]
            rows, grid = [], {}
            for law in ("uniform", "downturn"):
                grid[law] = {}
                for t in accounts.ISSUES:
                    q, target = accounts.quarter(t), accounts.quarter(t + 4)
                    grid[law][q] = {}
                    for case in ("baseline", "informed"):
                        failed = law == "uniform" and q == "2015Q1" and case == "baseline"
                        value = None if failed else dict.fromkeys(model.ALL, 0.0)
                        rows.append(
                            dict(
                                issue=q,
                                target=target,
                                law=law,
                                case=case,
                                world=worlds[0],
                                failure="failed" if failed else None,
                                value=value,
                                last=q if failed else target,
                                levels=[] if failed else [dict.fromkeys(model.KEYS, 100)] * 5,
                            )
                        )
                        grid[law][q][case] = dict(
                            attempted=1,
                            completed=int(not failed),
                            failures={"failed": 1} if failed else {},
                            means=value,
                            mcse=None if failed else dict.fromkeys(model.ALL),
                        )
            manifest = dict(
                training_sha256=fit["training_sha256"],
                calibration_sha256=sha256(frozen).hexdigest(),
                bank_manifest_sha256=sha256(b"{}").hexdigest(),
                parameters={law: entry["parameters"] for law, entry in fit["fits"].items()},
                study=2,
                worlds=worlds,
                branches=len(rows),
                grid=grid,
            )
            (archive / "paths.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            replay.save(archive / "manifest.json", manifest)
            replay.save(root / "structural.json", {})
            with self.assertRaisesRegex(ValueError, "comparison"):
                replay.structural_grid(root, root)
            export = {
                q: {k: v["means"] for k, v in pair.items()} for q, pair in grid["uniform"].items()
            }
            replay.save(root / "structural.json", export)
            self.assertIsNone(replay.structural_grid(root, root)[0]["2015Q1"]["baseline"])
            (root / "capture.json").write_text("changed")
            with self.assertRaisesRegex(ValueError, "inputs"):
                replay.structural_grid(root, root)
            (root / "capture.json").write_text("{}")
            arm = grid["downturn"]["2015Q1"]["baseline"]
            arm.update(completed=0, failures={"failed": 1})
            replay.save(archive / "manifest.json", manifest)
            with self.assertRaisesRegex(ValueError, "grid"):
                replay.structural_grid(root, root)
            del grid["downturn"]["2015Q1"]["baseline"]
            replay.save(archive / "manifest.json", manifest)
            with self.assertRaisesRegex(ValueError, "grid"):
                replay.structural_grid(root, root)

    def test_metrics(self):
        result = replay.point_metrics([(1, -1), (-1, 0), (-1, -2)])
        self.assertEqual(
            (result["n"], result["declines"], result["caught"], result["false"]), (3, 2, 1, 1)
        )
        self.assertAlmostEqual(result["mae"], 4 / 3)
        row = {
            "point": {"Y": 3},
            "actual": {"Y": 0},
            "interval": {"Y": dict(lo80=1, hi80=5, pooled80=3)},
        }
        band = replay.calibration([row], "Y", 80)
        self.assertEqual(
            (band["hits"], band["pooled_hits"], band["width"], band["score"]), (0, 1, 4, 14)
        )
