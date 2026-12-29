"""Independent fixtures for cohort timing and settlement quantities."""

from dataclasses import FrozenInstanceError
import unittest

from .population import allocate, gaps, pension, population


class PopulationTests(unittest.TestCase):
    def test_opening_distribution_and_worker_normalization(self):
        opening = population(0, 2.1, "zero", "stable")
        self.assertEqual(opening, population(1, 2.1, "zero", "stable"))
        self.assertEqual(opening, population(4, 2.1, "zero", "stable"))
        self.assertEqual(opening.labour, 1.0)
        self.assertAlmostEqual(opening.workers, 45 * 20 / 21)
        self.assertAlmostEqual(opening.retirees, 20 * 20 / 21)
        self.assertEqual(opening.children, 20)
        self.assertAlmostEqual(opening.total, 20 + 65 * 20 / 21)
        self.assertEqual(opening.needs, (115116, 115116, 69768))
        self.assertEqual(sum(opening.needs), 300000)
        with self.assertRaises(FrozenInstanceError):
            opening.workers = 0

    def test_fertility_reaches_workers_and_retirees_after_expected_lags(self):
        def by_year(year, fertility):
            return population(4 * year + 1, fertility, "zero", "stable")

        self.assertEqual(by_year(0, 1.2), by_year(0, 2.1))
        self.assertLess(by_year(1, 1.2).children, by_year(1, 2.1).children)
        self.assertEqual(by_year(20, 1.2).workers, by_year(20, 2.1).workers)
        self.assertLess(by_year(21, 1.2).workers, by_year(21, 2.1).workers)
        self.assertEqual(by_year(65, 1.2).retirees, by_year(65, 2.1).retirees)
        self.assertLess(by_year(66, 1.2).retirees, by_year(66, 2.1).retirees)
        self.assertLess(sum(by_year(66, 1.2).needs), sum(by_year(66, 2.1).needs))

    def test_migration_and_longevity_change_different_cohort_masses(self):
        compare = population(201, 1.6, "zero", "stable")
        self.assertGreater(population(201, 1.6, "replacement", "stable").workers, compare.workers)
        self.assertGreater(population(201, 1.6, "zero", "substantial").retirees, compare.retirees)

    def test_pension_transfer_index_and_binding_cap(self):
        opening = population(0, 2.1, "zero", "stable")
        self.assertEqual(pension(opening, 9000), (1400, 1400))
        aging = population(401, 1.2, "negative", "substantial")
        self.assertGreater(aging.retirees / aging.workers, 20 / 35)
        owed, paid = pension(aging, 9004)
        self.assertAlmostEqual(owed, 0.35 * 9004 * aging.retirees / aging.workers, delta=0.5)
        self.assertEqual(paid, 1800)
        self.assertEqual(pension(aging, 0), (0, 0))

    def test_population_and_payroll_fail_on_unsupported_arguments(self):
        population(4, 2.1, "zero", "stable")
        for args in ((4.0, 2.1, "zero", "stable"), (-1, 2.1, "zero", "stable"), (605, 2.1, "zero", "stable"),
                     (4.5, 2.1, "zero", "stable"), (0, float("nan"), "zero", "stable"),
                     (0, 2.1, "unknown", "stable")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                population(*args)
        with self.assertRaises(ValueError):
            pension(population(0, 2.1, "zero", "stable"), -1)


class EssentialGoodsTests(unittest.TestCase):
    def test_essentials_fill_before_any_discretionary_order(self):
        orders = (10, 100, 7)
        needs = (10, 2, 8)
        self.assertEqual(allocate(12, orders, needs), (6, 1, 5))
        self.assertEqual(allocate(20, orders, needs), (10, 3, 7))
        self.assertEqual(allocate(1000, orders, needs), orders)
        self.assertEqual(allocate(0, orders, needs), (0, 0, 0))
        self.assertEqual(allocate(2, (8, 6, 0), (1, 1, 1)), (1, 1, 0))

    def test_ties_award_single_lots_in_fixed_group_order(self):
        self.assertEqual(allocate(2, (5, 5, 5), (5, 5, 5)), (1, 1, 0))
        self.assertEqual(allocate(5, (5, 5, 5), (1, 1, 1)), (2, 2, 1))
        self.assertEqual(allocate(7, (0, 0, 0), (5, 5, 5)), (0, 0, 0))

    def test_unaffordable_needs_and_market_shortages_add_to_total_shortfall(self):
        needs, balances, price = (7, 5, 9), (31, 80, 8), 10
        delivery = allocate(5, (3, 8, 0), needs)
        self.assertEqual(delivery, (2, 3, 0))
        self.assertEqual(gaps(needs, balances, price, delivery), (13, 3))
        self.assertEqual(gaps(needs, balances, price, (3, 8, 0)), (13, 0))

    def test_invalid_quantities_and_unfunded_delivery_fail_closed(self):
        for inputs in ((-1, (1, 2, 3), (1, 2, 3)),
                       (7, (1, -2, 3), (1, 2, 3)), (7, (1, 2), (1, 2, 3))):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                allocate(*inputs)
        with self.assertRaises(ValueError):
            gaps((1, 1, 1), (5, 20, 10), 10, (1, 1, 1))
        with self.assertRaises(ValueError):
            gaps((1, 1, 1), (5, 20, 10), 0, (0, 1, 1))


if __name__ == "__main__":
    unittest.main()
