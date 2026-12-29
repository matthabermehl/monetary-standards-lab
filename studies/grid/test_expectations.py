"""Focused fixtures for the timing, pairing and failure handling."""
from dataclasses import dataclass
import math
import os
import unittest

from studies.grid import expectations as grid


@dataclass(frozen=True)
class Row:
    price: float
    consumption: float = 100.
    output: float = 100.


class ExpectationsTest(unittest.TestCase):
    def test_cases_are_unique_paired_and_cover_controls(self):
        cases = list(grid.cases())
        self.assertEqual(len(cases), len({tuple(sorted(case.items())) for case in cases}))
        for law in ("uniform", "downturn"):
            same_law = [case for case in cases if case["law"] == law]
            self.assertEqual({case["opening_fixed"] for case in same_law}, {-.04, -.03, -.02, -.01, 0, .02})
            self.assertEqual({case["learning"] for case in same_law},
                             {"persistent", "fading", "fixed", "partial", "adaptive", "adaptive_damped"})
            self.assertEqual({case["household_feedback"] for case in same_law}, {0, 1})
            self.assertEqual({case["scarcity"] for case in same_law}, {0., .22})
            self.assertEqual({case["worlds"] for case in same_law}, {32})

    def test_opening_prior_does_not_change_policy_cpi(self):
        rows = [Row(100.)]
        for belief in (-.02, 0., .02):
            for learning in ("persistent", "fixed", "fading", "partial"):
                policy_cpi, anchor = grid._inputs(rows, belief, learning)
                self.assertAlmostEqual(policy_cpi, .02)
                self.assertAlmostEqual(.2 * policy_cpi + .8 * anchor, belief)

    def test_learning_reads_only_observed_prices_and_different_weights(self):
        rows = [Row(value) for value in (100., 102., 104., 106., 108.)]
        for learning, expected in (
            ("persistent", .8 * -.02 + .2 * .08),
            ("fading", .8 * 0. + .2 * .08),
            ("fixed", -.02),
            ("partial", .5 * -.02 + .5 * .08),
        ):
            policy_cpi, anchor = grid._inputs(rows, -.02, learning)
            self.assertAlmostEqual(policy_cpi, .08)
            self.assertAlmostEqual(.2 * policy_cpi + .8 * anchor, expected)

    def test_adaptive_pilots_hold_for_four_quarters_then_use_lagged_belief(self):
        rows = [Row(value) for value in (100., 102., 104., 106., 108.)]
        for learning, damping in (("adaptive", 1.), ("adaptive_damped", .75)):
            for count in range(1, 5):
                policy_cpi, anchor = grid._inputs(rows[:count], -.02, learning, -.02)
                self.assertAlmostEqual(policy_cpi, rows[count - 1].price / 100 * 1.02 ** ((5 - count) / 4) - 1)
                self.assertAlmostEqual(.2 * policy_cpi + .8 * anchor, -.02)
            policy_cpi, anchor = grid._inputs(rows, -.02, learning, -.02)
            fifth = .8 * damping * -.02 + .2 * .08
            self.assertAlmostEqual(.2 * policy_cpi + .8 * anchor, fifth)
            policy_cpi, anchor = grid._inputs(rows + [Row(110.)], -.02, learning, fifth)
            self.assertAlmostEqual(.2 * policy_cpi + .8 * anchor, .8 * damping * fifth + .2 * (110 / 102 - 1))

    def test_blocks_horizon_on_failure_and_keeps_prefix(self):
        successful = grid._History(tuple(Row(100. + quarter) for quarter in range(41)))
        partial = grid._History(successful.rows[:20], {"quarter": 20, "kind": "anchor_bound"})
        paths = [dict(F=successful, B=partial, K=partial)]
        result = grid._summarize(paths, [48101])
        self.assertEqual(result["complete_pairs_y1"], 1)
        self.assertAlmostEqual(result["b_inflation_y1"], 4.)
        self.assertEqual(result["complete_pairs_y5"], 0)
        self.assertEqual(result["b_inflation_y5"], "unavailable")
        self.assertEqual(result["b_minus_f_inflation_y10"], "unavailable")
        self.assertEqual(result["bound_failures"], 1)
        self.assertIn('"world":48101', result["failure_histories"])
        self.assertIn('"price":119.0', result["failure_histories"])

    @unittest.skipUnless(os.environ.get("GROWTH_SOURCE"), "set GROWTH_SOURCE for the 2eba473 fixture")
    def test_common_model_reference_and_direction(self):
        model, report = grid._source(os.environ["GROWTH_SOURCE"])
        params = model.Parameters(**report["specifications"]["uniform"]["parameters"])
        tape = (model.Shock(),) * 5
        for arm in ("F", "B", "K"):
            history = grid._simulate(model, arm, params, tape, .02, "persistent")
            self.assertIsNone(history.failure)
            self.assertEqual(history.rows, model.simulate(arm, tape, params).rows)
        params = model.Parameters(scarcity_response=0.)
        high = grid._simulate(model, "B", params, tape, .02, "persistent")
        low = grid._simulate(model, "B", params, tape, -.02, "persistent")
        self.assertLess(low.rows[1].price, high.rows[1].price)
        self.assertLess(low.rows[1].consumption, high.rows[1].consumption)
        self.assertEqual(low, grid._simulate(model, "K", params, tape, -.02, "persistent"))
        self.assertTrue(math.isfinite(low.rows[-1].output))

    @unittest.skipUnless(os.environ.get("GROWTH_SOURCE"), "set GROWTH_SOURCE for the 2eba473 fixture")
    def test_source_bound_stops_before_infeasible_decision(self):
        model, _ = grid._source(os.environ["GROWTH_SOURCE"])
        result = grid._simulate(model, "B", model.Parameters(), (model.Shock(),), -.04, "persistent")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.failure["kind"], "anchor_bound")
        self.assertAlmostEqual(result.failure["anchor"], -.055)
