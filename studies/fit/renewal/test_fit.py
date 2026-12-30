"""The search uses fiat and the calibration slice only."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.fit import KEYS
from . import fit
from .test_model import configuration


class Search(TestCase):
    def test_search_and_recheck_are_separate_fiat_batches(self):
        _, supply, design, signals = configuration(67)
        basis = dict(training=dict.fromkeys(KEYS, 0.),
                     renewal=dict(measurement=dict(conversion_growth=.0031199)))
        params = dict(drift=.001, technology_sd=.005, demand_sd=.002, cost_sd=.005)

        def calibration(structures, targets, candidate, draws, **kwargs):
            self.assertEqual(structures[0].parameters, fit.prior.BOUNDS)
            self.assertEqual(draws.search, tuple(range(101001, 101033)))
            self.assertEqual(draws.replay, tuple(range(101033, 101065)))
            for seed in (*draws.search, draws.search[1]):
                self.assertEqual(candidate("uniform", params, seed), {})
            self.assertEqual(sim.call_count, 32)
            self.assertEqual(candidate("uniform", params, draws.replay[0]), {})
            return "report"

        with patch.object(fit.model, "simulate", return_value=SimpleNamespace(failure="loss")) as sim, \
             patch.object(fit, "calibrate", side_effect=calibration), \
             patch.object(fit.prior, "summarize", side_effect=lambda *a: a):
            _, _, count, failures = fit.search("uniform", SimpleNamespace(map=map), basis,
                                               supply, design, signals, .5, 3)
        self.assertEqual(count, 64)
        self.assertEqual([row["world"] for row in failures], list(range(101001, 101065)))
        for call in sim.call_args_list:
            arm, tape, p, labour, policy, oil = call.args
            self.assertEqual(arm, "F")
            self.assertEqual((len(tape), len(labour), len(oil)), (67, 68, 67))
            self.assertEqual(p.conversion_growth, .0031199)
            self.assertEqual(policy, design)

    def test_refuse_longer_calendar_before_search(self):
        _, labour, policy, oil = configuration(68)
        for supply, signals in ((labour, oil[:-1]), (labour[:-1], oil)):
            with self.assertRaisesRegex(ValueError, "calendar"):
                fit.search("downturn", None, {}, supply, policy, signals, .5, 1)
