"""Synthetic causal and settlement checks for private project channels."""

from dataclasses import replace
from unittest import TestCase

from studies.fit.adaptive import market
from studies.fit.adaptive.conditions import Signal
from studies.fit.continuity import model as continuity
from studies.fit.formation import projects as formation
from studies.fit.growing.model import CAPITAL_RATIO, WEAR
from studies.fit.housing import market as housing_market
from studies.fit.renewal import projects as ledger
from studies.fit.transition import capital
from studies.fit.transition.test_model import setup

from . import projects


class Projects(TestCase):
    def setUp(self):
        self.p, _, self.policy, _ = setup(4)
        self.old, self.initial = continuity.opening(self.p, self.policy)
        self.shares = self.policy.demand_model.weights
        self.full_stocks = capital.opening(self.initial.capital, self.shares)
        self.stocks = tuple(row[:3] + (0,) + row[4:] for row in self.full_stocks)
        self.prior = replace(projects.remove_public_projects(self.initial, weights=self.shares),
                             capital=capital.buyer_totals(self.stocks))

    def plan(self, *, old=None, prior=None, stocks=None, oil=Signal(), housing=None, plans=(),
             gap=0., active=None, **controls):
        old = self.old if old is None else old
        prior = self.prior if prior is None else prior
        stocks = self.stocks if stocks is None else stocks
        return projects.plan(
            old, prior, self.initial, self.p, self.policy, oil,
            old.potential, (WEAR + .02) * CAPITAL_RATIO, gap,
            prior.active if active is None else active,
            stocks=stocks, depreciation=capital.depreciation(stocks, rates=self.policy.wear_rates),
            intent=None, housing_factor=1., prior_plans=plans, opening_stocks=self.stocks,
            housing=projects.HousingSignals() if housing is None else housing, **controls)

    def test_inherited_public_projects_stock_and_wear_are_excluded(self):
        wear = capital.depreciation(self.full_stocks, rates=self.policy.wear_rates)
        historical, _, _ = formation._investment(
            self.old, self.initial, self.initial, self.p, self.policy, Signal(), self.old.potential,
            (WEAR + .02) * CAPITAL_RATIO, .025, self.initial.active,
            wear_by_buyer=capital.buyer_totals(wear))
        inherited = replace(self.initial, decisions=historical, investment=(0,) * 10,
                            maintenance_gap=capital.buyer_totals(wear),
                            expansion_plan=tuple(d.expansion.proposed for d in historical))
        adjusted = projects.remove_public_projects(inherited, weights=self.shares)
        self.assertEqual(adjusted.capital, inherited.capital)
        self.assertEqual(adjusted.investment, inherited.investment)
        self.assertLess(sum(adjusted.maintenance_gap), sum(inherited.maintenance_gap))
        self.assertLess(sum(adjusted.expansion_plan), sum(inherited.expansion_plan))
        self.assertLess(sum(d.backlog for d in adjusted.decisions), sum(d.backlog for d in historical))

        _, _, _, plans = self.plan(old=replace(self.old, period=1), prior=adjusted)
        for plan in plans:
            public = plan.decisions[projects.GOVERNMENT]
            self.assertFalse(public.active)
            self.assertEqual((public.wear, public.proposed, public.backlog, public.requested,
                              plan.maintenance[projects.GOVERNMENT], plan.orders[projects.GOVERNMENT]),
                             (0, 0, 0, 0, 0, 0))
        with self.assertRaisesRegex(ValueError, "public stock"):
            self.plan(stocks=self.full_stocks)
        stray = replace(plans[0], expansion=(0, 0, 0, 1, 0))
        with self.assertRaisesRegex(ValueError, "install public capital"):
            projects.installations((1,), (stray,))

    def test_persistent_oil_weakness_changes_merchants_but_leaves_housing_screen(self):
        neutral = self.plan()[3]
        weak = self.plan(oil=Signal(collateral=.61))[3]
        self.assertLess(weak[0].commercial_limit, neutral[0].commercial_limit)
        for asset in (projects.EQUIPMENT, projects.IP):
            self.assertLess(weak[0].decisions[asset].expansion.proposed,
                            neutral[0].decisions[asset].expansion.proposed)
            self.assertLess(weak[0].decisions[asset].replacement.proposed,
                            neutral[0].decisions[asset].replacement.proposed)
            self.assertLess(weak[0].decisions[asset].replacement.expected_return,
                            neutral[0].decisions[asset].replacement.expected_return)
        for base, stressed in zip(neutral, weak, strict=True):
            self.assertEqual(base.decisions[projects.RESIDENTIAL], stressed.decisions[projects.RESIDENTIAL])
            self.assertEqual(base.housing_pipeline, stressed.housing_pipeline)
            self.assertEqual(base.residential_limit, stressed.residential_limit)
        self.assertEqual(self.plan(oil=Signal(impulse=.75, collateral=.61), oil_sensitive=False)[3], neutral)

    def test_dated_vacancy_rents_prices_and_mortgage_change_housing_only(self):
        prior = housing_market.opening(100_000, 10_000, vacancy=(.05, .05, .05), land_ratio=.3)
        strong = replace(prior, regions=tuple(replace(region, households=region.stock,
                                                     rent=round(region.rent * 1.03),
                                                     land_value=round(region.land_value * 1.10))
                                              for region in prior.regions))
        tight = projects.housing_signals(strong, prior, .045, prior)
        vacancy = replace(tight, vacancy=.12)
        expensive = replace(tight, mortgage_rate=.13)
        lower_rent = replace(tight, rent_growth=0., rent_yield=.02)
        lower_price_growth = replace(tight, price_growth=0.)
        baseline = self.plan(housing=tight)[3]
        self.assertGreater(tight.rent_growth, 0.)
        self.assertGreater(tight.price_growth, 0.)
        for other in (vacancy, expensive, lower_rent, lower_price_growth):
            alternative = self.plan(housing=other)[3]
            self.assertLess(sum(plan.housing_pipeline.prepared for plan in alternative),
                            sum(plan.housing_pipeline.prepared for plan in baseline))
            self.assertLess(alternative[0].decisions[0].replacement.expected_return
                            - alternative[0].decisions[0].replacement.hurdle,
                            baseline[0].decisions[0].replacement.expected_return
                            - baseline[0].decisions[0].replacement.hurdle)
            self.assertEqual(alternative[0].decisions[1:], baseline[0].decisions[1:])
            self.assertEqual(alternative[0].commercial_limit, baseline[0].commercial_limit)
        extraction_distress = replace(self.prior, confidence=(-.5,) + self.prior.confidence[1:])
        distressed = self.plan(housing=tight, prior=extraction_distress)[3]
        self.assertEqual(distressed[0].decisions[0], baseline[0].decisions[0])
        self.assertNotEqual(distressed[0].decisions[1:3], baseline[0].decisions[1:3])

    def test_pipeline_delivery_and_wear_reconcile_under_shared_rationing(self):
        plans, state, stocks, old = (), self.prior, self.stocks, self.old
        housing = projects.HousingSignals(vacancy=.01, rent_yield=.06, rent_growth=.10,
                                          price_growth=.10, mortgage_rate=.04)
        starts = []
        for t in range(3):
            old_plans = plans
            decisions, approved, denied, plans = self.plan(
                old=old, prior=state, housing=housing, stocks=stocks, plans=plans, gap=.02)
            starts.append(sum(p.housing_pipeline.prepared for p in plans))
            matured = sum(p.decisions[0].expansion.proposed for p in plans)
            self.assertEqual(matured, starts[t - 2] if t >= 2 else 0)
            # Real common supplier and cash rationing, not an assumed fill.
            needs = sum(approved)
            shipment = market.clear(approved, self.policy.matrix, (needs // 20,) * 10,
                                    (self.old.quote * (needs // 25),) * 10, self.old.quote)
            installed = projects.installations(shipment.investment, plans)
            wear = capital.depreciation(stocks, rates=self.policy.wear_rates)
            closing = capital.close(stocks, wear, installed)
            maintenance = tuple(ledger.execute(d, n, maintenance_gap=g).maintenance_gap
                                for d, n, g in zip(decisions, shipment.investment,
                                                   state.maintenance_gap, strict=True))
            self.assertTrue(any(n > 0 for n in approved))
            self.assertTrue(any(n > 0 for n in shipment.investment))
            self.assertGreater(sum(shipment.denied) + sum(shipment.unfilled), 0)
            if t == 1:
                with self.assertRaises(ValueError):
                    projects.installations((approved[0] + 1,) + shipment.investment[1:], plans)
            for i, plan in enumerate(plans):
                paid = shipment.investment[i]
                self.assertEqual(approved[i] + denied[i], decisions[i].requested)
                self.assertEqual(approved[i], sum(plan.orders))
                self.assertEqual(approved[i], paid + shipment.denied[i] + shipment.unfilled[i])
                self.assertEqual(paid, sum(installed[i]))
                self.assertEqual(sum(closing[i]), sum(stocks[i]) - sum(wear[i]) + paid)
                self.assertLessEqual(plan.orders[0], plan.residential_limit)
                self.assertLessEqual(sum(plan.orders[1:]), plan.commercial_limit)
                self.assertEqual(closing[i][3], 0)
                self.assertTrue(all(0 <= add <= order for add, order in zip(installed[i], plan.orders)))
                if old_plans:
                    for before, after in zip(old_plans[i].decisions, plan.decisions, strict=True):
                        self.assertEqual(before.backlog + after.proposed,
                                         after.requested + after.expired + after.backlog + after.cancelled)
            state = replace(state, investment=shipment.investment, capital=capital.buyer_totals(closing),
                            maintenance_gap=maintenance, decisions=decisions)
            stocks, old = closing, replace(old, period=old.period + 1)
        _, blocked, _, failed = self.plan(old=old, prior=state, stocks=stocks, plans=plans,
                                         active=(False,) + state.active[1:])
        self.assertGreater(starts[0], 0)
        self.assertEqual(blocked[0], 0)
        self.assertEqual(failed[0].housing_pipeline.cancelled, sum(plans[0].housing_pipeline.preparing))
        self.assertGreater(failed[0].housing_pipeline.cancelled, 0)
