"""Synthetic project intentions; no historical fit or external data."""
from dataclasses import FrozenInstanceError
from math import exp
from unittest import TestCase

from .projects import Cohort, plan


class ProjectTests(TestCase):
    def decision(self, period=1, pending=(), proposed=100, confidence=0.,
                 sensitivity=1., impulse=1., producer_gap=0., **kwargs):
        result = plan(period, pending, proposed, confidence, sensitivity,
                      impulse, producer_gap, **kwargs)
        self.assertEqual(sum(c.lots for c in pending) + proposed,
                         result.backlog + result.cancelled + result.expired + result.requested)
        self.assertEqual(result.backlog, sum(c.lots for c in result.pending))
        for name in ('proposed', 'cancelled', 'expired', 'deferred', 'released', 'requested', 'backlog'):
            self.assertIs(type(getattr(result, name)), int)
        return result

    def test_normal_and_immutable(self):
        result = self.decision()
        self.assertEqual((result.requested, result.backlog), (100, 0))
        self.assertAlmostEqual(result.expected_return, .08)
        self.assertAlmostEqual(result.hurdle, .06)
        with self.assertRaises(FrozenInstanceError):
            result.requested = 0

    def test_negative_news_and_asymmetric_gradual_recovery(self):
        result = self.decision(confidence=-.1)
        self.assertEqual(result.deferred, round(100 * (1-exp(-.1))))
        self.assertEqual(result.pending, (Cohort(1, result.deferred),))
        recovery = self.decision(2, result.pending, 0)
        self.assertEqual(recovery.released, (result.backlog+3)//4)
        self.assertEqual(recovery.pending[0].created, 1)
        self.assertEqual(self.decision(confidence=.1).deferred, 0)

    def test_return_hurdle_and_irreversible_cancellation(self):
        waiting = self.decision(producer_gap=.03)
        self.assertEqual((waiting.deferred, waiting.requested), (100, 0))
        cancelled = self.decision(2, waiting.pending, 20, producer_gap=.07)
        self.assertEqual((cancelled.cancelled, cancelled.pending, cancelled.requested), (120, (), 0))
        self.assertEqual(self.decision(3, cancelled.pending, 0).released, 0)
        self.assertLess(self.decision(impulse=.5).expected_return,
                        self.decision().expected_return)
        self.assertGreater(self.decision(producer_gap=.01).hurdle,
                           self.decision().hurdle)

    def test_strict_four_point_boundary_and_type_retention(self):
        from .projects import portfolio
        result = self.decision(confidence=-.55, producer_gap=.005)
        self.assertEqual(result.cancelled, 0)
        self.assertEqual(self.decision(confidence=-.55001, producer_gap=.005).cancelled, 100)
        split = portfolio(1, ((), ()), 100, 75, 0., 1., 1., .03, True)
        self.assertEqual((split.requested, split.backlog), (75, 25))
        self.assertEqual(split.pending, ((), (Cohort(1, 25),)))
        loss = portfolio(2, split.pending, 0, 75, 0., 1., 1., .07, True)
        self.assertEqual(loss.cancelled, 25)

    def test_expiry_and_oldest_first_no_reaging(self):
        pending = (Cohort(0, 5), Cohort(6, 7), Cohort(7, 10))
        result = self.decision(8, pending, 0)
        self.assertEqual((result.expired, result.released), (5, 5))
        self.assertEqual(result.pending, (Cohort(6, 2), Cohort(7, 10)))
        expired = self.decision(15, result.pending, 0)
        self.assertEqual((expired.expired, expired.backlog), (12, 0))

    def test_default_and_requested_unfilled_never_reappear(self):
        result = self.decision(8, (Cohort(0, 10),), 7, active=False)
        self.assertEqual((result.cancelled, result.expired, result.requested, result.pending), (17, 0, 0, ()))
        request = self.decision(1, (Cohort(0, 4),), 10)
        # Even if the market fills zero, requests have left the intention queue.
        following = self.decision(2, request.pending, 0)
        self.assertEqual((following.released, following.backlog), (1, 2))

    def test_zero_replay_and_invalid_inputs(self):
        self.assertEqual(self.decision(proposed=0).requested, 0)
        args = (2, (Cohort(0, 20),), 10, -.1, 1., 1., 0.)
        self.assertEqual(plan(*args), plan(*args))
        for i, value in ((0, -1), (0, True), (1, []), (1, (Cohort(3, 1),)),
                         (1, (Cohort(0, 2), Cohort(0, 1))), (2, -1), (2, 1.5),
                         (3, float('nan')), (4, -1.), (5, 0.), (6, float('inf'))):
            values = list(args)
            values[i] = value
            with self.assertRaises(ValueError):
                plan(*values)
        for created, lots in ((-1, 1), (0, 0), (False, 2), (0, 1.5)):
            with self.assertRaises(ValueError):
                Cohort(created, lots)

    def test_accounting_across_many_quarters(self):
        pending = ()
        for period in range(50):
            result = self.decision(period, pending, 17, (-.15, 0., .1)[period % 3],
                                   producer_gap=.03 if period % 5 == 0 else 0.)
            pending = result.pending
            self.assertTrue(all(period-c.created < 8 for c in pending))
