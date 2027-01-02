import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from studies.fit.yearahead.test_issue import snapshot
from . import panel, locked


class PanelTest(unittest.TestCase):
    def test_input_dates(self):
        q = "2015Q1"
        row = snapshot()
        base = {71: list(row["history"].values())}
        cpi = {
            key: SimpleNamespace(available_on=date(2015, 2, 26), level=entry["CPI"])
            for key, entry in row["history"].items()
        }
        loaded = panel.snapshot(q, None, base, cpi)
        self.assertEqual(loaded["history"], row["history"])
        cpi["2014Q4"].available_on = date(2015, 4, 1)
        with self.assertRaises(ValueError):
            panel.snapshot(q, None, base, cpi)

    def test_warmup_and_public_call(self):
        self.assertEqual(len(set(panel.WARM)), 8)
        self.assertFalse(set(panel.WARM) & set(panel.ORIGINS))
        data = snapshot()
        sims = {
            k: v
            for k, v in zip(
                panel.projection.dates("2015Q1", 4) + ["2015Q1"], [0.0, 1.0, 2.0, 3.0, 4.0]
            )
        }
        call = locked.calls(data, data, sims, {"2015Q1": 5.0})
        y = {k: v["Y"]["point"] for k, v in call["methods"].items()}
        self.assertAlmostEqual(y["step"] - y["core"], 1.0)
        self.assertAlmostEqual(y["trailing"] - y["core"], 2.5)
        self.assertEqual(y["population"], 5.0)
        self.assertAlmostEqual(y["persist"], 100 * (171 / 167 - 1))
        self.assertEqual(call["target"], "2016Q1")

    def test_synthetic_seal_and_single_score(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            empty = {q: None for q in panel.ORIGINS}
            panel.replay.save(root / "forecasts.json", empty)
            panel.replay.save(root / "seal.json", dict(forecasts="bad"))
            with self.assertRaisesRegex(ValueError, "changed"):
                panel.grade(root, root)
            panel.replay.save(root / "seal.json", dict(forecasts=panel.digest(empty)))

            def fake(q, *args):
                end = panel.projection.index(q)
                return dict(
                    release="2026-02-27",
                    history={
                        panel.targets.quarter(i): dict.fromkeys(locked.model.KEYS, 100 + i)
                        for i in range(end)
                    },
                )

            with patch.object(panel, "snapshot", side_effect=fake), patch.object(
                panel, "price_panel"
            ):
                panel.grade(root, root)
                with self.assertRaises(FileExistsError):
                    panel.grade(root, root)
            stats = panel.replay.read(root / "scores.json")
            self.assertEqual(stats["measures"]["evaluation"]["Y"]["common"], [])
            self.assertEqual(len(stats["outcomes"]), 16)
