import unittest

from studies.fit.formation.assets import Intentions, allocate
from studies.fit.growing.model import WEAR
from studies.fit.transition import capital


class CapitalTest(unittest.TestCase):
    def test_stock_comparison_uses_changes_in_levels_and_end_weights(self):
        values = capital.stock_comparison((100, 10, 0, 50, 1), (120, 5, 23, 50, 2))
        self.assertEqual(values["stock_business_structures_equipment_growth_2009_2013"], -50.)
        self.assertIsNone(values["stock_business_ip_growth_2009_2013"])
        self.assertEqual(values["stock_residential_share_2013"], 60.)
        self.assertEqual(sum(v for k, v in values.items() if k.endswith("_share_2013")), 100.)

    def test_neutral_preserves_previous_wear_around_rounding_boundaries(self):
        totals = (*range(201), 1_750_499, 9_500_000)
        opening = capital.opening(totals, (30, 40, 10, 19, 1))
        self.assertEqual(capital.buyer_totals(opening), totals)
        wear = capital.depreciation(opening, rates=capital.NEUTRAL_RATES)
        self.assertEqual(capital.buyer_totals(wear), tuple(round(WEAR * k) for k in totals))
        self.assertEqual(wear[25], (0, 0, 0, 0, 0))
        self.assertEqual(wear[75], (1, 1, 0, 0, 0))

    def test_actual_deliveries_populate_each_buyers_stock_and_later_wear(self):
        weights = (1, 1, 1, 1, 1)
        opening = capital.opening((500, 500, 500), weights)
        rates = (10_000, 20_000, 50_000, 30_000, 10_000)
        wear = capital.depreciation(opening, rates=rates)
        self.assertEqual(wear, ((1, 2, 5, 3, 1),) * 3)
        # Buyer 2 gets no installations despite having intentions for a different mix.
        intent = Intentions((1.,) * 3, ((0, 0, 1, 0, 0), (1, 0, 0, 0, 0),
                                         (0, 1, 0, 0, 0)), (1.,) * 5)
        delivered = (100, 100, 0)
        added = capital.installations(delivered, weights, intent)
        self.assertEqual(added, ((0, 0, 100, 0, 0), (100, 0, 0, 0, 0), (0, 0, 0, 0, 0)))
        self.assertEqual(capital.asset_totals(added), allocate(delivered, intent))
        closed = capital.close(opening, wear, added)
        self.assertEqual(capital.buyer_totals(closed), (588, 588, 488))
        self.assertEqual(capital.productive_by_buyer(closed), (293, 193, 193))
        self.assertEqual(capital.buyer_totals(capital.depreciation(closed, rates=rates)), (17, 13, 12))
        self.assertEqual(capital.installations(delivered, weights),
                         ((20,) * 5, (20,) * 5, (0,) * 5))

    def test_wear_cannot_be_replaced_by_a_same_total_in_another_category(self):
        stock = ((0, 1, 2, 3, 4),)
        with self.assertRaisesRegex(ValueError, "wear exceeds"):
            capital.close(stock, ((1, 0, 0, 0, 0),), ((1, 0, 0, 0, 0),))
        with self.assertRaises(ValueError):
            capital.installations((10, 20), (1,) * 5, Intentions((1.,), ((1,) * 5,), (1.,) * 5))
        with self.assertRaises(ValueError):
            capital.depreciation(stock, rates=(1_000_001,) * 5)

    def test_rate_estimator_uses_midpoint_exposure_and_rejects_wrong_quarter_units(self):
        stock = (100, 100, 100)
        self.assertEqual(capital._estimate((50, 10, 10), (50, 10, 10), stock), 95_238)
        with self.assertRaisesRegex(ValueError, "stock and flow"):
            capital._estimate((10, 10, 10), (10, 10, 10), (25, 100, 10))
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            capital._estimate((10, 10, 10), (10, 10, 10), (0, 100, 100))


if __name__ == "__main__":
    unittest.main()
