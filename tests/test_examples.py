"""Independent arithmetic from the design, with no simulator dependencies."""
from fractions import Fraction as F
from math import ceil, expm1, log
import unittest

from tools.plan import ROOT, read


class Examples(unittest.TestCase):
    def test_service_reversal(self):
        annual_price_factor = F(98, 100)
        short_lived = 1000 * (1 + annual_price_factor ** 5)
        equivalent_annual_yield = 1 / annual_price_factor - 1
        flat_prices = 1000 + 1000 / (1 + equivalent_annual_yield) ** 5
        self.assertEqual(flat_prices, short_lived)
        self.assertEqual(round(float(short_lived), 2), 1903.92)
        self.assertLess(short_lived, 1950)
        self.assertLess(1950, 2 * 1000)
        self.assertEqual(F(12, 200), F(6, 100))

    def test_housing_constraints(self):
        choices = [(50, 2), (40, 160 * .01 / (1 - 1.01 ** -100))]
        feasible = lambda cash, limit: [cash >= d and limit >= a for d, a in choices]
        self.assertEqual(feasible(50, 2.25), [True, False])
        self.assertEqual(feasible(40, 3), [False, True])

    def test_clearing(self):
        amounts = [20, 90, -100, -10]
        self.assertEqual(sum(amounts), 0)
        self.assertEqual(30 - amounts[0], 10)
        after_sale = [20 + 10 - 30, 90 - 12, -(100 - 30), -(10 - (12 - 10))]
        self.assertEqual(sum(after_sale), 0)
        self.assertEqual(after_sale[0], 0)
        self.assertEqual(after_sale[-1], -8)

    def test_planning_limits(self):
        study = read(ROOT / "protocol/study.json")
        delta = study["inference"]["tail"]
        pilot = study["inference"]["pilot_worlds"]
        zero_breach_bound = -expm1(log(delta / 2) / pilot)
        self.assertAlmostEqual(zero_breach_bound, .16495, places=4)
        precision = study["endpoints"]["S"]["precision"]
        floor = ceil(1 + 7 * 2 * log(2 / delta) / (3 * precision))
        self.assertEqual(floor, 21537)

    def test_hardship_interaction(self):
        # Artificial outcomes. A benefit in both arms need not be an interaction.
        b_c, b_x, f_c, f_x = 50, 47, 40, 37
        self.assertEqual((b_x - b_c) - (f_x - f_c), 0)
        self.assertNotEqual(b_x - f_c, 0)
