"""Independent synthetic checks for one observation per four-arm world."""
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
from math import comb, log
from pathlib import Path
import unittest

from lab.statistics import (
    ARMS, FAMILY_ALPHA, TAIL, ArmFailure, ArmOutcome, H1Design, LiquidityInvariant,
    LiquidityTable, MissingPaths, Support, WorldPlan, analyze, binomial_lower,
    binomial_upper, describe, empirical_bernstein_radius, plan_worlds,
    projected_liquidity_distance, reduce_worlds,
)


ROOT = Path(__file__).resolve().parents[1]
DESIGN = H1Design(50, Support(-1.0, 1.0), "synthetic bounds on basket flows")


def fixture(n=2, *, alternate=True):
    plans = tuple(WorldPlan(i, f"cohort-{i}", 2 if i % 2 == 0 else 8) for i in range(n))
    outcomes = []
    for plan in plans:
        i, cohort, count = plan.world_id, plan.cohort_id, plan.eligible_households
        for arm, shortfall, access, value in (
            ("BC", .6, .5, -.05), ("BX", .4, 1, .05),
            ("FC", .8, 1, .10), ("FX", .7, .5, -.10),
        ):
            if alternate and i % 2:
                shortfall = 1 - shortfall
            outcomes.append(ArmOutcome(
                i, arm, cohort, shortfall, int(count * access), value * count * 50, False
            ))
    return plans, tuple(outcomes)


