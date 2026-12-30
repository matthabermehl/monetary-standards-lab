"""Synthetic renewal and matched-archive regression checks."""
from dataclasses import fields, replace
from types import SimpleNamespace
from math import log
from unittest import TestCase

from studies.fit.adaptive.beliefs import initial
from studies.fit.adaptive.test_model import fixture
from studies.fit.growing.model import Shock
from studies.fit.labour.metrics import trajectory
from studies.fit.labour.supply import quarter
from studies.fit.labour.test_supply import fixture as supply_data
from studies.fit.network.allocation import KEYS
from studies.fit.network.model import Policy
from . import fit, model
from .replay import (
    ARMS, Case, DEVELOPMENT_WORLDS, TRAINING_WORLDS, base_effects, contrast, evaluate,
    cases, forecast_parts, installments, shutdown_stages,
)


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        p, labour, policy, signals = fixture(90)
        design = {f.name: getattr(policy, f.name) for f in fields(policy)}
        cls.case = Case(p, labour, model.Design(**design, liquidity=.8), signals)
        cls.tape = (Shock(),) * 90
        cls.runs = cls.case.run(cls.tape)
        cls.actual = trajectory(cls.runs["F"].rows)

    def test_renewal_engine_and_accounting(self):
        cell, records, archive = evaluate(self.case, {103001: self.tape}, self.actual)
        run = self.runs["F"]
        got = records["F"][103001]
        states = run.states[72:91]
        self.assertTrue(cell["fixed_twins_equal"])
        self.assertEqual(cell["dated_errors"]["F"]["Y"]["rmse"], 0.)
        first, last = run.rows[70].book, run.rows[89].book
        self.assertAlmostEqual(got["pressure_from_loans"] + got["pressure_from_reserves"],
                               (last.loan/last.reserves-first.loan/first.reserves)/(4*19))
        self.assertEqual(got["waiting_project_lots"], sum(
            sum(c.lots for queue in d.pending for c in queue)
            for state in states for d in state.decisions) / 19)
        self.assertEqual(got["cash_denied_lots"], sum(sum(s.denied) for s in states))
        self.assertTrue(0 <= got["idle_estate_share"] <= 1)
        self.assertEqual(got["line_draws"], sum(sum(s.bridge) for s in states))
        self.assertEqual(got["current_invoices"], sum(sum(s.credit.invoices) for s in states))
        self.assertEqual(got["next_service"], sum(sum(s.credit.next_service) for s in states))
        self.assertEqual(got["matched_next_service"], sum(sum(s.credit.next_service) for s in states[:-1]))
        paid = 0
        for before, after in zip(run.rows[72:90], run.rows[73:91], strict=True):
            paid += sum(after.funding.paid)
            for debt, loss, default in zip(before.book.debt, after.funding.losses,
                                           after.funding.defaults, strict=True):
                paid += debt - loss if default else -(-debt // 100)
        self.assertEqual(got["realized_next_service"], paid)
        self.assertEqual(got["maintenance_backlog_end"], sum(states[-1].maintenance_gap))
        self.assertEqual(got["investment_approved"],
                         sum(sum(s.investment)+sum(s.denied)+sum(s.unfilled) for s in states))
        self.assertAlmostEqual(got["forecast_blend_log"] + got["forecast_pressure_log"],
                               got["CPI_log_expected"])
        self.assertAlmostEqual(got["forecast_reserve_log"] + got["forecast_clipping_log"],
                               got["forecast_pressure_log"])
        self.assertEqual(archive[0]["trajectory"], self.actual)

    def test_stressed_forecast_is_not_a_scheduled_bill(self):
        old = SimpleNamespace(book=SimpleNamespace(debt=(105, 0, 1900), cash=(5, 0, 6)))
        new = SimpleNamespace(funding=SimpleNamespace(
            defaults=(False, False, True), due=(3, 0, 4), paid=(3, 0, 4)))
        amounts = installments((old, new), range(1))
        self.assertEqual(amounts, dict(scheduled_next_service=28, realized_next_service=11,
                                       next_service_shortfall=17, positive_bills=2, missed_bills=1))
        run = self.runs["F"]
        result = installments(run.rows, range(72, 90))
        self.assertEqual(result["missed_bills"], sum(sum(s.defaults) for s in run.states[73:91]))
        self.assertEqual(result["next_service_shortfall"], sum(
            max(0, due + (debt + 99)//100 - cash)
            for before, after in zip(run.rows[72:90], run.rows[73:91], strict=True)
            for due, debt, cash in zip(after.funding.due, before.book.debt, before.book.cash, strict=True)))

    def test_incomplete_fixed_arms_preserve_complete_fiat(self):
        runs = self.runs
        failed = replace(runs["B"], rows=runs["B"].rows[:12], states=runs["B"].states[:12],
                         failure="quarter 12: synthetic funding failure")

        class Mixed:
            p, labour, policy, engine = self.case.p, self.case.labour, self.case.policy, self.case.engine

            def run(self, shocks):
                return runs if shocks is ReplayTests.tape else dict(runs, B=failed, K=failed)

        tapes = {103001: self.tape, 103002: tuple(list(self.tape))}
        cell, records, archive = evaluate(Mixed(), tapes, self.actual)
        self.assertFalse(cell["inference_available"])
        self.assertEqual(cell["standalone_complete_arms"], ["F"])
        self.assertEqual(cell["arm_worlds"]["F"], 2)
        self.assertLess(cell["arm_worlds"]["B"], 2)
        self.assertEqual(cell["F"]["Y_mean"]["n"], 2)
        self.assertNotIn("B", cell)
        self.assertIsNone(cell["B_minus_F"])
        self.assertEqual(cell["dated_errors"]["F"]["Y"]["rmse"], 0.)
        failure = next(row for row in archive if "failures" in row and row["world"] == 103002)
        self.assertEqual(failure["partial_paths"]["B"]["completed_quarters"], 11)
        self.assertEqual(failure["partial_paths"]["K"]["failed_quarter"], 12)
        self.assertIsNone(contrast(records, records, len(tapes))["B"])
        self.assertEqual(contrast(records, records, len(tapes))["F"]["Y_mean"]["mean"], 0.)

    def test_twin_mismatch_is_rejected_even_if_both_fail(self):
        runs = {**self.runs, "B": replace(self.runs["B"], failure="synthetic")}

        class Mismatch:
            def run(self, shocks):
                return runs

        with self.assertRaisesRegex(ArithmeticError, "fixed-base label changed outcomes"):
            evaluate(Mismatch(), {103001: self.tape}, self.actual)

    def test_zero_base_world_is_kept_in_all_world_ratio(self):
        full = dict(Y_mean=1., inflation_4q_mean=2., large_construction_exit_2014=0,
                    investment_2014=10, lots_per_worker_2014=10., lots_per_worker_2016=8.,
                    denied_pre2014=4, denied_prior_bill_pre2014=2,
                    shutdown_quarters=0, zero_investment_quarters_pre2014=0)
        zero = dict(full, investment_2014=0, lots_per_worker_2014=0., lots_per_worker_2016=6.,
                    shutdown_quarters=2, zero_investment_quarters_pre2014=3)
        result = base_effects({103001: full, 103002: zero})
        self.assertAlmostEqual(result["ratio_of_means_2014_16"], 40.)
        self.assertEqual(result["groups"]["zero"]["n"], 1)
        self.assertEqual(result["shutdown_worlds"], 1)
        self.assertEqual(result["worlds"], 2)
        self.assertIsNone(base_effects({103002: zero})["ratio_of_means_2014_16"])

    def test_clipping_is_distinct_and_undefined_logs_are_visible(self):
        blend, reserve, clip, combined = forecast_parts(initial(.02), -10, .25, 1.)
        self.assertAlmostEqual(blend, 25*log(1.02))
        self.assertAlmostEqual(reserve, 25*log(3.02/1.02))
        self.assertAlmostEqual(clip, 25*log(2/3.02))
        self.assertAlmostEqual(reserve + clip, combined)
        _, reserve, clip, combined = forecast_parts(initial(.02), 10, .25, -.95)
        self.assertIsNone(reserve)
        self.assertIsNone(clip)
        self.assertAlmostEqual(combined, 25*log(.05/1.02))

    def test_shutdown_stage_counts_are_mutually_exclusive(self):
        combinations = [(0, 0, 0, 0), (0, 4, 4, 0), (0, 4, 0, 4), (0, 4, 0, 3), (1, 4, 0, 0)]
        run = SimpleNamespace(
            rows=[SimpleNamespace(investment=delivered) for delivered, _, _, _ in combinations],
            states=[SimpleNamespace(decisions=(SimpleNamespace(requested=requests),),
                                    limited=(limited,), denied=(denied,))
                    for _, requests, limited, denied in combinations])
        self.assertEqual(shutdown_stages(run, range(5)), dict(
            shutdown_no_requests=1, shutdown_no_approvals=1,
            shutdown_no_funded_orders=1, shutdown_no_supplier_fills=1))

    def test_switches_keep_calendar_and_match_fiat(self):
        data = supply_data()
        data["mfp"]["2013"] = 101
        policy = Policy((2, 1, 1, 1, 5), (1.,)*5, ((0, 8, 1, 0, 1),)*5, .55)
        prices = dict.fromkeys((quarter(i) for i in range(-12, 91)), 50.)
        foreign = {name: dict.fromkeys(prices, 1.) for name in
                   ("cad_per_usd", "exports_real", "equipment_relative_price")}
        profile = dict(cash=.3, debt=1.1, margin=.08, coverage=4.)
        median = dict(cash_to_revenue=.075, borrowings_to_revenue=.275,
                      operating_margin=.08, interest_coverage=4.)
        panel = {"training_summary": dict.fromkeys((*KEYS, "nonfinancial"),
                 dict(first="1999", last="2013", years=15, median=median))}
        basis = dict(adaptive=dict(external=dict(export_share=.2, export_growth=0.),
                                   profiles=[profile]*5),
                     renewal=dict(measurement=dict(conversion_growth=.004),
                                  household=dict(chequable_deposits_to_quarterly_expenditure=dict(median=.8))))
        values = dict(drift=.002, technology_sd=.006, demand_sd=.003, cost_sd=.006)
        configs = cases(data, prices, policy, basis, panel, foreign, values, values)
        full = configs["renewal"]
        self.assertEqual(len(configs), 12)
        self.assertEqual(full.p.conversion_growth, .004)
        self.assertEqual(configs["prior_conversion"].p.conversion_growth, .00305)
        self.assertEqual(configs["adaptive"].p.conversion_growth, .00305)
        self.assertEqual(configs["adaptive_same_parameters"].p, full.p)
        self.assertEqual(configs["adaptive_same_parameters"].labour, full.labour)
        self.assertNotEqual(configs["later_productivity"].labour, full.labour)
        self.assertEqual(configs["legacy_projects"].policy, replace(full.policy, projects=False))
        self.assertEqual(configs["legacy_credit"].policy, replace(full.policy, invoices=False))
        self.assertEqual(configs["legacy_both"].policy, replace(full.policy, projects=False, invoices=False))
        self.assertEqual(configs["prior_liquidity"].policy, replace(full.policy, liquidity=None))
        self.assertEqual(configs["pressure_level"].policy, replace(full.policy, pressure="level"))
        self.assertEqual(configs["no_pressure"].policy, replace(full.policy, pressure="off"))
        for case in configs.values():
            self.assertEqual((len(case.labour), len(case.oil)), (91, 90))
            self.assertEqual(case.oil, full.oil)
        full_runs, common_runs = full.run(self.tape[:4]), configs["common_prior"].run(self.tape[:4])
        self.assertEqual(full_runs["F"], common_runs["F"])
        self.assertEqual(full_runs["B"], full_runs["K"])
        self.assertEqual(common_runs["B"], common_runs["K"])
        self.assertNotEqual(full_runs["B"], common_runs["B"])

    def test_replay_worlds_are_fresh_and_disjoint(self):
        search = set(fit.DRAWS.search + fit.DRAWS.replay)
        self.assertEqual((len(TRAINING_WORLDS), len(DEVELOPMENT_WORLDS)), (128, 128))
        self.assertFalse(set(TRAINING_WORLDS) & set(DEVELOPMENT_WORLDS))
        self.assertFalse(search & (set(TRAINING_WORLDS) | set(DEVELOPMENT_WORLDS)))
        self.assertEqual(ARMS, ("F", "B", "K"))
