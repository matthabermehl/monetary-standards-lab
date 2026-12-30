"""Synthetic checks for dating and transporting survey expectations."""

from dataclasses import asdict
from math import fsum, log1p
import unittest

from studies.fit.adaptive import beliefs
from studies.fit.continuity import survey as continuity
from studies.fit.formation import survey
from studies.fit.renewal.replay import forecast_parts


class SurveyTests(unittest.TestCase):
    def test_average_horizon_mapping_and_alternate_interpretations(self):
        # At full gain, powers of 1/2 from 1/2 through 1/256.
        weight = 255 / 2048
        self.assertAlmostEqual(survey.persistence(weight, gain=1.), .5)
        self.assertAlmostEqual(survey.persistence(weight, gain=.10, horizon=1), weight)
        self.assertAlmostEqual(survey.persistence(.5 ** 8, gain=1., terminal=True), .5)
        self.assertEqual(survey.persistence(0., gain=.10), 0.)
        self.assertEqual(survey.persistence(1., gain=.10), 1.)
        for weight in (-.01, 1.01, float("nan")):
            with self.assertRaises(ValueError):
                survey.persistence(weight, gain=.10)
        with self.assertRaises(ValueError):
            survey.persistence(.5, gain=.10, horizon=0)
        with self.assertRaises(ValueError):
            survey.persistence(.5, gain=1.1)

    def test_eight_step_response_matches_realized_forecast_feedback(self):
        old_fit = continuity.Fit(.10, .51, 2.1, .3, 1.)
        fit = survey._transport(old_fit, 50)
        anchor = -.02
        initial = survey.opening_belief(anchor, fit)
        experience = survey.update_belief(initial, anchor, .01, fit.gain)
        deviation = experience.learned - anchor
        simulated = []
        for _ in range(8):
            annual = beliefs.forecast(experience, 0., .04, 0.)
            simulated.append((annual - anchor) / deviation)
            quarter = (1 + annual) ** .25 - 1
            experience = survey.update_belief(experience, annual, quarter, fit.gain)
        self.assertAlmostEqual(simulated[0], fit.persistence)
        self.assertAlmostEqual(fsum(simulated) / 8, .49)
        self.assertGreater(simulated[0], simulated[-1])
        self.assertLess(fit.persistence, survey.persistence(.49, gain=1.))

    def test_runtime_uses_one_step_weight_and_preserves_pressure_attribution(self):
        response = .5 * fsum(.95 ** h for h in range(8)) / 8
        old_fit = continuity.Fit(.10, 1 - response, 2.1, .3, 1.)
        fit = survey._transport(old_fit, 50)
        self.assertAlmostEqual(asdict(fit)["credibility"], .5)
        self.assertEqual(fit.fixed_credibility, old_fit.credibility)
        for anchor in (.02, -.02):
            for fixed_weight, weight in ((False, .5), (True, response)):
                with self.subTest(anchor=anchor, fixed_weight=fixed_weight):
                    opening = survey.opening_belief(anchor, fit, fixed_weight=fixed_weight)
                    self.assertEqual(opening.experience, 0)
                    self.assertEqual(beliefs.forecast(opening, 0., .04, 0.), anchor)

                    first = survey.update_belief(opening, anchor, .01, fit.gain)
                    self.assertAlmostEqual(first.error, .04060401 - anchor)
                    base = anchor + weight * (.04060401 - anchor)
                    next_forecast = beliefs.forecast(first, .1, .04, .12)
                    self.assertAlmostEqual(next_forecast, base - .0032)
                    parts = forecast_parts(first, .1, .04, next_forecast)
                    self.assertAlmostEqual(fsum(parts[:3]), 25 * log1p(next_forecast))
                    second = survey.update_belief(first, next_forecast, -.01, fit.gain)
                    self.assertEqual(second.anchor, anchor)
                    self.assertEqual(second.credibility, opening.credibility)
                    self.assertEqual(second.experience, 2)
                    self.assertAlmostEqual(second.learned, .90 * .04060401 + .10 * -.03940399)
                    self.assertAlmostEqual(second.error, -.03940399 - next_forecast)

    def test_lag_shifts_the_cpi_input_without_relabeling_responses(self):
        series = (("2008-04-01", 2.),
                  ("2008-07-01", 99.),  # shock recorded at the end of Q2
                  ("2008-10-01", 9.),
                  ("2009-10-01", 4.),
                  ("2010-01-01", 5.))
        # Dated learning series is complete at quarterly frequency in replay.
        quarters = {day: (index / 4,) * 4 for index, (day, _) in enumerate(series[1:], 1)}
        regular = survey._samples(quarters, series, extra_lag=False)
        delayed = survey._samples(quarters, series, extra_lag=True)
        self.assertEqual([day for day, _ in regular], [day for day, _ in delayed])
        self.assertEqual(regular[0], ("2008-07-01", (99., quarters["2008-07-01"])))
        self.assertEqual(delayed[0], ("2008-07-01", (2., quarters["2008-07-01"])))
        self.assertEqual(delayed[1], ("2008-10-01", (99., quarters["2008-10-01"])))

    def test_crisis_omission_does_not_remove_cpi_experience(self):
        series = (("2008-04-01", 2.), ("2008-07-01", 99.), ("2008-10-01", 9.),
                  ("2009-01-01", 8.), ("2009-04-01", 7.), ("2009-07-01", 6.),
                  ("2009-10-01", 4.), ("2010-01-01", 5.))
        shares = {day: (.25,) * 4 for day, _ in series[1:]}
        delayed = survey._samples(shares, series, extra_lag=True)
        self.assertEqual(survey._scores(delayed, omit_crisis=True), [(4., (.25,) * 4)])
        self.assertEqual(len(survey._scores(delayed, omit_crisis=False)), 7)


if __name__ == "__main__":
    unittest.main()
