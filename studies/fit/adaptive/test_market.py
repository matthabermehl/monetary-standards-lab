"""Synthetic exact settlement checks; no historical observations are accessed."""

from dataclasses import replace
from fractions import Fraction
import random
import unittest

from ..firms import market as reference
from . import market


class MarketTests(unittest.TestCase):
    def test_matches_existing_priority_and_accounting(self):
        rng = random.Random(617)
        for _ in range(150):
            matrix = tuple(tuple(rng.randrange(5) + int(i == j) for j in range(5)) for i in range(5))
            requested = tuple(rng.randrange(30) for _ in range(5))
            available = tuple(rng.randrange(20) for _ in range(5))
            cash = tuple(rng.randrange(100) for _ in range(5))
            price = rng.randrange(1, 10)
            actual = market.clear(requested, matrix, available, cash, price)
            expected = reference.clear(requested, matrix, available, cash, price)
            for field in actual.__dataclass_fields__:
                self.assertEqual(getattr(actual, field), getattr(expected, field))

    def assert_accounting(self, result, requested, available, cash, price):
        n = len(requested)
        for i in range(n):
            paid = sum(result.shipments[i][j] * price for j in range(n) if j != i)
            received = sum(result.shipments[j][i] * price for j in range(n) if j != i)
            self.assertLessEqual(paid, cash[i])
            self.assertEqual(result.cash[i], cash[i] - paid + received)
            self.assertEqual(result.receipts[i], received)
            self.assertEqual(result.payments[i], tuple(0 if i == j else result.shipments[i][j] * price for j in range(n)))
            self.assertEqual(result.remaining[i], available[i] - sum(row[i] for row in result.shipments))
            self.assertGreaterEqual(result.remaining[i], 0)
            self.assertEqual(result.investment[i], sum(result.shipments[i]))
            self.assertEqual(requested[i], result.investment[i] + result.denied[i] + result.unfilled[i])
        self.assertEqual(sum(result.cash), sum(cash))

    def test_dynamic_dimensions_and_deliberate_violation(self):
        rng = random.Random(720)
        for n in (0, 1, 2, 3, 10, 13):
            for _ in range(30):
                matrix = tuple(tuple(rng.randrange(4) + int(i == j) for j in range(n)) for i in range(n))
                requested = tuple(rng.randrange(100) for _ in range(n))
                stock = tuple(rng.randrange(50) for _ in range(n))
                cash = tuple(rng.randrange(200) for _ in range(n))
                result = market.clear(requested, matrix, stock, cash, 7)
                self.assert_accounting(result, requested, stock, cash, 7)
                if n:
                    corrupt = replace(result, cash=(result.cash[0] + 1, *result.cash[1:]))
                    with self.assertRaises(AssertionError):
                        self.assert_accounting(corrupt, requested, stock, cash, 7)

    def test_self_supply_competes_and_receipts_cannot_be_respent(self):
        result = market.clear((8, 4), ((1, 1), (1, 0)), (4, 10), (0, 40), 10)
        self.assertEqual(result.shipments, ((2, 0), (2, 0)))
        self.assertEqual(result.denied, (4, 0))
        self.assertEqual(result.unfilled, (2, 2))
        self.assertEqual(result.cash, (20, 20))
        result = market.clear((5, 5), ((0, 1), (1, 0)), (10, 10), (0, 20), 4)
        self.assertEqual(result.shipments, ((0, 0), (5, 0)))
        self.assertEqual(result.cash, (20, 0))

    def test_failed_supplier_orders_are_not_redirected_and_ties_are_stable(self):
        result = market.clear((4, 4, 0), ((0, 1, 1), (0, 0, 1), (1, 0, 0)), (10, 0, 3), (20, 20, 0), 1)
        self.assertEqual(result.shipments, ((0, 0, 1), (0, 0, 2), (0, 0, 0)))
        self.assertEqual(result.unfilled, (3, 2, 0))
        self.assertEqual(result.remaining, (10, 0, 0))
        result = market.clear((1, 1, 0), ((0, 0, 1), (0, 0, 1), (1, 0, 0)), (0, 0, 1), (1, 1, 0), 1)
        self.assertEqual(result.investment, (1, 0, 0))

    def test_expansion_preserves_sector_mix_and_weighted_supplier_shares(self):
        matrix = tuple(tuple(i + j for j in range(5)) for i in range(5))
        for sizes in ((4, 1), (7, 3), (5, 2, 1), (1,), (1, 1)):
            k = len(sizes)
            for concentrated in (False, True):
                expanded = market.expand(matrix, sizes, concentrated=concentrated)
                self.assertEqual(len(expanded), 5 * k)
                for sector, source in enumerate(matrix):
                    for kind in range(k):
                        row = expanded[sector * k + kind]
                        for supplier in range(5):
                            self.assertEqual(Fraction(sum(row[supplier*k:(supplier+1)*k]), sum(row)), Fraction(source[supplier], sum(source)))
                    for supplier in range(5):
                        if not source[supplier]:
                            continue
                        for vendor in range(k):
                            average = sum(Fraction(sizes[kind], sum(sizes)) * Fraction(expanded[sector*k+kind][supplier*k+vendor], sum(expanded[sector*k+kind][supplier*k:(supplier+1)*k])) for kind in range(k))
                            self.assertEqual(average, Fraction(sizes[vendor], sum(sizes)))
        expanded = market.expand(((1,) * 5,) * 5)
        self.assertEqual(Fraction(expanded[0][0], sum(expanded[0][:2])), Fraction(85, 100))
        self.assertEqual(Fraction(expanded[1][0], sum(expanded[1][:2])), Fraction(60, 100))

    def test_final_preferences_substitution_and_limits(self):
        self.assertEqual(market.final(5, (3, 1, 0, 0), (1, 1, 2, 4)), (1, 1, 1, 2))
        self.assertEqual(market.final(0, (), ()), ())
        rng = random.Random(902)
        for n in (1, 3, 10, 15):
            for _ in range(40):
                stock = tuple(rng.randrange(20) for _ in range(n))
                weights = tuple(rng.randrange(4) + 1 for _ in range(n))
                total = rng.randrange(sum(stock) + 1)
                delivered = market.final(total, weights, stock)
                self.assertEqual(sum(delivered), total)
                self.assertTrue(all(0 <= x <= y for x, y in zip(delivered, stock)))

    def test_cache_rejects_boolean_weights_equal_to_valid_integer_weights(self):
        market.clear((1,), ((1,),), (1,), (0,), 1)
        with self.assertRaises(ValueError):
            market.clear((1,), ((True,),), (1,), (0,), 1)
        for i in range(100):
            market.clear((0,), ((i,),), (0,), (0,), 1)
        self.assertLessEqual(len(market._MATRICES), 64)

    def test_large_exact_zero_and_invalid_inputs(self):
        huge = 10**40 + 1
        self.assertEqual(market.clear((huge,), ((1,),), (huge,), (0,), 3).investment, (huge,))
        self.assertEqual(market.clear((0,), ((0,),), (0,), (0,), 1).cash, (0,))
        for args in (((1,), ((0,),), (1,), (1,), 1), ((True,), ((1,),), (1,), (1,), 1), ((1,), ((-1,),), (1,), (1,), 1), ((1,), ((1, 1),), (1,), (1,), 1), ((1,), ((1,),), (1,), (1,), True), ((1,), ((1,),), (), (1,), 1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                market.clear(*args)
        for args in ((1, (0,), (1,)), (2, (1,), (1,)), (0, (True,), (0,)), (0, (1,), ())):
            with self.subTest(args=args), self.assertRaises(ValueError):
                market.final(*args)
        for sizes in ((), (0, 1), (1, 4), (True, 1)):
            with self.assertRaises(ValueError):
                market.expand(((1,) * 5,) * 5, sizes)
        with self.assertRaises(ValueError):
            market.expand(((1,),))


if __name__ == '__main__':
    unittest.main()
