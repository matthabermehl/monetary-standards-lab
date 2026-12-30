"""Synthetic search, measurement and reporting checks."""
import json
from unittest import TestCase
from studies.fit.labour.supply import quarter
from . import fit, replay
from .test_model import synthetic


class DesignTest(TestCase):
    def test_published_accounting_and_denominators(self):
        report = json.loads((replay.HERE / "report.json").read_text())
        calibration = json.loads((replay.HERE / "calibration.json").read_text())
        replay.selection(calibration, report["training_sha256"], report["training"])
        self.assertEqual(fit.fingerprint(calibration), report["calibration_sha256"])
        self.assertEqual(round(report["development"]["I_2014_16"], 2), -10.84)
        self.assertEqual(round(report["development"]["lagged_broad_2014_16"], 2), -10.75)
        for law in fit.LAWS:
            group = report["laws"][law]
            self.assertFalse(calibration["fits"][law]["passes"])
            self.assertEqual(set(group), set(replay.CONTROLS) | {"training"})
            self.assertEqual(sum(x["passes"] for x in group["training"]["checks"].values()), 3)
            for arm in group.values():
                self.assertFalse(arm["failures"])
                self.assertEqual(arm["worlds"], 128)
                for x in arm["estimates"].values():
                    self.assertEqual(x["mean"] is None, x["n"] < arm["worlds"])
            public = group["public"]["estimates"]
            self.assertEqual(public["asset_government_2014_16"]["n"], 0)
            self.assertEqual(public["no_capital_quarters"]["mean"], 19)
            self.assertGreater(public["new_capital_plans_gdp_share"]["mean"], 0)
            self.assertAlmostEqual(public["output_contribution_mean"]["mean"], public["Y_mean"]["mean"])
            self.assertEqual(group["no_bonds"]["estimates"]["gross_issuance_gdp_share"]["mean"], 0)
            self.assertEqual(group["funded_no_primary"]["estimates"]["gross_central_share"]["mean"], 0)
            self.assertEqual(group["funded_no_foreign"]["estimates"]["gross_foreign_share"]["mean"], 0)
            self.assertGreater(group["funded_contracts"]["estimates"]["gross_foreign_share"]["mean"], 0)

    def test_training_ids_and_grid(self):
        ids = fit.SEARCH+fit.CONFIRM+replay.TRAINING+replay.DEVELOPMENT
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len({fit.fingerprint(row) for row in fit.grid()}), 48)
        self.assertEqual(len(replay.TRAINING), 128)
        self.assertEqual(len(replay.DEVELOPMENT), 128)

    def test_decision_uses_previous_business_quarter_and_older_public_year(self):
        history = {quarter(i): 100 for i in range(-1, 13)}
        data = {"hours": history, "jobs": history}
        government = {"government_"+k: {"1997": 100, "1998": 115, "1999": 500}
                      for k in data}
        history[quarter(11)] = 110
        history[quarter(12)] = 200
        staff = fit.staffing(data, government, 12)
        self.assertEqual(staff[0].market_hours+staff[0].public_hours, 1_000_000)
        self.assertEqual(staff[0].market_jobs+staff[0].public_jobs, 1_000_000)
        self.assertEqual(staff[11], staff[0])
        self.assertEqual(staff[12].market_hours, 908820)
        self.assertEqual(staff[12].public_hours, 199870)

    def test_annual_targets_exclude_future(self):
        wages = {quarter(i): 100 for i in range(91)}
        wages[quarter(68)] = 1
        data = {"real_wage": wages, "productivity": wages}
        self.assertEqual(fit.targets(data)["real_wage_mean"], 0)
        self.assertGreater(fit.targets(data, development=True)["productivity_mean"], 0)

    def test_no_survivor_selection_or_weakening_existing_checks(self):
        observed = dict.fromkeys(fit.KEYS+fit.AUX, 0.)
        def evaluate(**changes):
            return fit.assess([dict(world=i, sample=observed|changes) for i in fit.SEARCH], observed)
        good = evaluate()
        misses = evaluate(C_mean=.201)
        large_wage_gap = evaluate(real_wage_mean=4.)
        failed = fit.assess([dict(world=1, failure="cash"), dict(world=2, sample=observed)], observed)
        self.assertIsNone(failed["score"])
        self.assertIsNone(fit.select([failed]))
        self.assertTrue(good["passes"])
        self.assertTrue(large_wage_gap["passes"])
        self.assertLess(good["score"], large_wage_gap["score"])
        self.assertFalse(misses["passes"])
        self.assertEqual(fit.select([failed, misses, large_wage_gap]), 2)
        self.assertEqual(fit.select([failed, misses]), 1)

    def test_historical_controls_start_on_same_innovations(self):
        base = synthetic(90)
        case = fit.Case(base.policy, base.oil, base.labour, base.p.conversion_growth)
        employment = {quarter(i): 100 for i in range(67, 88)}
        def run(name, jobs):
            row, = replay.batch((case, "uniform", fit.grid()[24], name, (153001,), True, jobs))
            return row
        original = run("public", employment)
        self.assertNotIn("failure", original)
        changed = run("public", employment | {"2016Q4": 200})
        self.assertEqual(original["trajectory"], changed["trajectory"])
        self.assertNotEqual(original["metrics"]["I_2014_16"], changed["metrics"]["I_2014_16"])
        self.assertEqual(original["metrics"]["lagged_broad_2014_16"],
                         changed["metrics"]["lagged_broad_2014_16"])
        protected = run("funded_contracts", employment)
        self.assertNotIn("failure", protected)
        self.assertNotEqual(protected["metrics"], original["metrics"])
        self.assertEqual(run("no_bonds", employment)["metrics"]["gross_issuance_ticks"], 0)

    def test_incomplete_level_or_world_never_averages_survivors(self):
        rows = [dict(world=1, metrics={"x": None}), dict(world=2, metrics={"x": 20.})]
        summary = replay.complete(rows)
        self.assertEqual(summary["x"], dict(mean=None, n=1, mcse=None))
        rows[1] = dict(world=2, failure="unable to pay")
        self.assertNotIn("estimates", replay.summarize(rows, (1, 2)))
        with self.assertRaises(ValueError):
            replay.summarize(rows, (2, 1))
