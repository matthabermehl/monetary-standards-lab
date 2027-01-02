import unittest
from datetime import date, timedelta

from . import policy


class PolicyTests(unittest.TestCase):
    def test_prior_decision_and_latest_public(self):
        def row(day, published, actual, median):
            return dict(metric='rate', released=day, published=published,
                        modified=published, actual=actual, median=median, issue=published)
        rows = [row('2024-01-01', '2024-01-02', 3, 3),
                row('2024-02-01', '2024-01-20', 3.25, 3.5),
                row('2024-02-01', '2024-02-01', 3.25, 4),
                row('2024-02-01', '2024-01-10', 3.25, 3)]
        event, = policy.decisions(rows)
        self.assertEqual((event['change'], event['surprise']), (25, -25))
        rows[1]['actual'] = 5
        with self.assertRaises(ValueError):
            policy.decisions(rows)

    def test_clocks(self):
        days = [date(2024, 1, 1) + timedelta(days=i) for i in range(25)]
        prices = list(range(1, 26))
        event = dict(released=str(days[1]))
        for delay, start, end in [(0, 0, 1), (1, 2, 22), (3, 4, 24)]:
            result, = policy.windows([event], days, prices, prices, delay)
            self.assertEqual(result['entry'], str(days[start]))
            self.assertAlmostEqual(result['XSB'], 10000 * ((end+1)/(start+1)-1))
        self.assertFalse(policy.windows([event], days[:-1], prices, prices, 3))

    def test_tilt(self):
        rows = [dict(surprise=25, XIU=-100, XSB=100), dict(surprise=0, XIU=80, XSB=0)]
        s = policy.signal(rows, 'surprise')
        self.assertEqual(s['hits'], 1)
        self.assertEqual(s['net_vs_balanced_bp']['10'], 40)
        self.assertEqual(s['accuracy'], .75)

    def test_overlap_and_versions(self):
        rows = [dict(released=d, entry=a, exit=b, modified='2024-01-01', issue='q',
                     surprise=25, change=0, level=200, XIU=100, XSB=10)
                for d, a, b in [('2023-12-20', '2023-12-21', '2024-01-20'),
                                ('2024-01-15', '2024-01-16', '2024-02-16'),
                                ('2024-01-19', '2024-01-20', '2024-02-20')]]
        result = policy.audit(rows)
        self.assertEqual(result['excluded'], ['2024-01-15'])
        self.assertEqual(result['strict_dates'], ['2024-01-15', '2024-01-19'])