class FourArmReduction(unittest.TestCase):
    def test_pair_first_and_use_one_equal_weight_per_world(self):
        plans, outcomes = fixture()
        sample = reduce_worlds(plans, reversed(outcomes), DESIGN)
        self.assertEqual(sample.world_ids, (0, 1))
        self.assertAlmostEqual(sample.series("B", "S")[0], .2)
        self.assertAlmostEqual(sample.series("B", "S")[1], -.2)
        self.assertAlmostEqual(analyze(sample)["B"].bounds["S"].estimate, 0)
        self.assertEqual(sample.series("B", "A"), (.5, .5))
        self.assertEqual(sample.series("B", "V"), (.05, .05))
        self.assertEqual(sample.series("F", "V"), (-.10, -.10))
        contrast = sample.worlds[0].contrasts("V")
        self.assertAlmostEqual(contrast.monetary, -.15)
        self.assertAlmostEqual(contrast.bitcoin_contract, .1)
        self.assertAlmostEqual(contrast.fiat_contract, -.2)
        self.assertAlmostEqual(contrast.interaction, .3)
        self.assertAlmostEqual(contrast.package, -.05)

    def test_swap_contracts_flips_differences_but_value_is_new_x_level(self):
        plans, outcomes = fixture()
        swap = tuple(replace(row, arm=row.arm[0] + {"X": "C", "C": "X"}[row.arm[1]])
                     for row in outcomes)
        before = reduce_worlds(plans, outcomes, DESIGN)
        after = reduce_worlds(plans, swap, DESIGN)
        for standard, endpoint in product(("B", "F"), ("S", "A", "I")):
            self.assertEqual(after.series(standard, endpoint),
                             tuple(-x for x in before.series(standard, endpoint)))
        self.assertEqual(after.series("B", "V"), (-.05, -.05))

    def test_missing_failed_and_replaced_paths_cannot_enter_inference(self):
        plans, outcomes = fixture()
        partial = reduce_worlds(
            plans, (ArmFailure(0, "BC", "invalid_numeric"), *outcomes[2:]), DESIGN
        )
        self.assertEqual([(x.world_id, x.arm, x.reason) for x in partial.issues],
                         [(0, "BC", "invalid_numeric"), (0, "BX", "missing")])
        with self.assertRaisesRegex(MissingPaths, "0/BC"):
            analyze(partial)
        with self.assertRaisesRegex(MissingPaths, "unavailable arms"):
            partial.series("F", "A")
        with self.assertRaisesRegex(ValueError, "unplanned world"):
            reduce_worlds(plans, (*outcomes[1:], replace(outcomes[0], world_id=2)), DESIGN)
        with self.assertRaisesRegex(ValueError, "duplicate arm"):
            reduce_worlds(plans, (*outcomes, outcomes[0]), DESIGN)
        with self.assertRaisesRegex(ValueError, "duplicate world"):
            reduce_worlds((*plans, plans[0]), outcomes, DESIGN)
        bounds = partial.missing_mean_bounds()
        for observed, expected in zip((bounds["B"]["S"].lower, bounds["B"]["S"].upper),
                                      (-.6, .4), strict=True):
            self.assertAlmostEqual(observed, expected)
        self.assertEqual(bounds["B"]["V"], Support(-.475, .525))
        self.assertEqual(bounds["F"]["A"], Support(-.5, -.5))

    def test_cohort_and_full_support_are_checked(self):
        plans, outcomes = fixture()
        for invalid, reason in (
            (replace(outcomes[0], cohort_id="other"), "cohort"),
            (replace(outcomes[0], settled=3), "settled"),
            (replace(outcomes[0], shortfall=float("nan")), "shortfall"),
            (replace(outcomes[0], net_of_custody=-101), "investor support"),
            (replace(outcomes[0], breach=1), "breach"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                reduce_worlds(plans, (invalid, *outcomes[1:]), DESIGN)
        with self.assertRaisesRegex(ValueError, "eligible"):
            WorldPlan(0, "empty", 0)
        with self.assertRaisesRegex(ValueError, "finite"):
            Support(0, float("inf"))

    def test_single_extreme_loss_retains_its_world_and_full_support(self):
        plans, outcomes = fixture(32)
        loss = replace(outcomes[-3], net_of_custody=-plans[-1].eligible_households * 50)
        sample = reduce_worlds(reversed(plans), (*outcomes[:-3], loss, *outcomes[-2:]), DESIGN)
        value = analyze(sample)["B"].bounds["V"]
        self.assertEqual(sample.series("B", "V")[-1], -1)
        self.assertAlmostEqual(value.estimate, (31 * .05 - 1) / 32)
        expected_sigma = 1.05 / 32**.5
        expected_radius = ((2 * log(320) / 32)**.5 * expected_sigma
                           + 14 * log(320) / (3 * 31))
        self.assertAlmostEqual(value.distance, expected_radius)

    def test_pool_losses_and_all_unfunded_worlds_remain_in_sample(self):
        plans, outcomes = fixture()
        no_funding = replace(outcomes[1], settled=0, net_of_custody=-10)
        sample = reduce_worlds(plans, (outcomes[0], no_funding, *outcomes[2:]), DESIGN)
        self.assertEqual(sample.series("B", "A"), (-.5, .5))
        self.assertEqual(sample.series("B", "V"), (-.10, .05))


class ExactBounds(unittest.TestCase):
    def test_registered_error_allocation_and_full_support_radius(self):
        study = json.loads((ROOT / "protocol/study.json").read_text())
        self.assertEqual(ARMS, ("BC", "BX", "FC", "FX"))
        self.assertEqual((FAMILY_ALPHA, TAIL), (.05, .00625))
        self.assertEqual(TAIL * study["inference"]["tests"], FAMILY_ALPHA)
        plans, outcomes = fixture()
        result = analyze(reduce_worlds(plans, outcomes, DESIGN))
        self.assertEqual(sum(len(test.bounds) for test in result.values()), 8)
        for test in result.values():
            for endpoint, bound in test.bounds.items():
                self.assertEqual(bound.tail, TAIL)
                self.assertEqual(bound.margin, study["endpoints"][endpoint]["margin"])
                self.assertEqual(bound.precision, study["endpoints"][endpoint]["precision"])
        self.assertAlmostEqual(empirical_bernstein_radius(32, 0, Support(-1, 1)),
                               14 * log(320) / (3 * 31))
        self.assertGreater(empirical_bernstein_radius(21536, 0, Support(-1, 1)), .00125)
        self.assertLessEqual(empirical_bernstein_radius(21537, 0, Support(-1, 1)), .00125)

    def test_exact_binomial_inverts_independent_tail_sums(self):
        n, alpha = 21, TAIL / 2
        for k in (1, 3, 10, 18, 20):
            with self.subTest(k=k):
                lower, upper = binomial_lower(k, n, alpha), binomial_upper(k, n, alpha)
                upper_tail = sum(comb(n, j) * lower**j * (1 - lower)**(n - j)
                                 for j in range(k, n + 1))
                lower_tail = sum(comb(n, j) * upper**j * (1 - upper)**(n - j)
                                 for j in range(k + 1))
                self.assertAlmostEqual(upper_tail, alpha, places=13)
                self.assertAlmostEqual(lower_tail, alpha, places=13)

    def test_enumerate_one_sided_and_paired_coverage(self):
        alpha, n = TAIL / 2, 5
        upper = [binomial_upper(k, n, alpha) for k in range(n + 1)]
        lower = [binomial_lower(k, n, alpha) for k in range(n + 1)]
        for mass in range(101):
            p = Fraction(mass, 100)
            weights = [comb(n, k) * p**k * (1 - p)**(n - k) for k in range(n + 1)]
            self.assertLessEqual(sum(w for k, w in enumerate(weights) if p > upper[k]), alpha)
            self.assertLessEqual(sum(w for k, w in enumerate(weights) if p < lower[k]), alpha)
        for a, b in product(range(9), repeat=2):
            if a + b > 8:
                continue
            p, q = Fraction(a, 8), Fraction(b, 8)
            missed = Fraction(0)
            for x in range(n + 1):
                for y in range(n - x + 1):
                    weight = (comb(n, x) * comb(n - x, y) * p**x * q**y
                              * (1 - p - q)**(n - x - y))
                    if p - q > upper[x] - lower[y]:
                        missed += weight
            self.assertLessEqual(missed, TAIL)

    def test_coincident_breaches_do_not_turn_into_discordance(self):
        plans, outcomes = fixture(32)
        coincident = tuple(replace(row, breach=True) if row.world_id == 0 else row
                           for row in outcomes)
        bitcoin = analyze(reduce_worlds(plans, coincident, DESIGN))["B"]
        self.assertEqual(bitcoin.liquidity, LiquidityTable(31, 0, 0, 1))
        self.assertEqual(bitcoin.liquidity.absolute_risks, (1 / 32, 1 / 32))
        self.assertEqual(bitcoin.bounds["I"].estimate, 0)
        self.assertAlmostEqual(bitcoin.bounds["I"].bound, 1 - .003125**(1 / 32))
        self.assertAlmostEqual(bitcoin.bounds["I"].bound, .165, places=3)
        self.assertFalse(bitcoin.bounds["I"].meets_margin)
        self.assertFalse(bitcoin.bounds["I"].meets_precision)

    def test_paired_risk_uses_each_discordance_in_the_correct_tail(self):
        plans, outcomes = fixture(32)
        breached = {(0, "BX"), (1, "BX"), (2, "BC"), (3, "BC"), (3, "BX")}
        rows = (replace(row, breach=(row.world_id, row.arm) in breached) for row in outcomes)
        risk = analyze(reduce_worlds(plans, rows, DESIGN))["B"]
        self.assertEqual(risk.liquidity, LiquidityTable(28, 2, 1, 1))
        self.assertEqual(risk.liquidity.absolute_risks, (2 / 32, 3 / 32))
        self.assertEqual(risk.bounds["I"].estimate, 1 / 32)
        c_lower = 1 - (1 - TAIL / 2)**(1 / 32)
        x_upper = risk.bounds["I"].bound + c_lower
        x_tail = sum(comb(32, k) * x_upper**k * (1 - x_upper)**(32 - k)
                     for k in range(3))
        self.assertAlmostEqual(x_tail, TAIL / 2, places=13)

    def test_invariant_requires_evidence_and_no_observed_breach(self):
        plans, outcomes = fixture(32)
        design = replace(DESIGN, liquidity_invariants=(LiquidityInvariant("B", "synthetic proof"),))
        result = analyze(reduce_worlds(plans, outcomes, design))
        self.assertEqual(result["B"].bounds["I"].method, "mechanical")
        self.assertEqual(result["B"].bounds["I"].tail, 0)
        self.assertEqual(result["F"].bounds["I"].tail, TAIL)
        with self.assertRaisesRegex(ValueError, "invariant"):
            reduce_worlds(plans, (replace(outcomes[0], breach=True), *outcomes[1:]), design)


class PlanningAndDescription(unittest.TestCase):
    def test_zero_discordance_plan_reproduces_powers_of_two(self):
        plans, outcomes = fixture(32, alternate=False)
        design = replace(DESIGN, investor_support=Support(-.10, .10))
        sample = reduce_worlds(plans, outcomes, design)
        limited = plan_worlds(sample, max_worlds=65536)
        self.assertIsNone(limited.selected_worlds)
        plan = plan_worlds(sample, max_worlds=2**18)
        self.assertEqual(plan.selected_worlds, 131072)
        self.assertEqual([step.worlds for step in plan.steps], [2**p for p in range(5, 18)])
        self.assertAlmostEqual(plan.steps[-2].distances["B"]["I"], .00259, places=5)
        self.assertAlmostEqual(plan.steps[-1].distances["B"]["I"], .00183, places=5)
        self.assertAlmostEqual(plan.steps[0].distances["B"]["S"],
                               empirical_bernstein_radius(32, 0, Support(-1, 1)))
        self.assertGreater(plan.steps[-1].distances["B"]["I"],
                           plan.steps[-1].distances["B"]["S"])
        self.assertGreater(projected_liquidity_distance(LiquidityTable(30, 1, 1, 0), 131072),
                           plan.steps[-1].distances["B"]["I"])

    def test_planning_uses_twice_pilot_sample_stdev(self):
        plans, outcomes = fixture(32)
        sample = reduce_worlds(plans, outcomes, DESIGN)
        plan = plan_worlds(sample, max_worlds=32)
        expected = (2 * log(320) / 32)**.5 * .4 * (32 / 31)**.5 + 14 * log(320) / (3 * 31)
        self.assertAlmostEqual(plan.steps[0].distances["B"]["S"], expected)
        with self.assertRaisesRegex(ValueError, "32 development"):
            plan_worlds(reduce_worlds(*fixture(), DESIGN), max_worlds=32)

    def test_world_mcse_and_input_sensitivity_stay_distinct(self):
        plans, outcomes = fixture()
        sample = reduce_worlds(plans, outcomes, DESIGN)
        summary = describe(sample, "B", "S", bootstrap_seed=22,
                           vintages={"original": .01, "revised": .02},
                           recalibrations={"block-a": -.03},
                           structures={"alternative": -.05, "baseline": 0})
        self.assertEqual(summary.n, 2)
        self.assertAlmostEqual(summary.mean, 0)
        self.assertAlmostEqual(summary.monte_carlo_se, .2)
        self.assertEqual(summary.fraction_harmed, .5)
        self.assertAlmostEqual(summary.quantiles[.5], 0)
        self.assertEqual(summary.tail_rank_counts[.5], 1)
        self.assertAlmostEqual(summary.pointwise_intervals[.5].lower, -.2)
        self.assertAlmostEqual(summary.pointwise_intervals[.5].upper, .2)
        self.assertEqual(summary.vintage_means, (("original", .01), ("revised", .02)))
        self.assertEqual(summary.recalibrated_means, (("block-a", -.03),))
        self.assertEqual(summary.structure_means, (("alternative", -.05), ("baseline", 0)))
