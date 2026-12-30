"""Check the shared operating history, opening ledger and new project controls."""
from dataclasses import fields, replace
from unittest import TestCase

from studies.fit.continuity import model as legacy
from studies.fit.continuity.test_model import setup as old_setup
from studies.fit.growing.model import FundingError, innovations
from studies.fit.labour.supply import quarter
from . import assets, model, prehistory, survey


def design(previous):
    values = {f.name: 0. for f in fields(prehistory.Quarter)}
    values.update(cash_to_revenue=.25, cash_to_payroll=.6, payroll_millions=100., hours_growth=.002,
                  payroll_growth=.005, consumption_growth=.003, investment_growth=.006)
    activity = tuple(prehistory.Quarter(**(values | dict(period=quarter(t)))) for t in range(-8, 0))
    fits = tuple(survey.Fit(.1, w, .51, 1-w, 2., .3, 1., 50) for w in (.43, .8, 0., .3))
    response = assets.fit_response((-.01, 0., .01), (-.02, 0., .02))
    demand = assets.AssetDemand(tuple(previous.asset_weights), (response,)*5)
    return model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                        activity=activity, estimates=fits, demand_model=demand,
                        renewal_rule=legacy.savings.SavingsRule(.56, .62))


def setup(n=67):
    p, labour, previous, signals = old_setup(n)
    return p, labour, design(previous), signals


class OpeningTests(TestCase):
    def test_split_retires_debt_carries_accounts_and_resets_only_beliefs(self):
        p, labour, plan, oil = setup(16)
        runs = model.compare(innovations(8, 16), p, labour, plan, oil)
        self.assertEqual(runs["B"], runs["K"])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            self.assertEqual(run.prefix, runs["F"].prefix)
            self.assertEqual([r.period for r in run.rows], list(range(8, 25)))
            old = run.prefix.rows[-1].book
            self.assertGreater(old.advance, 0)
            self.assertEqual(run.rows[0].book,
                             replace(old, reserves=old.reserves-old.advance, advance=0))
            self.assertEqual(run.rows[1].inflation_signal,
                             run.rows[0].price / run.prefix.rows[-5].price - 1)
            state = run.states[0]
            self.assertEqual(state.belief.anchor, .02 if arm == "F" else -.02)
            self.assertEqual(state.belief.experience, 0)
            self.assertEqual(state, replace(run.prefix.states[-1], belief=state.belief,
                                            expected=state.belief.anchor))
            self.assertGreater(sum(map(sum, state.claims)), 0)
            self.assertGreater(state.low_savings.locked, 0)
            for t, current in enumerate(run.states[1:], 1):
                previous = run.states[t-1]
                self.assertEqual(sum(map(sum, previous.claims)), sum(map(sum, current.trade_paid))
                                 + sum(map(sum, current.trade_losses)))
                self.assertEqual(sum(run.allocations[t]), run.rows[t].investment)
                self.assertEqual(current.belief.experience, t)
                self.assertEqual(current.belief.credibility, plan.estimates[0].credibility)
        with self.assertRaisesRegex(FundingError, "unencumbered"):
            model.settle_advance(replace(old, advance=old.reserves))

    def test_final_hours_and_payroll_are_unavailable_earlier(self):
        p, _, plan, _ = setup()
        before = model.history(p, plan)
        end = replace(plan.activity[-1], hours_growth=.05, payroll_growth=.01)
        after = model.history(p, replace(plan, activity=plan.activity[:-1]+(end,)))
        self.assertEqual(before.rows[:-1], after.rows[:-1])
        self.assertEqual(before.states[:-1], after.states[:-1])
        self.assertNotEqual(before.rows[-1].wage, after.rows[-1].wage)
        with self.assertRaisesRegex(ValueError, "1995"):
            model.history(p, replace(plan, activity=plan.activity[1:]))

    def test_prehistory_excludes_new_shocks_and_project_controls(self):
        p, _, plan, _ = setup()
        early = model.history(p, plan)
        alternate = replace(plan, defer_replacement=False, exposed_expansion=False,
                            asset_demand=False, omit_crisis=True, pressure="off")
        self.assertEqual(model.history(replace(p, technology_sd=.01, cost_sd=.003,
                                                expectation_anchor=-.02), alternate), early)
        with self.assertRaisesRegex(ValueError, "cash basis"):
            model.history(p, replace(plan, cash_basis="unobserved"))
        self.assertEqual(model.history(p, replace(plan, cash_basis="inherited")).rows[0].book,
                         legacy.opening(p, plan)[0].book)
        payroll = model.history(p, replace(plan, cash_basis="payroll")).rows[0]
        self.assertAlmostEqual(payroll.book.firm / (payroll.wage * payroll.produced),
                               plan.activity[0].cash_to_payroll, places=9)

    def test_inactive_estates_and_pending_projects_are_inherited(self):
        p, labour, plan, oil = setup(20)
        def cash(ratio):
            return replace(plan, activity=(replace(plan.activity[0], cash_to_revenue=ratio),)
                           + plan.activity[1:])
        r = model.simulate("F", innovations(9, 20), p, labour, cash(.025), oil)
        self.assertIsNone(r.failure)
        self.assertGreater(sum(d.backlog for d in r.states[0].decisions), 0)
        self.assertFalse(all(r.states[0].active))
        for i, active in enumerate(r.states[0].active):
            if not active:
                self.assertFalse(any(s.active[i] for s in r.states))
                self.assertEqual(r.states[0].capital[i] - r.states[-1].capital[i],
                                 sum(s.wear[i] for s in r.states[1:]))
        from . import replay
        case = replay.Case(p, labour, cash(.02), oil)
        report, _, entries = replay.evaluate(case, {1: innovations(1, 20)}, {}, training=True)
        self.assertEqual(report["complete_arms"], [])
        for detail in entries[0]["partial_paths"].values():
            self.assertEqual(detail["stage"], "prehistory")
            self.assertEqual(detail["completed_pre_quarters"], 1)
            self.assertIsNone(detail["failed_quarter"])
            self.assertGreater(detail["pre_defaults"], 0)

    def test_controls_change_forecasts_and_keep_the_prior_opening(self):
        p, labour, policy, oil = setup(8)
        for i in range(4):
            plan = replace(policy, extra_lag=bool(i % 2), omit_crisis=bool(i // 2))
            runs = model.compare(innovations(3, 8), p, labour, plan, oil, common=True)
            self.assertEqual(runs["B"].states[0].belief.anchor, .02)
            self.assertEqual(runs["F"].prefix, model.history(p, policy))
            self.assertEqual(runs["F"].states[-1].belief.credibility, plan.estimates[i].credibility)
        for arm, bad_labour, signals in (("F", labour, oil[1:]), ("G", labour, oil),
                                         ("B", (replace(labour[0], investment_factor=1.1),)
                                          + labour[1:], oil)):
            with self.assertRaises(ValueError):
                model.simulate(arm, innovations(3, 8), p, bad_labour, policy, signals)
