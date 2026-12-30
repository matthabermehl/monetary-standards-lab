"""Synthetic formation replay and its normal command-line entrypoint."""
from contextlib import redirect_stdout
from dataclasses import fields, replace
from io import StringIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from studies.fit.adaptive.test_model import fixture
from studies.fit.continuity import model as legacy_model, replay as legacy_replay
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Shock
from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from studies.fit.labour.test_supply import fixture as supply_data
from studies.fit.network.allocation import KEYS as INDUSTRIES
from studies.fit.network.model import Policy
from . import __main__, replay
from .test_model import design as synthetic_design


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        p, labour, policy, signals = fixture(90)
        design = {f.name: getattr(policy, f.name) for f in fields(policy)}
        cls.legacy = legacy_replay.Case(p, labour, legacy_model.Design(**design, liquidity=.8), signals)
        cls.tape = (Shock(),) * 90
        cls.runs = cls.legacy.run(cls.tape)
        cls.actual = metrics.trajectory(cls.runs["F"].rows)
        cls.case = replay.Case(p, labour, synthetic_design(cls.legacy.policy), signals)

    def test_benchmarks_and_controls_change_only_the_registered_inputs(self):
        data = supply_data()
        data["mfp"]["2013"] = 101
        policy = Policy((2, 1, 1, 1, 5), (1.,)*5, ((0, 8, 1, 0, 1),)*5, .55)
        prices = dict.fromkeys((quarter(i) for i in range(-12, 91)), 50.)
        foreign = {name: dict.fromkeys(prices, 1.) for name in
                   ("cad_per_usd", "exports_real", "equipment_relative_price")}
        median = dict(cash_to_revenue=.075, borrowings_to_revenue=.275,
                      operating_margin=.08, interest_coverage=4.)
        panel = {"training_summary": dict.fromkeys((*INDUSTRIES, "nonfinancial"),
                 dict(first="1999", last="2013", years=15, median=median))}
        basis = dict(adaptive=dict(external=dict(export_share=.2, export_growth=0.)),
                     renewal=dict(measurement=dict(conversion_growth=.004),
                                  household=dict(chequable_deposits_to_quarterly_expenditure=dict(median=.8))),
                     continuity=dict(survey=dict(gain=.35, credibility=.8),
                                     savings=dict(rule=dict(term_share=.55, liquid_quarters=.62, maturity=4)),
                                     weights=[.35, .25, .10, .28, .02]), formation={})
        selected = dict(drift=.002, technology_sd=0., demand_sd=0., cost_sd=0.)
        frozen = dict(selected, drift=.003)
        renewal = dict(frozen, technology_sd=.007, demand_sd=.002, cost_sd=.004)

        def design_from_legacy(policy, panel, basis):
            previous = legacy_replay.fit.design(policy, panel, basis)
            return synthetic_design(previous)

        with patch.object(replay.fit, "design", design_from_legacy):
            cases = replay.cases(data, prices, policy, basis, panel, foreign, selected, frozen, renewal)
        full = cases["formation"]
        old = cases["continuity"]
        same = cases["continuity_same_parameters"]
        self.assertEqual(same, replace(old, p=full.p, labour=full.labour))
        self.assertNotEqual(old.labour, same.labour)
        self.assertIs(type(old), legacy_replay.Case)
        self.assertEqual(cases["common_prior"], replace(full, common=True))
        flags = dict(payroll_cash=dict(cash_basis="payroll"), inherited_cash=dict(cash_basis="inherited"),
                     prior_opening=dict(run_in=False), prior_replacement=dict(defer_replacement=False),
                     prior_expansion=dict(exposed_expansion=False), prior_assets=dict(asset_demand=False),
                     prior_savings=dict(renewed_savings=False), prior_horizon_beliefs=dict(horizon_beliefs=False),
                     prior_projects=dict(defer_replacement=False, exposed_expansion=False),
                     prior_opening_projects=dict(run_in=False, defer_replacement=False, exposed_expansion=False),
                     extra_lag=dict(extra_lag=True), omit_crisis=dict(omit_crisis=True),
                     pressure_level=dict(pressure="level"), no_pressure=dict(pressure="off"),
                     inherited_context=dict(run_in=False, defer_replacement=False, exposed_expansion=False,
                                            asset_demand=False, renewed_savings=False, horizon_beliefs=False))
        for name, changes in flags.items():
            with self.subTest(name=name):
                self.assertEqual(cases[name], replace(full, policy=replace(full.policy, **changes)))
        restored = cases["restored_shocks"]
        self.assertEqual(restored, replace(full, p=replace(full.p, technology_sd=.007, demand_sd=.002, cost_sd=.004)))

    def test_training_and_development_use_distinct_studies(self):
        self.assertEqual(set(replay.TRAINING_CASES),
                         {"formation", "continuity", "continuity_same_parameters",
                          "payroll_cash", "inherited_cash"})
        self.assertEqual(replay.TRAINING_WORLDS, range(122001, 122129))
        self.assertEqual(replay.DEVELOPMENT_WORLDS, range(123001, 123129))
        target = measures(self.legacy.run(self.tape[:67])["F"].rows, detail=False)
        with patch.object(replay, "TRAINING_WORLDS", (122001,)), \
                patch.object(replay, "DEVELOPMENT_WORLDS", (123001,)), \
                patch.object(replay, "innovations", side_effect=lambda _world, length, **kw: self.tape[:length]) as draws:
            windows, _, archive = replay.replay(("uniform", "continuity", self.legacy, target, self.actual))
        self.assertEqual([c.args for c in draws.call_args_list], [(122001, 67), (123001, 90)])
        self.assertEqual([c.kwargs for c in draws.call_args_list],
                         [{"study": 1, "law": "uniform"}, {"study": 2, "law": "uniform"}])
        self.assertEqual(set(windows), {"training", "development"})
        self.assertEqual({(r["window"], r["world"]) for r in archive},
                         {("training", 122001), ("development", 123001)})
        self.assertEqual(windows["development"]["distinct_gdp_paths"], {"F": 1, "B": 1, "K": 1})

    def test_full_inherited_context_preserves_continuity_paths(self):
        inherited = replace(self.case, policy=replace(
            self.case.policy, run_in=False, defer_replacement=False, exposed_expansion=False,
            asset_demand=False, renewed_savings=False, horizon_beliefs=False))
        for arm, run in inherited.run(self.tape).items():
            expected = self.runs[arm]
            self.assertEqual((run.failure, run.rows), (expected.failure, expected.rows))
            for state, previous in zip(run.states, expected.states, strict=True):
                names = [f.name for f in fields(previous)]
                self.assertEqual(tuple(getattr(state, key) for key in names),
                                 tuple(getattr(previous, key) for key in names))
        with patch.object(replay, "DEVELOPMENT_WORLDS", (123001,)), \
                patch.object(replay, "innovations", return_value=self.tape):
            _, previous, previous_log = replay.replay(("uniform", "continuity_smoke", self.legacy, {}, self.actual))
            _, current, current_log = replay.replay(("uniform", "inherited_context", inherited, {}, self.actual))
        replay.assert_inherited(current, previous)
        self.assertEqual(replay.paths(current_log, replay.ARMS), replay.paths(previous_log, replay.ARMS))
        changed = {arm: {123001: dict(rows[123001])} for arm, rows in current.items()}
        changed["F"][123001]["Y_mean"] += 1.
        with self.assertRaisesRegex(ArithmeticError, "changed continuity metrics in F"):
            replay.assert_inherited(changed, previous)

    def test_formation_dispatch_removes_imputation_and_retains_failures(self):
        second = tuple(list(self.tape))
        partial = replace(self.runs["B"], rows=self.runs["B"].rows[:3], states=self.runs["B"].states[:3],
                          failure="quarter 3: synthetic")
        with patch.object(replay.Case, "run", side_effect=[self.runs, dict(self.runs, B=partial, K=partial)]), \
                patch.object(replay.diagnostics, "extra", return_value={"world_probe": 9}):
            report, records, log = replay.evaluate(self.case, {123001: self.tape, 123002: second}, self.actual)
        self.assertEqual(report["standalone_complete_arms"], ["F"])
        self.assertEqual(report["pair_worlds"]["B_minus_K"], 1)
        self.assertEqual(report["dated_errors"]["F"]["Y"]["rmse"], 0.)
        self.assertIsNone(report["B_minus_K"])
        self.assertEqual(records["F"][123001]["world_probe"], 9)
        self.assertFalse(any(key.startswith("imputed_") for key in records["F"][123001]))
        failure = next(row for row in log if "failures" in row)
        self.assertEqual(failure["partial_paths"]["B"]["completed_quarters"], 2)
        self.assertEqual(failure["partial_paths"]["K"]["failed_quarter"], 3)
        self.assertEqual(replay.contrast(records, records, 2)["F"]["world_probe"]["mean"], 0)
        self.assertIsNone(replay.contrast(records, records, 2)["K"])
        with patch.object(replay.Case, "run", return_value=dict(self.runs, B=partial)):
            with self.assertRaisesRegex(ArithmeticError, "fixed-base label changed outcomes"):
                replay.evaluate(self.case, {123001: self.tape}, self.actual)

    def test_zero_base_remains_visible_in_complete_formation_arm(self):
        fiat = self.runs["F"]
        rows = tuple(replace(row, investment=0) if 68 <= t < 72 else row
                     for t, row in enumerate(fiat.rows))
        states = tuple(replace(state, investment=(0,) * len(state.investment)) if 68 <= t < 72 else state
                       for t, state in enumerate(fiat.states))
        group = dict(self.runs, F=replace(fiat, rows=rows, states=states))
        with patch.object(replay.Case, "run", return_value=group), \
                patch.object(replay.diagnostics, "extra", return_value={}):
            report, records, _ = replay.evaluate(self.case, {123001: self.tape}, self.actual)
        self.assertEqual(report["complete_arms"], ["F", "B", "K"])
        self.assertIsNone(records["F"][123001]["I_2014_16"])
        self.assertEqual(report["F"]["I_2014_16"]["n"], 0)
        self.assertEqual(report["base_effects"]["F"]["groups"]["zero"]["n"], 1)
        self.assertIsNone(report["base_effects"]["F"]["ratio_of_means_2014_16"])
        self.assertEqual(report["dated_errors"]["F"]["Y"]["rmse"], 0.)

    def test_private_exclusive_archive_at_normal_entrypoint(self):
        names = ("labour", "external", "network", "wds", "cpi", "adaptive", "shares",
                 "renewal", "continuity", "formation")

        def emit(archive, **kwargs):
            self.assertEqual({k: kwargs[k] for k in names}, {k: Path(k) for k in names})
            self.assertEqual(kwargs["jobs"], 6)
            archive.write('{"world": 123001}\n')
            return {"worlds": 1}

        args = ["formation", *names, "--jobs", "6"]
        with TemporaryDirectory() as temp:
            archive = Path(temp) / "archive.jsonl"
            output = StringIO()
            with patch("sys.argv", [*args, str(archive)]), patch.object(__main__, "run", emit):
                with redirect_stdout(output):
                    __main__.main()
                    with self.assertRaises(FileExistsError):
                        __main__.main()
            self.assertEqual(stat.S_IMODE(archive.stat().st_mode), 0o600)
            self.assertEqual(archive.read_text(), '{"world": 123001}\n')
            self.assertIn('"worlds": 1', output.getvalue())
        with patch("sys.argv", [*args, "archive.jsonl"]), patch.object(__main__, "run") as run:
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                __main__.main()
        run.assert_not_called()
