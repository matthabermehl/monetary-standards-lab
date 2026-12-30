"""Synthetic expectations checks; no historical outcomes or regime labels."""
from dataclasses import FrozenInstanceError
from math import nan
import inspect
import unittest

from studies.fit.adaptive.beliefs import initial, forecast, update


def quarterly(annual):
    return (1 + annual) ** .25 - 1


class BeliefTests(unittest.TestCase):
    def path(self, anchor, news):
        belief = initial(anchor)
        forecasts = []
        for annual in news:
            predicted = forecast(belief, 0., .05, 999.)
            forecasts.append(predicted)
            belief = update(belief, predicted, quarterly(annual))
        return belief, forecasts

    def test_initial_has_no_observations_and_is_immutable(self):
        for anchor in (.02, -.02, 0.):
            belief = initial(anchor)
            self.assertEqual(belief.experience, 0)
            self.assertEqual(forecast(belief, 0., .05, nan), anchor)
            with self.assertRaises(FrozenInstanceError):
                belief.experience = 1

    def test_one_realization_is_not_padded_with_the_prior(self):
        old = initial(.02)
        new = update(old, .02, quarterly(.10))
        self.assertEqual(old.experience, 0)
        self.assertEqual(new.experience, 1)
        self.assertAlmostEqual(new.learned, .10)
        self.assertAlmostEqual(new.error, .08)
        self.assertLess(new.credibility, old.credibility)

    def test_chronic_news_releases_both_initial_priors(self):
        for anchor, news in ((.02, -.04), (-.02, .08)):
            belief, predictions = self.path(anchor, [news] * 80)
            self.assertLess(abs(predictions[-1] - news), .01)
            self.assertLess(belief.credibility, .1)
            self.assertAlmostEqual(belief.learned, news)
            self.assertEqual(belief.experience, 80)

    def test_transitory_shock_and_anchor_consistent_recovery(self):
        stable, _ = self.path(.02, [.02] * 12)
        shocked = update(stable, forecast(stable, 0., 0., 0.), quarterly(.30))
        self.assertLess(shocked.credibility, stable.credibility)
        self.assertLess(forecast(shocked, 0., 0., 0.), .12)
        belief = shocked
        for _ in range(60):
            belief = update(belief, forecast(belief, 0., 0., 0.), quarterly(.02))
        self.assertAlmostEqual(forecast(belief, 0., 0., 0.), .02, places=7)
        self.assertGreater(belief.credibility, shocked.credibility)

    def test_actual_recency_and_forecast_error_change_state(self):
        old = update(initial(.02), .02, quarterly(.04))
        precise = update(old, .08, quarterly(.08))
        surprised = update(old, -.02, quarterly(.08))
        self.assertAlmostEqual(precise.learned, .65 * .04 + .35 * .08)
        self.assertAlmostEqual(precise.error, 0.)
        self.assertAlmostEqual(surprised.error, .10)
        self.assertLess(surprised.credibility, precise.credibility)
        self.assertEqual(surprised.learned, precise.learned)

    def test_common_prior_and_common_observations_are_identical(self):
        common = [self.path(.02, [.01, .04, -.02, .02] * 5) for _ in range(3)]
        self.assertEqual(common[0], common[1])
        self.assertEqual(common[1], common[2])

    def test_pressure_feedback_remains_and_current_signal_is_unused(self):
        belief = initial(.02)
        base = forecast(belief, 0., .05, nan)
        self.assertAlmostEqual(forecast(belief, 1., .05, nan), base - .04)
        self.assertEqual(forecast(belief, 1., .05, -.9),
                         forecast(belief, 1., .05, 4.))

    def test_static_control_is_exact_inherited_expression(self):
        belief, _ = self.path(-.02, [.08] * 10)
        for pressure, scarcity, inflation in ((0., .05, .02), (3., .7, -.4), (-2., .2, .5)):
            self.assertEqual(forecast(belief, pressure, scarcity, inflation, adaptive=False),
                             .2 * inflation + .8 * (belief.anchor - scarcity * pressure))

    def test_no_regime_argument_or_mutation(self):
        self.assertEqual(tuple(inspect.signature(initial).parameters), ('anchor',))
        self.assertEqual(tuple(inspect.signature(update).parameters), ('belief', 'predicted', 'realized'))
        self.assertEqual(tuple(inspect.signature(forecast).parameters),
                         ('belief', 'pressure', 'scarcity', 'inflation', 'adaptive'))
        left = initial(.02)
        right = initial(.02)
        self.assertEqual(left, right)
        update(left, .02, .01)
        self.assertEqual(left, right)

    def test_adaptive_bounds_and_invalid_observations(self):
        belief = initial(.02)
        for pressure in (-1e20, 1e20):
            predicted = forecast(belief, pressure, 1., 0.)
            self.assertGreater(1 + predicted, 0.)
            self.assertLessEqual(predicted, 1.)
        for bad in (-1., -2., nan, float('inf')):
            with self.assertRaises(ValueError):
                update(belief, .02, bad)
        with self.assertRaises(ValueError):
            initial(nan)
        with self.assertRaises(ValueError):
            forecast(belief, nan, .05, 0.)
        with self.assertRaises(ValueError):
            update(belief, nan, .01)


if __name__ == '__main__':
    unittest.main()
