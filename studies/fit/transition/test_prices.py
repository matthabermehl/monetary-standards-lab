from dataclasses import replace
from math import log
from statistics import fmean
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.adaptive.attribution import price_steps as raw_steps
from studies.fit.continuity.production import plan
from studies.fit.growing.model import LOTS, WAGE_SHARE, innovations
from studies.fit.continuity.model import simulate
from studies.fit.continuity.test_model import setup

from .prices import (
    DATES, TRAINING, Projection, Signals, adjustment, overlap, price_attribution,
    price_steps, signals,
)


class SignalsTest(TestCase):
    def test_steady_production_locus_and_extra_stock(self):
        # At steady sales/output of 800, capacity 1000 and stock 1200,
        # full operation of the existing plan reproduces those 800 lots.
        prior = SimpleNamespace(sales=(800, 0), inventory=(1200, 900), active=(True, False))
        self.assertEqual(plan((1000., 0.), 1., prior, (1000, 0), 0,
                              phase_inventory=True), (800, 0))
        old = SimpleNamespace(produced=800, potential=1000)
        x = signals(old, prior)
        self.assertAlmostEqual(x.slack, -.2)
        self.assertAlmostEqual(x.excess, 1.)
        self.assertAlmostEqual(adjustment(x).apply(1.), .992)
        self.assertAlmostEqual(adjustment(x, "structural").apply(1.), .995)
        self.assertAlmostEqual(adjustment(x, "slack_only").apply(1.), .995)
        self.assertAlmostEqual(adjustment(x, "inventory_only").apply(1.), .997)
        extra = signals(old, SimpleNamespace(inventory=(1350, 900), active=prior.active))
        self.assertAlmostEqual(adjustment(extra, "structural").inventory, -.00045)
        normal = Signals(0., .15)
        self.assertEqual(adjustment(normal, "structural"), adjustment(normal))

    def test_orthogonal_projection_has_no_forward_information(self):
        projection = Projection()
        # Prior observations at t=2 are just the first signal. This quote's
        # large inventory shock must not affect its own projection.
        self.assertEqual(projection.advance(1, Signals(-.25, .5)), 5.)
        self.assertEqual(projection.advance(2, Signals(-.25, 1.5)), 2.)
        for t in range(3, 68):
            self.assertEqual(projection.advance(t, Signals(0., 100.)), 4.)
        self.assertEqual(projection.advance(68, Signals(-.25, 400.)), 4.)
        self.assertEqual(projection.advance(72, Signals(-.25, 800.)), 4.)
        self.assertAlmostEqual(adjustment(Signals(-.25, 1.15), "orthogonal",
                                          slope=4.).inventory, -.00045)
        with self.assertRaises(ValueError):
            projection.advance(72, Signals(-.25, 1.))

    def test_zero_variation_uses_structural_fallback(self):
        projection = Projection()
        self.assertEqual(projection.advance(1, Signals(0., .8)), 5.)
        self.assertEqual(projection.advance(2, Signals(0., -.1)), 5.)


class AttributionTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, cls.labour, cls.design, cls.oil = setup(90)
        shocks = tuple(innovations(42, 90, study=2))
        cls.history = simulate("F", shocks, cls.p, cls.labour, cls.design, cls.oil)

    def test_raw_matches_existing_attribution(self):
        self.assertIsNone(self.history.failure)
        for t in (1, 67, 72, 90):
            expected = raw_steps(self.history, self.p, self.labour, t)
            for actual, reference in zip(price_steps(self.history, self.p, self.labour, t),
                                         expected, strict=True):
                self.assertEqual(actual, reference)

    def test_custom_attribution_closes_and_keeps_inventory_in_the_right_term(self):
        t = 72
        old, q = self.history.rows[t-1:t+1]
        before, now = self.history.states[t-1:t+1]
        a, b = self.labour[t-1:t+1]
        h = 1 + self.p.conversion_growth
        expected = h * (1 + now.expected)**.25
        wage_base = .70*old.wage + .30*old.quote*WAGE_SHARE*(old.potential/(LOTS*a.hours))
        capacity_term = .025*(old.produced/old.potential-1)
        # Slack-only quote, computed independently from the original equation.
        wage = round(wage_base*(expected + b.growth + .60*q.productivity_shock + capacity_term))
        cost = wage / (WAGE_SHARE * (q.potential/(LOTS*b.hours)))
        quote = round(old.quote*expected*(1-self.p.repricing) + self.p.repricing*cost)
        altered = replace(self.history, rows=self.history.rows[:t] + (replace(q, quote=quote, wage=wage),)
                          + self.history.rows[t+1:])
        applied = adjustment(signals(old, before), "slack_only")
        step = price_steps(altered, self.p, self.labour, t, signal=applied)
        self.assertEqual(step[3], 0.)
        self.assertLess(abs(step[-1]), .002)
        self.assertGreater(abs(raw_steps(altered, self.p, self.labour, t)[-1]), .002)

        trace = [None] + [adjustment(signals(self.history.rows[t-1], self.history.states[t-1]),
                                     "structural")
                          for t in range(1, len(self.history.rows))]
        trace[t] = applied
        observed = SimpleNamespace(rows=altered.rows, states=altered.states,
                                   details=tuple(SimpleNamespace(wage_signal=x) for x in trace))
        terms = price_attribution(observed, self.p, self.labour, trace)
        report = overlap(observed, self.p, self.labour)
        self.assertEqual({k: report[k] for k in terms}, terms)
        expected_change = fmean(100*log(observed.rows[t].price / observed.rows[t-4].price) for t in DATES)
        self.assertAlmostEqual(sum(terms.values()), expected_change, places=10)

    def test_overlap_uses_prescribed_windows_and_does_not_require_future_rows(self):
        result = overlap(self.history, self.p, self.labour)
        self.assertEqual(result["price_overlap_training_quarters"], len(TRAINING))
        self.assertEqual(result["price_overlap_development_quarters"], len(DATES))
        trained = replace(self.history, rows=self.history.rows[:68], states=self.history.states[:68])
        training_result = overlap(trained, self.p, self.labour[:68])
        self.assertEqual(training_result, {k: v for k, v in result.items()
                                          if k.startswith("price_overlap_training_")})
        for window in ("training", "development"):
            for unit in ("wage_factor_pp", "price_log_pp"):
                prefix = f"price_overlap_{window}_{unit}_"
                self.assertAlmostEqual(result[prefix+"raw"] - result[prefix+"structural"],
                                       result[prefix+"structure_shared_inventory"])
        expected = fmean(100*log(self.history.rows[t].price / self.history.rows[t-4].price)
                         for t in DATES)
        self.assertAlmostEqual(sum(v for k, v in result.items() if k.startswith("CPI_log_")),
                               expected, places=10)
