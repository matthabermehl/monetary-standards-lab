"""Post-selection shocks cannot change the drift or narrow the denominator."""
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import innovations
from studies.fit.labour.metrics import trajectory
from . import sensitivity
from .test_model import setup


class Sensitivity(TestCase):
    def test_restores_shocks_only(self):
        values = dict(drift=.001, technology_sd=0., demand_sd=0., cost_sd=0.)
        old = dict(drift=-.002, technology_sd=.001, demand_sd=.002, cost_sd=.003)
        self.assertEqual(sensitivity.restore(values, old), dict(old, drift=.001))
        self.assertEqual(old["drift"], -.002)
        self.assertEqual(values["cost_sd"], 0.)

    def test_paired_statistics_require_matching_worlds(self):
        def row(x):
            return dict.fromkeys(sensitivity.FIELDS, x)
        base = {arm: {1: row(3), 2: row(5)} for arm in "FBK"}
        change = dict(base, F={1: row(2), 2: row(3)}, B={1: row(7)})
        diff = sensitivity.contrasts(change, base, 2)
        self.assertIsNone(diff["B"])
        self.assertEqual(diff["F"]["opening_growth"]["mean"], -1.5)
        change["B"][3] = row(2)
        with self.assertRaisesRegex(ValueError, "world"):
            sensitivity.contrasts(change, base, 2)

    def test_counts_distinct_output_histories_by_arm(self):
        case = sensitivity.replay.Case(*setup(90))
        actual = trajectory(case.run(innovations(1, 90))["F"].rows)
        with patch.object(sensitivity.replay, "DEVELOPMENT_WORLDS", [1, 2]):
            _, _, summary, _, log = sensitivity.evaluate(("uniform", "continuity", case, actual))
        self.assertEqual(len(log), 6)
        self.assertEqual(summary["F"]["distinct_gdp_paths"], 2)
        self.assertEqual(summary["B"], summary["K"])
