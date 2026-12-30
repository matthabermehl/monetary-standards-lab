"""Synthetic cases for asset services, project renewal and delivery."""
from dataclasses import replace
from unittest import TestCase

from studies.fit.adaptive.conditions import Signal
from studies.fit.continuity import model as continuity
from studies.fit.formation import projects as formation
from studies.fit.growing.model import CAPITAL_RATIO, WEAR
from studies.fit.renewal import projects as ledger
from studies.fit.transition import capital
from studies.fit.transition.test_model import setup

from . import production


class Production(TestCase):
    def setUp(self):
        self.p, _, self.policy, _ = setup(4)
        self.old, self.initial = continuity.opening(self.p, self.policy)
        self.stocks = capital.opening(self.initial.capital, self.policy.demand_model.weights)

    def plan(self, *, oil=Signal(), housing_factor=1., old=None, prior=None,
             stocks=None, prior_plans=(), gap=0., active=None):
        old = self.old if old is None else old
        prior = self.initial if prior is None else prior
        stocks = self.stocks if stocks is None else stocks
        return production.plan(
            old, prior, self.initial, self.p, self.policy, oil,
            old.potential, (WEAR + .02) * CAPITAL_RATIO, gap,
            prior.active if active is None else active,
            stocks=stocks, depreciation=capital.depreciation(stocks, rates=self.policy.wear_rates),
            intent=None, housing_factor=housing_factor, prior_plans=prior_plans,
            opening_stocks=self.stocks,
        )

    def test_services_and_collateral_have_separate_asset_perimeters(self):
        opening = ((100, 40, 20, 60, 20),) * 10
        stocks = ((500, 40, 20, 80, 10), (100, 60, 20, 60, 20),
                  (100, 40, 40, 60, 20), (500, 0, 0, 500, 500)) + opening[4:]
        active = (True,) * 4 + (False,) + (True,) * 5
        caps = production.capacities(stocks, opening, active, (100,) * 10, 1.)
        self.assertEqual(caps[0], 100.)
        self.assertAlmostEqual(caps[1], 100 * (70 / 50) ** .25)
        self.assertAlmostEqual(caps[2], 100 * (60 / 50) ** .25)
        self.assertEqual(caps[3:5], (0., 0.))
        self.assertEqual(production.collateral(stocks)[:5], (40, 60, 40, 0, 40))
        self.assertEqual(production.institutional_services(stocks), (1060, 670))

    def test_dated_housing_and_oil_change_the_relevant_starts(self):
        _, _, _, baseline = self.plan()
        _, _, _, tight_housing = self.plan(housing_factor=.4)
        _, _, _, weak_oil = self.plan(oil=Signal(impulse=.8, collateral=.6))
        self.assertLess(tight_housing[0].decisions[0].expansion.proposed,
                        baseline[0].decisions[0].expansion.proposed)
        self.assertEqual(tight_housing[0].decisions[1:], baseline[0].decisions[1:])
        for category in (1, 2):
            self.assertLess(weak_oil[0].decisions[category].expansion.proposed,
                            baseline[0].decisions[category].expansion.proposed)
            self.assertLess(weak_oil[2].decisions[category].expansion.proposed,
                            baseline[2].decisions[category].expansion.proposed)
            self.assertEqual(weak_oil[6].decisions[category], baseline[6].decisions[category])
        self.assertEqual(weak_oil[0].decisions[3:], baseline[0].decisions[3:])

    def test_user_cost_and_equipment_price_are_asset_specific(self):
        costs = production.user_costs(self.policy.wear_rates, 0.)
        self.assertGreater(costs[2], costs[1])
        self.assertGreater(costs[1], costs[0])
        _, _, _, baseline = self.plan()
        _, _, _, equipment = self.plan(oil=Signal(equipment_change=.4))
        self.assertLess(equipment[0].decisions[1].expansion.proposed,
                        baseline[0].decisions[1].expansion.proposed)
        self.assertEqual(equipment[0].decisions[2], baseline[0].decisions[2])

    def test_delivery_maintenance_and_cancelled_estate_conserve_integer_lots(self):
        decisions, approved, limited, plans = self.plan(gap=.025)
        self.assertTrue(any(d.backlog for d in decisions))
        actual = tuple(amount // 2 for amount in approved)
        additions = production.installations(actual, plans)
        wear = capital.depreciation(self.stocks, rates=self.policy.wear_rates)
        stocks = capital.close(self.stocks, wear, additions)
        maintenance = tuple(ledger.execute(d, delivered).maintenance_gap for d, delivered in
                            zip(decisions, actual, strict=True))
        prior = replace(self.initial, capital=capital.buyer_totals(stocks), decisions=decisions,
                        investment=actual, maintenance_gap=maintenance,
                        expansion_plan=tuple(d.expansion.proposed for d in decisions))
        for i, (d, approved_lots, denied, lots, paid, plan) in enumerate(
                zip(decisions, approved, limited, actual, additions, plans, strict=True)):
            self.assertEqual(approved_lots + denied, d.requested)
            self.assertEqual(sum(plan.orders), approved_lots)
            self.assertEqual(sum(paid), lots)
            self.assertTrue(all(0 <= x <= limit for x, limit in zip(paid, plan.orders, strict=True)))
            self.assertEqual(sum(stocks[i]), self.initial.capital[i] - sum(wear[i]) + lots)
        with self.assertRaises(ValueError):
            production.installations((approved[0] + 1,) + actual[1:], plans)

        active = (False,) + prior.active[1:]
        after, next_approved, _, next_plans = self.plan(
            old=replace(self.old, period=1), prior=prior, stocks=stocks, active=active,
            prior_plans=plans,
        )
        self.assertEqual(after[0].cancelled, decisions[0].backlog)
        self.assertEqual(next_approved[0], 0)
        for i in range(1, 10):
            self.assertEqual(sum(next_plans[i].maintenance), maintenance[i])
            for before, later in zip(plans[i].decisions, next_plans[i].decisions, strict=True):
                self.assertEqual(before.backlog + later.proposed,
                                 later.requested + later.backlog + later.expired + later.cancelled)

    def test_inherited_project_cohorts_expire_without_erasing_maintenance(self):
        wear = capital.depreciation(self.stocks, rates=self.policy.wear_rates)
        decisions, _, _ = formation._investment(
            self.old, self.initial, self.initial, self.p, self.policy, Signal(),
            self.old.potential, (WEAR + .02) * CAPITAL_RATIO, .025, self.initial.active,
            wear_by_buyer=capital.buyer_totals(wear),
        )
        stocks = capital.close(self.stocks, wear, ((0,) * 5,) * 10)
        prior = replace(self.initial, capital=capital.buyer_totals(stocks), decisions=decisions,
                        investment=(0,) * 10, maintenance_gap=capital.buyer_totals(wear),
                        expansion_plan=tuple(d.expansion.proposed for d in decisions))
        prior_deadline = max(c.deadline for d in decisions for queue in d.pending for c in queue)
        next_decisions, _, _, plans = self.plan(
            old=replace(self.old, period=prior_deadline), prior=prior, stocks=stocks)
        self.assertTrue(any(d.replacement.backlog for d in decisions))
        for before, after, plan in zip(decisions, next_decisions, plans, strict=True):
            self.assertEqual(after.replacement.expired, before.replacement.backlog)
            self.assertEqual(after.expansion.expired, before.expansion.backlog)
            self.assertEqual(sum(plan.maintenance), before.wear)
            self.assertEqual(ledger.execute(after, 0, maintenance_gap=before.wear).maintenance_gap,
                             before.wear + after.wear)
