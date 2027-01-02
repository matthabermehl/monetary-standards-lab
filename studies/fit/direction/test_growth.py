from datetime import date, timedelta
import unittest

from studies.fit.direction.growth import event, edge, independent


class TestGrowth(unittest.TestCase):
    days = [date(2022, 1, 1) + timedelta(days=i) for i in range(50)]

    def sample(self, cutoff=20, release=21):
        stock = [1.] * 50
        stock[21] = 2.
        stock[44] = 1.05
        return event(self.days, stock, [1.] * 50, 'target', str(self.days[cutoff]),
                     str(self.days[release]), .2, .3)

    def test_time_and_sign(self):
        e = self.sample()
        self.assertEqual((e['growth'], e['surprise']), (1, 0))
        self.assertEqual(e['reaction']['stock'], 1.)
        self.assertEqual(e['first']['stock'], 0.)
        self.assertAlmostEqual(e['third']['stock'], .05)
        self.assertIsNone(self.sample(release=27))
        with self.assertRaises(ValueError):
            self.sample(cutoff=21)

    def test_cost_and_overlap(self):
        self.assertAlmostEqual(edge(self.sample()['third'], 10),
                               10000 * (1.05 * (.999 / 1.001)**2 - 1))
        rows = [dict(start=a, end=a+20) for a in [1, 15, 21]]
        self.assertEqual(independent(rows), [rows[0], rows[2]])
