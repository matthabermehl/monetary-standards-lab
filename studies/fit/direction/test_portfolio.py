import unittest

from studies.fit.direction.portfolio import RULES, account, compare, rebalance, schedule, votes


class PortfolioTest(unittest.TestCase):
    def test_sign_and_availability(self):
        row = dict(released='03', published='02', surprise=0, change=-1, level=1)
        self.assertEqual(votes('policy', row)[1], dict(surprise=.5, change=1, level=0))
        gdp = dict(release='03', cutoff='01', actual=0, proxy=-.1)
        self.assertEqual(votes('monthly', gdp)[1], dict(surprise=1, change=.5, level=.5))
        with self.assertRaises(ValueError):
            votes('quarterly', dict(gdp, cutoff='03'))

    def test_union_and_lag(self):
        days = list('123456789')
        rate = dict(released='2', published='1', origin='1', surprise=1, change=0, level=1)
        gdp = dict(release='2', cutoff='1', actual=1, proxy=0)
        events = dict(policy=[rate], priced=[rate], monthly=[gdp, dict(gdp, release='4', actual=-1)],
                      quarterly=[gdp, dict(gdp, release='6', actual=-1)])
        plan = schedule(events, days, 3, 4, 8)
        self.assertEqual(list(plan), [4, 6])
        self.assertEqual(plan[4]['targets']['surprise'], .5)
        self.assertEqual(plan[6]['targets']['surprise'], .25)
        self.assertEqual(list(schedule(events, days, 1, 4, 8)), [4, 6])
        with self.assertRaises(ValueError):
            schedule(events, days, 3, 3, 8)

    def test_self_financing(self):
        for w in [0, .25, .5, .75, 1]:
            x, b = rebalance(.42, .58, w, .01)
            self.assertAlmostEqual(x/(x+b), w)
            self.assertAlmostEqual(x+b+.01*(abs(x-.42)+abs(b-.58)), 1)

    def test_full_switch_and_terminal_liquidation(self):
        result = account([1, 2, 3], [1, 1, 1.5], 0, 2, {0: 1, 1: 0, 2: 1}, 100)
        self.assertAlmostEqual(result['net_return'], 3*(.99/1.01)**2-1)
        self.assertEqual(result['average_XIU'], .5)

    def test_drift_and_matched_control(self):
        plan = {0: dict(targets=dict.fromkeys(RULES, .5))}
        report = compare([1, 3, 3], [1, 1, 2], 0, 2, plan, 0)
        self.assertEqual(report['surprise']['net_return'], 1.5)
        self.assertAlmostEqual(report['matched_surprise']['average_XIU'], .625)
        self.assertAlmostEqual(report['matched_surprise']['initial_XIU'], .5)
