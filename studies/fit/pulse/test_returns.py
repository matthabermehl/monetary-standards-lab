"""Synthetic examples for release timing, total returns and trading frictions."""
from datetime import date
import unittest

from .returns import decision, execution, portfolio, run, wealth


class TestReturns(unittest.TestCase):
    def test_dates(self):
        days = [date(2024, 1, i) for i in (4, 5, 8, 9, 10)]
        self.assertEqual(execution(days, days[0], 3), 3)
        with self.assertRaises(ValueError):
            execution(days, days[2], 3)

    def test_tie(self):
        self.assertEqual(decision(dict(expansion=.3, recovery=.2, contraction=.2, slowdown=.3)), 0)
        self.assertEqual(decision(dict(expansion=.3, recovery=.21, contraction=.19, slowdown=.3)), 1)

    def test_reinvestment(self):
        self.assertEqual(wealth([100, 95, 190], [0, 5, 0]), [1, 1, 2])

    def test_costs(self):
        # With CAD 1 and 1% per leg, buy 1/1.01. Pay both sides at switch.
        result = portfolio([1, 1, 1], [1, 1, 1], [0, 1, 2], [1, 0], 100)
        self.assertAlmostEqual(result['multiple'], (.99 / 1.01) ** 2)
        self.assertAlmostEqual(result['drawdown'], (.99 / 1.01) ** 2 - 1)

    def test_drift(self):
        result = portfolio([1, .5, 2, 1], [1, 1, 1, 1], [0, 2, 3], [.5, .5], 0)
        self.assertAlmostEqual(result['multiple'], 1.125)
        self.assertAlmostEqual(result['drawdown'], -.25)
        self.assertAlmostEqual(result['turnover'], 2 + 1/3)

    def test_issue_order_and_future_signal(self):
        days = [date(2024, 1, i) for i in range(1, 9)]
        p = dict(expansion=.6, recovery=0, slowdown=.3, contraction=.1)
        rows = [dict(release='2024-01-01', period='2023Q2', target='2023Q3',
                     probabilities=p, state='slowdown'),
                dict(release='2024-01-04', period='2023Q3')]
        # Only the first signal can affect the resolved interval.
        score = run(days, [1, 1, 1, 2, 3, 4, 5, 6], [1]*8, rows, 3, 0)
        self.assertAlmostEqual(score['signal']['multiple'], 2.5)
        rows[1]['period'] = '2023Q4'
        with self.assertRaisesRegex(ValueError, 'skipped'):
            run(days, [1]*8, [1]*8, rows, 3, 0)
