from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace
import unittest

from studies.fit.growing.model import _rates
from studies.fit.adaptive.beliefs import initial
from . import regimes as r


class RuleTest(unittest.TestCase):
    def test_no_future_news_or_contract_reset(self):
        schedule = r.Schedule(((1, 200), (72, 300), (80, 200)))
        b = replace(initial(.02), learned=.009, experience=22, credibility=.42)
        self.assertEqual(schedule.before(71, b), b)
        self.assertEqual(schedule.before(72, b), replace(b, anchor=.03))
        self.assertEqual(schedule.before(80, schedule.before(72, b)), b)
        self.assertEqual(schedule.rule(72).inflation_target, Fraction(3, 100))
        for invalid in ((), ((1, 200), (1, 300)), ((0, 200),), ((1, True),)):
            with self.assertRaises(ValueError):
                r.Schedule(invalid)

    def test_decisions_use_new_target_with_inherited_rate(self):
        prev = SimpleNamespace(annual_rate=.03, period=20, produced=5, potential=5)
        self.assertAlmostEqual(_rates("F", prev, .02), .03)
        self.assertAlmostEqual(r.Schedule().decision(21, prev, .02), _rates("F", prev, .02))
        self.assertAlmostEqual(r.Schedule(((1, 300),)).decision(21, prev, .02), .02875)

    def test_experience_can_raise_or_lower_trust(self):
        start = replace(initial(.02), learned=.04, credibility=.5)
        better = r.update_weight(start, .02)
        worse = r.update_weight(start, .04)
        self.assertGreater(better, .5)
        self.assertLess(worse, .5)
        self.assertAlmostEqual(better+worse, 1)
        self.assertAlmostEqual(r.update_weight(start, .03), .5)
        self.assertEqual(r.update_weight(replace(start, learned=.02), .08), .5)
        with self.assertRaises(ValueError):
            r.update_weight(start, float("nan"))

    def test_unfloored_decision_and_reversal_in_the_fiat_engine(self):
        from unittest.mock import patch
        from studies.fit.fiscal.test_model import experiment

        def run(schedule):
            with patch.object(r.model, "run", r.Extension(schedule).run):
                result = experiment(8)
            self.assertIsNone(result.failure)
            return result

        fixed = run(r.Schedule())
        self.assertEqual(fixed, experiment(8))
        pulse = run(r.Schedule(((1, 200), (4, 300), (6, 200))))
        self.assertEqual(fixed.states[:4], pulse.states[:4])
        self.assertEqual(fixed.rows[:4], pulse.rows[:4])
        self.assertGreater(pulse.rows[4].annual_rate, 0.)
        self.assertAlmostEqual(pulse.rows[4].annual_rate-fixed.rows[4].annual_rate, -.00125)
        self.assertAlmostEqual(pulse.states[4].expected-fixed.states[4].expected,
                               .01 * fixed.states[3].belief.credibility)
        self.assertEqual(pulse.states[6].belief.anchor, .02)
        self.assertNotEqual(pulse.states[6].belief.learned, fixed.states[6].belief.learned)
        adaptive = run(r.Schedule(learn=True))
        self.assertNotEqual(adaptive.states[-1].belief.credibility, fixed.states[-1].belief.credibility)
        self.assertNotEqual(adaptive.rows[-1].price, fixed.rows[-1].price)
