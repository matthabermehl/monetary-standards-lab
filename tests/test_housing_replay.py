"""Independent waiting-time totals for the synthetic rental replay."""
from fractions import Fraction
import unittest

from tools.replay_housing import replay


class HousingReplayTests(unittest.TestCase):
    def test_last_person_waits_and_some_never_find_a_unit(self):
        # With 5 families, 2 slots per quarter and 2 quarters, three then one
        # family go without housing. Two people per family, housing weight 1/4.
        result = replay(households=5, slots=2, quarters=2)
        self.assertEqual(result.person_quarters, 20)
        self.assertEqual(result.without_housing, 8)
        self.assertEqual(result.mean_shortfall, Fraction(1, 10))
        self.assertEqual(result.closing_cash, 120)

    def test_full_supply_and_no_vacancies(self):
        for slots, missing, cash in ((10, 0, 0), (0, 24, 360)):
            with self.subTest(slots=slots):
                result = replay(households=4, slots=slots, quarters=3)
                self.assertEqual(result.without_housing, missing)
                self.assertEqual(result.closing_cash, cash)
