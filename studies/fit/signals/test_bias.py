"""Synthetic identity checks for the retrospective structural diagnosis."""
import unittest
from types import SimpleNamespace

from studies.fit.signals import bias
from studies.fit.public.volume import Breakdown


class BiasTest(unittest.TestCase):
    def test_additive_chain(self):
        # Two quarterly gains of 10%, then two flat quarters.
        zero = Breakdown(*([0.] * 11))
        rows = [SimpleNamespace(output=y, contribution=zero._replace(exports=x))
                for y, x in [(100, 0), (110, .1), (121, .1), (121, 0), (121, 0)]]
        self.assertAlmostEqual(bias.contributions(rows)["exports"], 21)
        rows[2].contribution = zero._replace(exports=-.1)
        with self.assertRaisesRegex(ValueError, "quarterly"):
            bias.contributions(rows)

    def test_two_orders_and_later_base_revision(self):
        # Swap the numerator first (+20), or after changing the base (+16).
        path, actual = [1., 1.2], [1.25, 1.]
        row = bias.bridge(path, actual, 1.1)
        self.assertAlmostEqual(row["target"], 18.)
        self.assertAlmostEqual(row["base_forecast"], 10.)
        self.assertAlmostEqual(row["base_update"], 12.)
        self.assertAlmostEqual(row["error"], 40.)

    def test_vintage_rebase_and_world_denominators(self):
        from unittest.mock import patch
        # Rebased first and revised releases share identical growth.
        q = 72
        keys = (*bias.accounts.REAL, "IP")
        panels = {q: {q-1: {"Y": 10}, q: {"Y": 10}}}
        for v, scale in ((q+4, 100), (90, 300)):
            panels[v] = {i: dict.fromkeys(keys, scale*x)
                         for i, x in enumerate((1., 1., 1., 1., 1., 1.2), q-1)}
        observed = {"2015Q1": dict.fromkeys(keys, 20.)}
        outcomes = dict(first=observed, revised=observed, dates={"2015Q1": "2016-05-31"})
        forecast = dict(target="2016Q1", structural={"baseline": {"Y": 12.5}})
        rows = [dict(world=w, path=[x, x, x, x, 1.5], weights=dict.fromkeys(keys[1:], 0.),
                     parts=dict(exports=g, imported_goods=1., imports=-1.),
                     population=[1], market_hours=[2], public_hours=[3])
                for w, x, g in ((1, 1., 50.), (2, 2., -25.))]
        with patch.object(bias, "WORLDS", (1, 2)):
            result = bias.diagnose(q, rows, panels, forecast, outcomes)
            for name in ("first", "revised"):
                self.assertAlmostEqual(result[name]["bridge"]["error"], -7.5)
                self.assertAlmostEqual(result[name]["proxy"]["unmatched"], 20.)
            self.assertAlmostEqual(sum(result["model_steps"]), 12.5)
            with self.assertRaisesRegex(ValueError, "incomplete replay"):
                bias.diagnose(q, rows[:1]*2, panels, forecast, outcomes)
            outcomes["dates"]["2015Q1"] = "2016-06-01"
            with self.assertRaisesRegex(ValueError, "date"):
                bias.diagnose(q, rows, panels, forecast, outcomes)
