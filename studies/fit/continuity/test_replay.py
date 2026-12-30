"""Synthetic continuity replay contracts and private archive checks."""
from contextlib import redirect_stdout
from dataclasses import fields, replace
from io import StringIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.adaptive.test_model import fixture
from studies.fit.firms.bank import Book
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.model import Shock
from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from studies.fit.labour.test_supply import fixture as supply_data
from studies.fit.network.allocation import KEYS as INDUSTRIES
from studies.fit.network.model import Policy
from studies.fit.renewal import fit as renewal_fit
from studies.fit.renewal import model as renewal_model
from studies.fit.renewal import replay as renewal_replay
from . import __main__, finance, fit, model
from .replay import (
    ARMS, Case, DEVELOPMENT_WORLDS, TRAINING_CASES, TRAINING_WORLDS, cases, contrast, evaluate,
    installments, replay,
)


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        p, labour, policy, signals = fixture(90)
        design = {f.name: getattr(policy, f.name) for f in fields(policy)}
        cls.case = Case(p, labour, model.Design(**design, liquidity=.8), signals)
        cls.tape = (Shock(),) * 90
        cls.runs = cls.case.run(cls.tape)
        cls.actual = metrics.trajectory(cls.runs["F"].rows)

    def test_replay_keeps_dated_and_operating_diagnostics(self):
        seeds = {113001: self.tape}
        with patch("studies.fit.continuity.replay.diagnostics.extra", return_value={"world_probe": 90.}):
            result, records, archive = evaluate(self.case, seeds, self.actual)
        fiat = records["F"][113001]
        self.assertTrue(result["fixed_twins_equal"])
        self.assertEqual(result["standalone_complete_arms"], [])
        self.assertEqual(result["dated_errors"]["F"]["Y"]["rmse"], 0.)
        self.assertEqual(archive[0]["trajectory"], self.actual)
        self.assertEqual(result["pair_worlds"]["B_minus_K"], 1)
        self.assertAlmostEqual(fiat["forecast_blend_log"] + fiat["forecast_pressure_log"],
                               fiat["CPI_log_expected"])
        self.assertAlmostEqual(fiat["forecast_reserve_log"] + fiat["forecast_clipping_log"],
                               fiat["forecast_pressure_log"])
        self.assertEqual(fiat["line_draws"],
                         sum(sum(s.bridge) for s in self.runs["F"].states[metrics.DATES.start:]))
        self.assertEqual(fiat["world_probe"], 90.)
        dates = range(metrics.DATES.start, metrics.DATES.stop - 1)
        self.assertEqual(fiat["realized_next_service"],
                         sum(sum(q.funding.paid) for q in self.runs["F"].rows[73:91])
                         + sum(-(-d // 100) if not default else d - loss
                               for t in dates for d, default, loss in zip(
                                   self.runs["F"].rows[t].book.debt,
                                   self.runs["F"].rows[t+1].funding.defaults,
                                   self.runs["F"].rows[t+1].funding.losses, strict=True)))

    def test_debt_service_uses_post_collection_bank_results(self):
        empty = (0,) * 5
        book = Book((6, 6, 20, 0, 0), 0, 0, (1000, 1000, 0, 0, 0), 1000)
        claims = (empty, empty, (8, 1, 0, 0, 0), empty, empty)
        opening_rate = .016
        collection = finance.collect(book, claims, opening_rate, 0.)
        funding = collection.book.fund("F", empty, empty, opening_rate, 0.)
        before = SimpleNamespace(book=book)
        after = SimpleNamespace(funding=funding)
        # The first borrower pays all 14 ticks with its receivable. The second
        # pays its four-tick coupon and three ticks of principal.
        expected = dict(scheduled_next_service=28, realized_next_service=21,
                        next_service_shortfall=7, positive_bills=2, missed_bills=1)
        self.assertEqual(installments((before, after), range(1)), expected)
        old = renewal_replay.installments((before, after), range(1))
        self.assertEqual(old["missed_bills"], 2)
        self.assertNotEqual(old["realized_next_service"], expected["realized_next_service"])

    def test_training_diagnostics_are_descriptive(self):
        tape = self.tape[:fit.END]
        targets = dict(measures(self.case.run(tape)["F"].rows, detail=False), world_probe=0.)
        with patch("studies.fit.continuity.replay.diagnostics.extra", return_value={"world_probe": 67.}):
            result, records, archive = evaluate(self.case, {112001: tape}, targets, training=True)
        self.assertEqual(set(result["residuals"]["F"]), set(KEYS))
        self.assertTrue(all(v == 0 for v in result["residuals"]["F"].values()))
        self.assertEqual(records["F"][112001]["world_probe"], 67.)
        self.assertNotIn("trajectory", archive[0])
        self.assertEqual(result["F"]["world_probe"]["mean"], 67.)

    def test_renewal_keeps_prior_metrics_and_adds_opening_diagnostics(self):
        p, labour, policy, signals = fixture(90)
        design = {f.name: getattr(policy, f.name) for f in fields(policy)}
        old = Case(p, labour, renewal_model.Design(**design, liquidity=.8), signals, engine="renewal")
        original = renewal_replay.Case(p, labour, old.policy, signals)
        controls = {113001: self.tape}
        with patch("studies.fit.continuity.replay.diagnostics.extra", return_value={}):
            replayed = evaluate(old, controls, self.actual)
        self.assertEqual(replayed, renewal_replay.evaluate(original, controls, self.actual))
        result, records, _ = evaluate(old, controls, self.actual)
        first, second = old.run(self.tape)["F"].rows[:2]
        self.assertAlmostEqual(result["F"]["opening_growth"]["mean"],
                               100 * (second.output / first.output - 1))
        self.assertFalse(any(k.startswith("imputed_") for k in records["F"][113001]))

    def test_failed_twins_preserve_full_fiat_denominator_and_partial_paths(self):
        runs = self.runs
        failed = replace(runs["B"], rows=runs["B"].rows[:12], states=runs["B"].states[:12],
                         failure="quarter 12: synthetic funding failure")
        second = tuple(list(self.tape))

        def with_failure(_, tape):
            return runs if tape is self.tape else dict(runs, B=failed, K=failed)

        tapes = {113001: self.tape, 113002: second}
        with patch.object(Case, "run", with_failure):
            cell, records, archive = evaluate(self.case, tapes, self.actual)
        self.assertFalse(cell["inference_available"])
        self.assertEqual(cell["standalone_complete_arms"], ["F"])
        self.assertEqual(cell["F"]["Y_mean"]["n"], 2)
        self.assertNotIn("B", cell)
        self.assertIsNone(cell["B_minus_F"])
        self.assertEqual(cell["dated_errors"]["F"]["Y"]["rmse"], 0.)
        failure = next(row for row in archive if "failures" in row)
        self.assertEqual(failure["partial_paths"]["B"]["completed_quarters"], 11)
        self.assertEqual(failure["partial_paths"]["K"]["failed_quarter"], 12)
        paired = contrast(records, records, len(tapes))
        self.assertIsNone(paired["B"])
        self.assertEqual(paired["F"]["Y_mean"]["mean"], 0.)
        with patch.object(Case, "run", return_value=dict(runs, B=failed)):
            with self.assertRaisesRegex(ArithmeticError, "fixed-base label changed outcomes"):
                evaluate(self.case, tapes, self.actual)

    def test_paired_diagnostics_require_keys_on_both_full_arm_histories(self):
        world = 113001
        with patch("studies.fit.continuity.replay.diagnostics.extra", return_value={}):
            _, control, _ = evaluate(self.case, {world: self.tape}, self.actual)
        scenario = {arm: {world: dict(rows[world], opening_growth=2., trade_writeoffs=8)}
                    for arm, rows in control.items()}
        control["F"][world]["opening_growth"] = 1.
        paired = contrast(scenario, control, 1)
        self.assertEqual(paired["F"]["opening_growth"]["mean"], 1.)
        self.assertNotIn("trade_writeoffs", paired["F"])
        self.assertNotIn("opening_growth", paired["B"])
        self.assertEqual(paired["K"]["Y_mean"]["mean"], 0.)

    def test_draw_ranges_are_distinct_from_both_calibrations(self):
        self.assertEqual(tuple(TRAINING_WORLDS), tuple(range(112001, 112129)))
        self.assertEqual(tuple(DEVELOPMENT_WORLDS), tuple(range(113001, 113129)))
        self.assertEqual(TRAINING_CASES, ("continuity", "renewal", "renewal_same_parameters"))
        self.assertEqual(ARMS, ("F", "B", "K"))
        all_replay = set(TRAINING_WORLDS) | set(DEVELOPMENT_WORLDS)
        for search in (fit.DRAWS, renewal_fit.DRAWS):
            self.assertFalse(all_replay & (set(search.search) | set(search.replay)))

    def test_scenario_controls_change_only_the_registered_switches(self):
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
                                     weights=[.35, .25, .10, .28, .02]))
        selected = dict(drift=.002, technology_sd=.006, demand_sd=.003, cost_sd=.006)
        frozen = dict(selected, drift=.003, technology_sd=.007)
        configs = cases(data, prices, policy, basis, panel, foreign, selected, frozen)
        full = configs["continuity"]
        reverted = dict(prior_trade_credit=("trade_credit",), prior_facilities=("facilities",),
                        prior_finance=("trade_credit", "facilities"), prior_sales=("smooth_sales",),
                        prior_inventory=("phase_inventory",),
                        prior_production=("smooth_sales", "phase_inventory"),
                        prior_finance_production=("trade_credit", "facilities", "smooth_sales", "phase_inventory"),
                        prior_beliefs=("surveyed",), prior_liquidity=("restricted",))
        self.assertEqual(len(configs), 15)
        for name, keys in reverted.items():
            with self.subTest(name=name):
                self.assertTrue(all(getattr(full.policy, key) for key in keys))
                self.assertEqual(configs[name], replace(full, policy=replace(full.policy, **dict.fromkeys(keys, False))))
        for name, mode in (("pressure_level", "level"), ("no_pressure", "off")):
            self.assertEqual(configs[name], replace(full, policy=replace(full.policy, pressure=mode)))
        self.assertEqual(configs["common_prior"], replace(full, common=True))
        old = configs["renewal"]
        self.assertNotEqual(old.p, full.p)
        self.assertNotEqual(old.labour, full.labour)
        self.assertEqual(configs["renewal_same_parameters"], replace(full, policy=old.policy, engine="renewal"))
        for case in configs.values():
            self.assertEqual((len(case.labour), len(case.oil)), (91, 90))
            self.assertEqual(case.oil, full.oil)
        normal = full.run(self.tape[:4])
        common = configs["common_prior"].run(self.tape[:4])
        self.assertEqual(normal["F"], common["F"])
        self.assertNotEqual(normal["B"], common["B"])

    def test_replay_labels_study_windows_and_common_worlds(self):
        training = (112001,)
        development = (113001,)
        target = measures(self.case.run(self.tape[:fit.END])["F"].rows, detail=False)
        with patch("studies.fit.continuity.replay.TRAINING_WORLDS", training), \
                patch("studies.fit.continuity.replay.DEVELOPMENT_WORLDS", development), \
                patch("studies.fit.continuity.replay.innovations",
                      side_effect=lambda _world, length, **kwargs: self.tape[:length]) as draws, \
                patch("studies.fit.continuity.replay.diagnostics.extra", return_value={}):
            windows, _, archive = replay(("uniform", "continuity", self.case, target, self.actual))
        self.assertEqual([call.args for call in draws.call_args_list], [(112001, fit.END), (113001, 90)])
        self.assertEqual([call.kwargs for call in draws.call_args_list],
                         [{"study": 1, "law": "uniform"}, {"study": 2, "law": "uniform"}])
        self.assertEqual(set(windows), {"training", "development"})
        self.assertEqual({(r["window"], r["world"]) for r in archive},
                         {("training", 112001), ("development", 113001)})
        self.assertTrue(all(row["law"] == "uniform" and row["scenario"] == "continuity" for row in archive))

    def test_private_exclusive_archive_at_normal_entrypoint(self):
        input_names = ("labour", "external", "network", "wds", "cpi", "adaptive", "shares",
                       "renewal", "continuity")

        def emit(archive, **kwargs):
            self.assertEqual({k: kwargs[k] for k in input_names}, {k: Path(k) for k in input_names})
            self.assertEqual(kwargs["jobs"], 6)
            archive.write('{"world": 113001}\n')
            return {"worlds": 1}

        args = ["continuity", *input_names, "--jobs", "6"]
        with TemporaryDirectory() as temp:
            archive = Path(temp) / "archive.jsonl"
            output = StringIO()
            with patch("sys.argv", [*args, str(archive)]), patch.object(__main__, "run", emit):
                with redirect_stdout(output):
                    __main__.main()
                    with self.assertRaises(FileExistsError):
                        __main__.main()
            self.assertEqual(stat.S_IMODE(archive.stat().st_mode), 0o600)
            self.assertEqual(archive.read_text(), '{"world": 113001}\n')
            self.assertIn('"worlds": 1', output.getvalue())
        with patch("sys.argv", [*args, "archive.jsonl"]), patch.object(__main__, "run") as run:
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                __main__.main()
        run.assert_not_called()
