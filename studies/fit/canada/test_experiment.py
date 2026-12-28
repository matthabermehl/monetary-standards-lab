"""Check the unit conversion and the actual fiat runner on known inputs."""
import unittest
from types import SimpleNamespace

from .experiment import sample, moments, tape


class HistoricalFitTests(unittest.TestCase):
    def test_price_units_and_growth(self):
        # Both real levels grow ten percent. Nominal spending has fallen.
        rows = [SimpleNamespace(consumption=c, output=2*c, price=p)
                for c, p in [(100, 20), (110, 10), (121, 5)]]
        for key, value in sample(rows).items():
            self.assertAlmostEqual(value, 10 if key.endswith("mean") else 0)
        with self.assertRaises(ValueError):
            sample(rows[:2])

    def test_fixed_information(self):
        from lab.draws import DrawAddress, draw
        path = tape(42001, .01, .5)
        self.assertEqual(len(path), 71)
        self.assertEqual(path[0], 0.)
        for t in (1, 23, 70):
            innovation = .01 * (2 * draw(DrawAddress(1, 42001, 0, 0, t, 1, 1))[1] - 1)
            self.assertAlmostEqual(path[t] - .5 * path[t-1], innovation)
        self.assertNotEqual(tape(42001, .01, .5), tape(42002, .01, .5))
        targets = moments({"C": (0, 1, 2), "Y": (1, 1, 1)})
        self.assertEqual([r.observed for r in targets], [1, 1, 1, 0])
