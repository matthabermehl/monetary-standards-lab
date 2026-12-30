"""Synthetic checks of the observed-shipment production rule."""
from dataclasses import dataclass
from unittest import TestCase

from studies.fit.adaptive import market
from studies.fit.growing.model import LOTS
from . import production


@dataclass(frozen=True)
class Close:
    sales: tuple[int, ...]
    final: tuple[int, ...]
    inventory: tuple[int, ...]


def close(equipment, *, final=600, goods=1_200):
    trade = market.clear((equipment,), ((1,),), (goods,), (0,), 1)
    return Close((final + trade.investment[0],), (final,), (trade.remaining[0] - final,))


def plan(prior, history=(), **policy):
    return production.plan((1_000.,), 1., prior, (1_000,), 0,
                           equipment_history=tuple(map(production.equipment_sales, history)),
                           **policy)[0]


class Production(TestCase):
    def test_equipment_release_uses_stock_but_does_not_raise_smoothed_sales(self):
        baseline, pulse = close(400), close(480)
        self.assertEqual(production.equipment_sales(pulse), (480,))
        self.assertEqual(pulse.inventory[0] - baseline.inventory[0], -80)
        # The old rebound includes 20 lots of repeat orders and 24 of stock
        # recovery. Each switch removes or reduces only its own contribution.
        for smooth, phase, expected in ((False, False, 1_044), (True, False, 1_024),
                                       (False, True, 1_032), (True, True, 1_012)):
            with self.subTest(smooth=smooth, phase=phase):
                policy = dict(smooth_sales=smooth, phase_inventory=phase)
                self.assertEqual(plan(baseline, (baseline, baseline), **policy), 1_000)
                self.assertEqual(plan(pulse, (baseline, baseline), **policy), expected)
        # A single release is also filtered at the first simulated close.
        self.assertEqual(plan(pulse, (baseline,), smooth_sales=True), 1_024)
        # The isolated release does not produce a later forecast echo either.
        self.assertEqual(plan(baseline, (baseline, pulse), smooth_sales=True), 1_000)
        self.assertEqual(plan(baseline, (pulse, baseline), smooth_sales=True), 1_000)

    def test_sustained_equipment_step_enters_forecast_after_two_closes(self):
        baseline = close(400)
        # Keep inventory at target to measure the forecast alone.
        step = close(480, goods=1_280)
        self.assertEqual(plan(baseline, smooth_sales=True), 1_000)
        self.assertEqual(plan(step, (baseline, baseline), smooth_sales=True), 1_000)
        self.assertEqual(plan(step, (baseline, step), smooth_sales=True), 1_020)
        self.assertEqual(plan(step, (step, step), smooth_sales=True), 1_020)

    def test_final_sales_and_unfilled_household_orders_still_reach_forecast(self):
        baseline = close(400)
        final_step = close(400, final=680, goods=1_280)
        self.assertEqual(plan(final_step, (baseline, baseline), smooth_sales=True), 1_020)
        self.assertEqual(production.plan((1_000.,), 1., baseline, (1_000,), 80_000,
                                         smooth_sales=True), (1_020,))

    def test_inventory_response_runs_in_both_directions_and_uses_real_stock(self):
        for stock, legacy, phased in ((100, 1_030, 1_015), (300, 970, 985)):
            with self.subTest(stock=stock):
                prior = close(400, goods=1_000 + stock)
                self.assertEqual(plan(prior), legacy)
                self.assertEqual(plan(prior, phase_inventory=True), phased)
        # At unchanged sales the remaining deficit is carried to the next
        # review as physical inventory and the adjustment falls from 15 to 13.
        prior = close(400, goods=1_100)
        output = plan(prior, phase_inventory=True)
        following = close(400, goods=prior.inventory[0] + output)
        self.assertEqual(following.inventory, (115,))
        self.assertEqual(plan(following, phase_inventory=True), 1_013)

    def test_cap_and_failed_estate(self):
        prior = Close((5_000, 3_000, 0), (600, 600, 0), (0, 200, 10_000))
        self.assertEqual(production.plan((1_000.5, 0., 1_000.), 1., prior,
                                         (1_000, 1_000, 1_000), 1_000,
                                         smooth_sales=True, phase_inventory=True), (1_150, 0, 0))

    def test_legacy_expression_has_exact_rounding_and_caps(self):
        capacities = (971.737, 23.75, 0., 1006.12, 100., 100.)
        prior = Close((1_145, 500, 200, 693, 100, 100), (600, 30, 0, 420, 60, 60),
                      (179, 0, 0, 600, 15, 25))
        opening_sales = (348_312, 16_909, 250_000, 300_000, 1, 1)
        for factor, short_orders in ((.97812, 11_273), (1.01974, 84_225), (1., 0)):
            expected = []
            for i, cap in enumerate(capacities):
                forecast = prior.sales[i] + short_orders * opening_sales[i] / LOTS
                wanted = .75 * cap + .25 * factor * forecast - .30 * (prior.inventory[i] - .2 * cap)
                expected.append(max(0, min(round(wanted), int(1.15 * cap))))
            self.assertEqual(production.plan(capacities, factor, prior, opening_sales, short_orders),
                             tuple(expected))
