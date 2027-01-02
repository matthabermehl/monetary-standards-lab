"""Post hoc bid checks, independent of historical outcomes."""
from dataclasses import replace
from fractions import Fraction
import unittest

from studies.fit.fiscal import external, model
from . import bids


class BidTest(unittest.TestCase):
    def test_only_bid_changes(self):
        state = external.State(900, 101)
        for bp, expected in ((140, 0), (150, 0), (175, 25), (200, 50),
                             (225, 75), (250, 101), (260, 101)):
            kwargs = dict(rate=Fraction(bp, 10000), outside_rate=.02,
                          adjustment_bps=0, mode="stock")
            plan = external.prepare(state, **kwargs)
            self.assertEqual(bids.prepare("original", state, **kwargs), plan)
            self.assertEqual(bids.prepare("spread", state, **kwargs), replace(plan, bid=expected))
            self.assertEqual(bids.prepare("regional", state, **kwargs),
                             replace(plan, bid=101 if bp >= 150 else 0))

    def test_post_transfer_balance_and_funding(self):
        state = external.State(1000, 0)
        plan = bids.prepare("spread", state, rate=.02, outside_rate=.02, mode="stock")
        self.assertEqual((plan.target_bps, plan.transferred, plan.state.investor, plan.bid),
                         (1000, 25, 25, 12))
        with self.assertRaisesRegex(ValueError, "exceeds aggregate"):
            external.settle(plan.state, issued=13, bid=plan.bid)

    def test_restore_on_interruption(self):
        original = external.prepare
        with self.assertRaisesRegex(RuntimeError, "interrupt"):
            with bids.variant("regional"):
                self.assertIsNot(model.external, external)
                self.assertIs(external.prepare, original)
                raise RuntimeError("interrupt")
        self.assertIs(model.external, external)

    def test_unfinished_group_suppresses_full_score(self):
        grid = {"a": {"means": {"Y": -1}}, "b": {"means": None}}
        actual = {"a": {"Y": 1}, "b": {"Y": 2}}
        self.assertEqual(bids.score(grid, actual, "Y"),
                         dict(count=1, mae=None, direction=None))
        grid["b"]["means"] = {"Y": 3}
        self.assertEqual(bids.score(grid, actual, "Y"),
                         dict(count=2, mae=1.5, direction=1))

    def test_issue_boundary(self):
        from unittest.mock import patch

        def step(self, *, t):
            return model.external.prepare(external.State(900, 100), rate=.02,
                                          outside_rate=.02, mode="stock").bid

        extension = bids.Experiment({}, 75, "spread")
        with patch.object(bids.published.Extension, "step", step):
            self.assertEqual([extension.step(t=t) for t in (74, 75, 79)], [100, 50, 50])
        self.assertIs(model.external, external)
