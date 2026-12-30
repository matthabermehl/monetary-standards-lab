"""Supplier closures, cash cuts and the one-time alternative at the split."""
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import innovations
from . import model, replay, routing
from .test_model import setup


class SupplierTests(TestCase):
    def test_alternatives_preserve_relative_weights_and_keep_sole_route(self):
        matrix = ((0, 3, 5), (0, 2, 0), (7, 1, 2))
        live = (True, False, True)
        self.assertEqual(model.surviving_links(matrix, live), ((0, 0, 5), (0, 2, 0), (7, 0, 2)))
        self.assertEqual(model.surviving_links(matrix, (True,)*3), matrix)

    def test_cut_applies_before_rationing_and_own_lots_survive(self):
        # 12 approved, including 3 internal. Cut external from 9 to 6,
        # leaving 2 orders to a live seller and 4 to a closed one.
        matrix = ((1, 1, 2), (1, 0, 0), (1, 0, 0))
        state = SimpleNamespace(decisions=tuple(SimpleNamespace(requested=x) for x in (13, 0, 0)),
                                active=(True, True, False), limited=(1, 0, 0), denied=(3, 0, 0),
                                investment=(4, 0, 0), unfilled=(5, 0, 0),
                                shipments=((3, 1, 0), (0,)*3, (0,)*3))
        self.assertEqual(routing.missed(state, matrix),
                         dict(requested=13, limited=1, denied=3, delivered=4, unfilled=5,
                              inactive_construction=4, live=1, other_inactive=0))
        state.shipments = ((3, 0, 1), (0,)*3, (0,)*3)
        with self.assertRaisesRegex(ArithmeticError, "inconsistent"):
            routing.missed(state, matrix)

    def test_earlier_settlements_survive_redirection(self):
        p, labour, plan, oil = setup(16)
        plan = replace(plan, activity=(replace(plan.activity[0], cash_to_revenue=.025),)
                       + plan.activity[1:])
        tape = innovations(1, 16)
        original = model.compare(tape, p, labour, plan, oil)
        changed = model.compare(tape, p, labour, replace(plan, redirect_at_split=True), oil)
        for arm, run in changed.items():
            baseline = original[arm]
            self.assertEqual(run.prefix, baseline.prefix)
            self.assertEqual(run.rows[0], baseline.rows[0])
            self.assertEqual(run.states[0], baseline.states[0])
            self.assertIsNone(run.failure)
            self.assertGreater(sum(sum(s.unfilled) for s in baseline.states), 0)
            self.assertEqual(sum(sum(s.unfilled) for s in run.states), 0)
            self.assertNotEqual(run.states[-1].shipments, baseline.states[-1].shipments)
        self.assertEqual(changed["B"], changed["K"])

    def test_trace_withholds_incomplete_histories(self):
        p, labour, plan, oil = setup(90)
        case = replay.Case(p, labour, plan, oil)
        runs = case.run(innovations(1, 90))
        failed = replace(runs["B"], failure="synthetic failure")
        with patch.object(replay, "DEVELOPMENT_WORLDS", (1, 2)), \
             patch.object(replay.Case, "run", side_effect=[runs, dict(runs, B=failed, K=failed)]):
            _, _, result = routing.trace(("uniform", "formation", case))
        self.assertIsNone(result["totals"]["B"])
        self.assertEqual(set(result["outcomes"]), {"F"})
        self.assertEqual(len(result["failures"]), 2)
        self.assertEqual(result["totals"]["F"]["delivered"],
                         2 * sum(row.investment for row in runs["F"].rows[72:]))
