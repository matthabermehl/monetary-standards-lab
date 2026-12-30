"""Synthetic channel isolation, fixed-cash receipts and exact stock checks."""

from dataclasses import replace
from unittest import TestCase

from studies.fit.adaptive import market
from studies.fit.adaptive.conditions import Signal
from studies.fit.continuity import model as continuity
from studies.fit.growing.model import CAPITAL_RATIO, WEAR
from studies.fit.public import projects as baseline
from studies.fit.transition import capital
from studies.fit.transition.test_model import setup

from . import projects


class Projects(TestCase):
    def setUp(self):
        self.p, _, self.policy, _ = setup(4)
        self.old, self.initial = continuity.opening(self.p, self.policy)
        self.stocks = tuple(row[:3] + (0,) + row[4:] for row in
                            capital.opening(self.initial.capital, self.policy.demand_model.weights))
        self.prior = replace(baseline.remove_public_projects(
            self.initial, weights=self.policy.demand_model.weights),
            capital=capital.buyer_totals(self.stocks))
        self.housing = projects.HousingSignals(vacancy=.01, rent_yield=.06,
                                              rent_growth=.10, price_growth=.10, mortgage_rate=.04)

    def plan(self, *, module=projects, old=None, prior=None, stocks=None, oil=Signal(),
             prior_plans=(), **controls):
        stocks = self.stocks if stocks is None else stocks
        return module.plan(
            self.old if old is None else old, self.prior if prior is None else prior,
            self.initial, self.p, self.policy, oil, self.old.potential,
            (WEAR + .02) * CAPITAL_RATIO, .02, self.prior.active,
            stocks=stocks, depreciation=capital.depreciation(stocks, rates=self.policy.wear_rates),
            intent=None, housing_factor=1., prior_plans=prior_plans,
            opening_stocks=self.stocks, housing=self.housing, **controls)

    def test_default_is_exact_baseline_for_neutral_and_oil_shock(self):
        for oil in (Signal(), Signal(impulse=.7, collateral=.5, demand=.9, equipment_change=.2)):
            control = self.plan(module=baseline, oil=oil)
            actual = self.plan(oil=oil)
            self.assertEqual(actual, control)
            receipts = tuple(n // 3 for n in actual[1])
            self.assertEqual(projects.installations(receipts, actual[3]),
                             baseline.installations(receipts, control[3]))
            expected = tuple(projects.ledger.execute(d, n, maintenance_gap=g) for d, n, g in
                             zip(actual[0], receipts, self.prior.maintenance_gap, strict=True))
            self.assertEqual(projects.executions(receipts, actual[3]), expected)

    def test_direct_project_oil_control_leaves_dated_housing_screen_independent(self):
        neutral = self.plan(oil=Signal(demand=.9, equipment_change=.2))
        weak = self.plan(oil=Signal(impulse=.7, collateral=.5, demand=.9, equipment_change=.2))
        off = self.plan(oil=Signal(impulse=.7, collateral=.5, demand=.9, equipment_change=.2),
                        direct_oil=False)
        self.assertEqual(neutral, off)
        self.assertNotEqual(weak, neutral)
        for before, after in zip(neutral[3], weak[3], strict=True):
            self.assertEqual(before.decisions[0], after.decisions[0])
            self.assertEqual(before.housing_pipeline, after.housing_pipeline)
            self.assertEqual(before.residential_limit, after.residential_limit)

    def test_independent_admission_removes_commercial_repair_veto(self):
        first = self.plan()[3]
        # Mature known residential preparations, holding housing quotes fixed.
        waiting = tuple(replace(p, housing_pipeline=replace(
            p.housing_pipeline, preparing=(1000, 0))) for p in first)
        prior = replace(self.prior, investment=(0,) * 10, maintenance_gap=tuple(
            sum(p.maintenance) + sum(d.wear for d in p.decisions) for p in first))
        # Commercial collateral can stop commercial orders while the contractor
        # remains active. No new residential cash or collateral is supplied.
        stocks = tuple((row[0], 0, row[2], 0, row[4]) for row in self.stocks)
        old = replace(self.old, period=self.old.period + 1)
        ordinary = self.plan(old=old, prior=prior, prior_plans=waiting, stocks=stocks)
        separated = self.plan(old=old, prior=prior, prior_plans=waiting, stocks=stocks, independent_admission=True)
        self.assertGreater(sum(p.expansion[0] for p in separated[3]), 0)
        self.assertEqual(sum(p.expansion[0] for p in ordinary[3]), 0)
        self.assertEqual(ordinary[0], separated[0])
        for p in separated[3]:
            self.assertEqual(sum(p.orders[1:]), 0)
            self.assertLessEqual(p.orders[0], p.residential_limit)

    def test_residential_priority_reallocates_fixed_receipts_and_maintenance(self):
        original = self.plan()[3][0]
        # Explicit small contract book makes the alternative accounting visible:
        # 2 housing repairs, 4 housing expansions, 8 business repairs.
        decision = original.decisions[0]
        residential = replace(decision, replacement=replace(decision.replacement, requested=2, backlog=0),
                              expansion=replace(decision.expansion, requested=4), wear=2)
        business = replace(original.decisions[1], replacement=replace(
            original.decisions[1].replacement, requested=8, backlog=0), wear=8)
        decisions = (residential, business, *original.decisions[2:])
        decisions = tuple(replace(d, replacement=replace(d.replacement, backlog=0), wear=0)
                          if k >= 2 else d for k, d in enumerate(decisions))
        plain = replace(original, decisions=decisions, maintenance=(0,) * 5,
                        replacement=(2, 8, 0, 0, 0), expansion=(4, 0, 0, 0, 0))
        protected = projects.BuyerPlan(plain.decisions, plain.maintenance, plain.replacement,
                                      plain.expansion, plain.housing_pipeline,
                                      plain.residential_limit, plain.commercial_limit,
                                      protect_residential=True)
        self.assertEqual(projects.installations((5,), (plain,)), ((1, 4, 0, 0, 0),))
        self.assertEqual(projects.installations((5,), (protected,)), ((5, 0, 0, 0, 0),))
        receipt = projects.executions((5,), (protected,))[0]
        self.assertEqual((receipt.replacement, receipt.expansion, receipt.maintenance_gap), (2, 3, 8))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            projects.installations((15,), (protected,))

    def test_three_quarter_paired_replay_preserves_cash_and_category_stocks(self):
        outcomes = []
        for protected in (False, True):
            prior, stocks, plans = self.prior, self.stocks, ()
            housing_received = 0
            for t in range(3):
                decisions, approved, denied, plans = self.plan(
                    old=replace(self.old, period=self.old.period + t), prior=prior,
                    stocks=stocks, prior_plans=plans, independent_admission=True,
                    protect_residential=protected)
                # The normal clearing entrypoint supplies real funding and stock
                # constraints, with no receipts available for same-round funding.
                demand = sum(approved)
                available = (max(1, demand // 15),) * 10
                cash = (self.old.quote * max(1, demand // 30),) * 10
                trade = market.clear(approved, self.policy.matrix, available, cash, self.old.quote)
                self.assertEqual(sum(trade.cash), sum(cash))
                for i in range(10):
                    self.assertEqual(trade.cash[i], cash[i] + trade.receipts[i] - sum(trade.payments[i]))
                    self.assertEqual(approved[i], trade.investment[i] + trade.denied[i] + trade.unfilled[i])
                installed = projects.installations(trade.investment, plans)
                execution = projects.executions(trade.investment, plans)
                wear = capital.depreciation(stocks, rates=self.policy.wear_rates)
                closing = capital.close(stocks, wear, installed)
                traces = projects.trace(trade.investment, plans)
                for i, tr in enumerate(traces):
                    self.assertEqual(sum(tr.requested), decisions[i].requested)
                    self.assertEqual(sum(tr.admission_denied), denied[i])
                    self.assertEqual(sum(tr.achieved), trade.investment[i])
                    self.assertEqual(sum(tr.settlement_shortfall), trade.denied[i] + trade.unfilled[i])
                    self.assertEqual(execution[i].replacement + execution[i].expansion, trade.investment[i])
                    for k in range(5):
                        self.assertEqual(closing[i][k], stocks[i][k] - wear[i][k] + installed[i][k])
                        self.assertLessEqual(installed[i][k], plans[i].orders[k])
                housing_received += sum(row[0] for row in installed)
                prior = replace(prior, capital=capital.buyer_totals(closing), investment=trade.investment,
                                decisions=decisions, maintenance_gap=tuple(x.maintenance_gap for x in execution))
                stocks = closing
            outcomes.append(housing_received)
        self.assertGreater(outcomes[1], outcomes[0])
