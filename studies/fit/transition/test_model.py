"""Integrated synthetic operating histories and conservation checks."""
from dataclasses import fields, replace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.continuity import model as base

from studies.fit.formation.test_model import setup as previous_setup
from studies.fit.growing.model import Shock, innovations
from . import capital, household, model, opening, test_finance


def design(previous):
    return model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                        wear_rates=(10000, 28000, 52000, 22000, 15000),
                        cash_data=test_finance.fixture(),
                        account_rule=household.HouseholdRule(10., 3., .013, .005, 2.5))


def setup(n=67):
    p, labour, plan, oil = previous_setup(n)
    return p, labour, design(plan), oil


class Transition(TestCase):
    def test_institutions_share_prehistory_capital_and_loan_ledger(self):
        p, labour, policy, signals = setup(16)
        runs = model.compare(innovations(13000, 16), p, labour, policy, signals)
        self.assertEqual(runs["B"], runs["K"])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            self.assertEqual(run.prefix, runs["F"].prefix)
            self.assertEqual(run.details[0], run.prefix.details[-1])
            self.assertEqual(run.states[0].belief.anchor, .02 if arm == "F" else -.02)
            for t, d in enumerate(run.details[1:], 1):
                old, q, state = run.details[t-1], run.rows[t], run.states[t]
                self.assertEqual(d.balance.fund_asset, d.balance.creditor_asset)
                self.assertEqual(d.balance.liability, old.balance.liability
                                 + d.service.interest_accrued - d.service.paid)
                self.assertEqual(q.book.low, q.funding.book.low + q.payroll_low - q.tax_low
                                 - q.low*q.quote - d.service.paid)
                self.assertEqual(capital.asset_totals(d.installed), run.allocations[t])
                for i in range(10):
                    self.assertEqual(sum(d.wear[i]), state.wear[i])
                    self.assertEqual(sum(d.stocks[i]), state.capital[i])
                    self.assertEqual(sum(d.installed[i]), state.investment[i])
                    self.assertEqual(state.inventory[i] + state.sales[i] + d.route.resource_cost[i],
                                     run.states[t-1].inventory[i] + state.produced[i])

    def test_opening_experiment_changes_only_the_designated_totals(self):
        p, _, policy, _ = setup()
        cases = opening.compare(p, policy)
        self.assertEqual(len(cases), 7)
        for fixed, other in (("old", "new"), ("new", "old")):
            expected = cases[fixed]
            scale = cases[f"{fixed}_total_{other}_weights"]
            pairs = cases[f"{fixed}_sectors_{other}_split"]
            self.assertEqual(scale["corporate"], expected["corporate"])
            self.assertEqual(pairs["corporate"], expected["corporate"])
            self.assertNotEqual(scale["cash"], expected["cash"])
            for i in range(0, 10, 2):
                self.assertEqual(sum(pairs["cash"][i:i+2]), sum(expected["cash"][i:i+2]))

    def test_cash_redistribution_preserves_deposits_and_debt(self):
        p, _, policy, _ = setup()
        matched, firms = model._opening(p, replace(policy, trade_credit=False))
        old, _ = model._opening(p, replace(policy, cash_method="inherited", trade_credit=False))
        self.assertEqual(matched.book.deposits, old.book.deposits)
        self.assertEqual(matched.book.debt, old.book.debt)
        self.assertEqual(matched.book.reserves, old.book.reserves)
        self.assertEqual(matched.book.firm, matched.wage * sum(firms.sales) // 2)
        with self.assertRaisesRegex(ValueError, "cash basis"):
            model.history(p, replace(policy, cash_method="unknown"))

    def test_closed_site_redirects_before_entry_and_conserves_final_volume(self):
        p, _, policy, _ = setup()
        policy = replace(policy, cash_method="revenue", activity=tuple(
            replace(a, cash_to_revenue=.10) for a in policy.activity))
        history = model.history(p, policy)
        self.assertIsNone(history.failure)
        self.assertEqual([sum(d.sale.entered) for d in history.details[1:]], [0]*5 + [1, 0, 0])
        self.assertEqual([d.setup > 0 for d in history.details[1:]], [False]*3 + [True]*2 + [False]*3)
        entrant = history.details[6].sale.entered.index(True)
        self.assertEqual(history.details[5].age[entrant], 4)
        self.assertEqual(history.states[6].confidence[entrant], 0.)
        self.assertEqual(history.details[6].losses[entrant], 0)
        self.assertGreater(history.details[6].sale.recovery[entrant], 0)
        for t, (a, b) in enumerate(zip(history.rows, history.rows[1:]), 1):
            left = a.produced - history.details[t-1].setup
            right = b.produced - history.details[t].setup
            h = 1 + p.conversion_growth
            ratio = ((right + (h-1)*b.purchases) / left
                     * right / (left + (1/h-1)*a.purchases))**.5
            self.assertAlmostEqual(b.output/a.output, ratio, places=12)
            self.assertEqual(right, b.purchases + b.public + b.investment + b.inventory - a.inventory)
        conservative = model.history(p, replace(policy, buffer_months=3))
        self.assertEqual(conservative.rows[:6], history.rows[:6])
        self.assertFalse(any(conservative.details[6].sale.entered))

    def test_amortization_enters_liquid_wealth_only_in_demand(self):
        p, labour, policy, signals = setup(1)
        neutral = replace(policy, run_in=False)
        faster = replace(neutral, account_rule=replace(policy.account_rule, principal_rate=.01))
        orders, paid = [], []
        for plan in (neutral, faster):
            with patch.object(base, "_fill", wraps=base._fill) as fill:
                run = model.simulate("F", (Shock(),), p, labour, plan, signals)
                self.assertIsNone(run.failure)
                orders.append(fill.call_args.args[1:])
                paid.append(run.details[1].service.principal_paid)
        differential = (paid[1] - paid[0]) / run.rows[1].quote
        self.assertGreater(differential, 100)
        # Demand moves with the .15 wealth term and the group-specific
        # adjustment speed, with up to one lot of difference from rounding.
        self.assertAlmostEqual(orders[1][0] - orders[0][0], -.16*.15*differential, delta=1.)
        self.assertAlmostEqual(orders[1][1] - orders[0][1], .12*.15*differential, delta=1.)

    def test_close_does_not_rewrite_history(self):
        p, _, policy, _ = setup()
        original = model.history(p, policy)
        changed = replace(policy.activity[-1], payroll_growth=.08)
        other = model.history(p, replace(policy, activity=policy.activity[:-1] + (changed,)))
        self.assertEqual(original.rows[:-1], other.rows[:-1])
        self.assertEqual(original.details[:-1], other.details[:-1])
        self.assertNotEqual(original.rows[-1], other.rows[-1])
