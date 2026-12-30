"""Check variance partitions and the complete-path rule on synthetic paths."""
from dataclasses import replace
from math import prod
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import Shock
from . import model, replay, volatility
from .test_model import setup


class Volatility(TestCase):
    def test_common_path_separates_variation_from_world_offsets(self):
        shared = volatility.decompose([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(shared["common_fraction"], 1.)
        opposite = volatility.decompose([[1, 2, 3], [3, 2, 1]])
        self.assertEqual(opposite["common_fraction"], 0.)
        self.assertEqual(opposite["residual_variance"], 1.)
        self.assertIsNone(volatility.decompose([[1, 1], [2, 2]])["common_fraction"])

    def test_smoothing_holds_endpoints_and_calendar(self):
        _, supply, _, _ = setup(3)
        data = tuple(replace(row, hours=h, growth=g) for row, h, g in
                     zip(supply, (1., .98, 1.05, 1.03), (.4, .01, -.05, .02), strict=True))
        path = volatility.smooth(data, hours=True, efficiency=True)
        self.assertEqual(path[0], data[0])
        self.assertAlmostEqual(path[-1].hours, data[-1].hours)
        self.assertAlmostEqual(prod(1+q.growth for q in path[1:]), 1.01*.95*1.02)
        self.assertAlmostEqual(path[1].hours**3, 1.03)
        self.assertEqual([q.workers for q in path], [q.workers for q in data])

    def test_growth_covariances_and_partial_replay(self):
        p, labour, plan, oil = setup()
        tape = (Shock(),)*67
        case = replay.Case(p, labour, plan, oil)
        path = model.simulate("F", tape, p, labour, plan, oil)
        record = volatility.household_path(path, labour)
        for i, previous in enumerate(path.rows[:-1]):
            scale = (1+p.conversion_growth)**.5
            change = (1+labour[i+1].growth) * (labour[i+1].hours/labour[i].hours) - 1
            component = 100*scale*change*(.84*previous.low+.88*previous.high)/previous.purchases
            self.assertAlmostEqual(component, record["indexed_hours"][i]+record["indexed_efficiency"][i])
        result = volatility.statistics([record])
        self.assertAlmostEqual(result["C"]["mean_variance"],
                               result["low_covariance"] + result["high_covariance"])
        with patch.object(replay, "tapes", return_value={1: tape, 2: tape}), \
                patch.object(model, "simulate", side_effect=[path, replace(path, failure="loss")]):
            self.assertEqual(volatility.trace(case, "uniform"), dict(failures={2: "loss"}, completed=1))
