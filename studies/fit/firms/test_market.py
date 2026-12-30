"""Exact synthetic supplier settlement, independent cash and physical checks."""

from dataclasses import FrozenInstanceError
import random
import unittest

from . import market

ZERO = (0, 0, 0, 0, 0)
IDENTITY = tuple(tuple(int(i == j) for j in range(5)) for i in range(5))


class MarketTests(unittest.TestCase):
    def test_no_receipt_respending_or_free_overdraft(self):
        matrix = ((0, 1, 0, 0, 0), (1, 0, 0, 0, 0), *IDENTITY[2:])
        result = market.clear((5, 5, 0, 0, 0), matrix, (10, 10, 0, 0, 0), (0, 20, 0, 0, 0), 4)
        self.assertEqual(result.shipments, (ZERO, (5, 0, 0, 0, 0), ZERO, ZERO, ZERO))
        self.assertEqual(result.cash, (20, 0, 0, 0, 0))
        self.assertEqual(result.denied, (5, 0, 0, 0, 0))
        self.assertEqual(result.receipts, (20, 0, 0, 0, 0))

    def test_self_supply_has_no_cash_and_competes_for_stock(self):
        matrix = ((1, 1, 0, 0, 0), (1, 0, 0, 0, 0), *IDENTITY[2:])
        result = market.clear((8, 4, 0, 0, 0), matrix, (4, 10, 0, 0, 0), (0, 40, 0, 0, 0), 10)
        self.assertEqual(result.shipments, ((2, 0, 0, 0, 0), (2, 0, 0, 0, 0), ZERO, ZERO, ZERO))
        self.assertEqual(result.denied, (4, 0, 0, 0, 0))
        self.assertEqual(result.unfilled, (2, 2, 0, 0, 0))
        self.assertEqual(result.cash, (20, 20, 0, 0, 0))
        self.assertEqual(result.payments[0], ZERO)
        self.assertEqual(result.remaining, (0, 10, 0, 0, 0))

    def test_funding_prorates_gross_orders_before_supplier_rationing(self):
        matrix = ((0, 1, 3, 0, 0), *IDENTITY[1:])
        result = market.clear((8, 0, 0, 0, 0), matrix, (0, 100, 1, 0, 0), (13, 0, 0, 0, 0), 3)
        self.assertEqual(result.shipments[0], (0, 1, 1, 0, 0))
        self.assertEqual(result.denied, (4, 0, 0, 0, 0))
        self.assertEqual(result.unfilled, (2, 0, 0, 0, 0))
        self.assertEqual(result.cash, (7, 3, 3, 0, 0))

    def test_supplier_ration_is_proportional_with_stable_integer_ties(self):
        matrix = ((0, 0, 1, 0, 0), (0, 0, 1, 0, 0), *IDENTITY[2:])
        result = market.clear((6, 2, 0, 0, 0), matrix, (0, 0, 5, 0, 0), (100, 100, 0, 0, 0), 7)
        self.assertEqual(result.shipments[0], (0, 0, 4, 0, 0))
        self.assertEqual(result.shipments[1], (0, 0, 1, 0, 0))
        self.assertEqual(result.receipts, (0, 0, 35, 0, 0))
        self.assertEqual(result.cash, (72, 93, 35, 0, 0))
        self.assertEqual(result.unfilled, (2, 1, 0, 0, 0))

    def test_lost_customer_revenue_is_not_imputed(self):
        matrix = ((0, 1, 0, 0, 0), *IDENTITY[1:])
        funded = market.clear((3, 0, 0, 0, 0), matrix, (0, 3, 0, 0, 0), (30, 0, 0, 0, 0), 10)
        lost = market.clear((3, 0, 0, 0, 0), matrix, (0, 3, 0, 0, 0), ZERO, 10)
        self.assertEqual(funded.receipts[1] - lost.receipts[1], 30)
        self.assertEqual(lost.cash[1], 0)
        self.assertEqual(lost.remaining[1], 3)

    def test_exact_independent_firm_accounting_and_mutation_detection(self):
        rng = random.Random(731)
        for _ in range(150):
            requested = tuple(rng.randrange(15) for _ in ZERO)
            matrix = tuple(tuple(rng.randrange(4) for _ in ZERO) for _ in ZERO)
            available = tuple(rng.randrange(10) for _ in ZERO)
            cash = tuple(rng.randrange(50) for _ in ZERO)
            price = rng.randrange(1, 11)
            result = market.clear(requested, matrix, available, cash, price)
            self.assert_settlement(result, requested, available, cash, price)
        # A plausible mutation that credits sales without debiting the customer
        # must fail the independent per-firm and world cash identities.
        from dataclasses import replace
        corrupted = replace(result, cash=tuple(x + 1 for x in result.cash))
        with self.assertRaises(AssertionError):
            self.assert_settlement(corrupted, requested, available, cash, price)

    def assert_settlement(self, result, requested, available, opening, price):
        for buyer in range(5):
            gross_paid = sum(result.shipments[buyer][seller] * price for seller in range(5) if seller != buyer)
            gross_received = sum(result.shipments[customer][buyer] * price for customer in range(5) if customer != buyer)
            used_stock = sum(result.shipments[customer][buyer] for customer in range(5))
            self.assertEqual(result.cash[buyer], opening[buyer] - gross_paid + gross_received)
            self.assertLessEqual(gross_paid, opening[buyer])
            self.assertEqual(result.receipts[buyer], gross_received)
            self.assertEqual(result.remaining[buyer], available[buyer] - used_stock)
            self.assertGreaterEqual(result.remaining[buyer], 0)
            self.assertEqual(result.investment[buyer], sum(result.shipments[buyer]))
            self.assertEqual(requested[buyer], result.investment[buyer] + result.denied[buyer] + result.unfilled[buyer])
            self.assertEqual(result.payments[buyer], tuple(0 if seller == buyer else result.shipments[buyer][seller] * price for seller in range(5)))
        self.assertEqual(sum(opening), sum(result.cash))

    def test_zero_large_exact_and_frozen(self):
        result = market.clear(ZERO, (ZERO,) * 5, ZERO, ZERO, 1)
        self.assertEqual(result.investment, ZERO)
        with self.assertRaises(FrozenInstanceError):
            result.cash = ZERO
        huge = 10**30 + 1
        result = market.clear((huge, 0, 0, 0, 0), ((0, 1, 0, 0, 0), *IDENTITY[1:]), (0, huge, 0, 0, 0), (huge * 7, 0, 0, 0, 0), 7)
        self.assertEqual(result.cash, (0, huge * 7, 0, 0, 0))

    def test_invalid_clear_inputs(self):
        args = [ZERO, IDENTITY, ZERO, ZERO, 1]
        for index, invalid in ((0, (0,)), (0, (True, 0, 0, 0, 0)), (1, ((1,),) * 5), (2, (-1, 0, 0, 0, 0)), (3, (1.5, 0, 0, 0, 0)), (4, 0), (4, True)):
            trial = args.copy()
            trial[index] = invalid
            with self.subTest(index=index, invalid=invalid), self.assertRaises(ValueError):
                market.clear(*trial)
        with self.assertRaises(ValueError):
            market.clear((1, 0, 0, 0, 0), (ZERO,) * 5, ZERO, ZERO, 1)

    def test_final_conserves_at_representative_random_stock_limits(self):
        rng = random.Random(194)
        for _ in range(300):
            weights = tuple(rng.randrange(4) for _ in ZERO)
            if not sum(weights):
                continue
            stock = tuple(rng.randrange(8) for _ in ZERO)
            total = rng.randrange(sum(stock) + 1)
            result = market.final(total, weights, stock)
            self.assertEqual(sum(result), total)
            self.assertTrue(all(0 <= used <= available for used, available in zip(result, stock)))

    def test_final_preferences_then_physical_substitution(self):
        self.assertEqual(market.final(5, (3, 1, 0, 0, 0), (1, 1, 2, 4, 0)), (1, 1, 1, 2, 0))
        self.assertEqual(market.final(5, (1, 1, 1, 1, 1), (10,) * 5), (1,) * 5)
        self.assertEqual(market.final(0, ZERO, ZERO), ZERO)
        for total, weights, available in ((2, (1, 0, 0, 0, 0), (1, 0, 0, 0, 0)), (1, ZERO, (1,) * 5), (-1, ZERO, ZERO), (0, ZERO, (-1, 0, 0, 0, 0)), (0, (1,), ZERO)):
            with self.subTest(total=total, weights=weights, available=available), self.assertRaises(ValueError):
                market.final(total, weights, available)


if __name__ == '__main__':
    unittest.main()
