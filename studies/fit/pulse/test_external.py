import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from . import external as e


class ExternalTest(unittest.TestCase):
    def test_month_end_and_growth(self):
        x = {date(2026, m, 1): float(m) for m in range(7, 13)}
        row = e.market(x, 119)
        self.assertAlmostEqual(row["growth"], 40)
        self.assertEqual(row["last"], "2026-11")
        with self.assertRaises(ValueError):
            e.market({d: v for d, v in x.items() if d.month != 10}, 119)

    def test_delay_uses_same_earlier_period_for_both(self):
        panels = {"gdp": {"2026-12": {116: 20, 117: 22, 118: 30}},
                  "imports": {"2026-12": {116: 20, 117: 18}, "2027-01": {118: 24}}}
        row = e.us(panels, 119)
        self.assertEqual(row["reference"], "2026Q2")
        self.assertAlmostEqual(row["gdp"], 10)
        self.assertAlmostEqual(row["imports"], -10)
        del panels["imports"]["2026-12"]
        with self.assertRaises(ValueError):
            e.us(panels, 119)

    def test_changed_source_fails(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in e.SOURCES:
                (root / filename).write_text("original")
            e.seal(root)
            (root / "DEXCAUS.csv").write_text("altered")
            with self.assertRaises(ValueError):
                e.verify(root)

    def test_no_lookahead_or_tie_credit(self):
        obs = {i: i for i in range(1, 73)}
        x = {i: dict(gdp=i, imports=i, fx=i, oil=i) for i in range(1, 73)}
        coef = e.fit(obs, x)
        obs[72] = 1e5
        self.assertEqual(coef, e.fit(obs, x))
        self.assertAlmostEqual(coef["mean"][0], (6 + 71) / 2)
        rows = [dict(actual=0., lag=0., predictions=dict(mean=0., domestic=0.)),
                dict(actual=-2., lag=0., predictions=dict(mean=-1., domestic=0.))]
        score = e.score(rows, "mean")
        self.assertEqual((score["mae"], score["sign"], score["change"]), (.5, 1, 1))

        self.assertEqual((score["declines"], score["detected"], score["false_alarms"]), (1, 1, 0))

    def test_first_and_last_targets_are_two_quarters_beyond_known_data(self):
        training = {t: {"Y": float(t)} for t in range(1, 72)}
        reported = {t: dict(Y=t, release=e.quarter(t+1)) for t in range(71, 119)}
        x = {t: dict(gdp=0, imports=0, fx=0, oil=0) for t in range(5, 120)}
        report = e.evaluate(training, reported, x, "Y", 119)
        first, last = report["rows"][0], report["rows"][-1]
        self.assertEqual((first["issue"], first["lag"], first["actual"]), ("2015Q1", 71, 73))
        self.assertEqual((last["target"], last["actual"]), ("2025Q4", 115))
        self.assertEqual(report["scores"]["omit_2020_21"]["all"]["n"], 35)
        self.assertNotIn("actual", report["latest"])
        reported[73]["Y"] = -100
        self.assertEqual(e.evaluate(training, reported, x, "Y", 119)["rows"][0]["predictions"],
                         first["predictions"])
