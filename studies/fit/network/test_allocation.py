"""Check exact allocation, sector priority, and buyer-to-supplier orientation."""

from fractions import Fraction
from itertools import product
import unittest

from .allocation import KEYS, orders, receipt_totals, split


class AllocationTests(unittest.TestCase):
    def test_priority_uses_sector_order(self):
        self.assertEqual(KEYS, ("extraction", "construction", "manufacturing", "transportation", "other"))
        self.assertEqual(split(3, (1, 1, 1, 1, 1)), (1, 1, 1, 0, 0))
        self.assertEqual(split(5, (2, 3, 0, 3, 2)), (1, 2, 0, 1, 1))
        self.assertEqual(split(0, (0, 0, 0, 0, 0)), (0, 0, 0, 0, 0))

    def test_quota_and_conservation_for_large_integer_lots(self):
        for weights in product((0, 1, 3), repeat=len(KEYS)):
            if not sum(weights):
                continue
            for total in (1, 3, 11, 2**63 + 11):
                with self.subTest(weights=weights, total=total):
                    share = split(total, weights)
                    quota = [Fraction(total * weight, sum(weights)) for weight in weights]
                    floor = [int(value) for value in quota]
                    priority = sorted(range(len(KEYS)), key=lambda i: quota[i] - floor[i], reverse=True)
                    for i in priority[:total - sum(floor)]:
                        floor[i] += 1
                    self.assertEqual(share, tuple(floor))
                    self.assertEqual(sum(share), total)
                    self.assertTrue(all(type(n) is int and n >= 0 for n in share))

    def test_fractional_or_impossible_orders_are_rejected(self):
        for total, weights in (
            (-1, (1, 1, 1, 1, 1)),
            (1.5, (1, 1, 1, 1, 1)),
            (1, (0, 0, 0, 0, 0)),
            (0, (1, -1, 1, 1, 1)),
            (1, (0, 0, 1.5, 0, 0)),
        ):
            with self.subTest(total=total, weights=weights), self.assertRaises(ValueError):
                split(total, weights)

    def test_suppliers_receive_buyer_rows_once(self):
        delivered = (10**27 + 3, 5, 0, 9, 2)
        matrix = ((0, 2, 0, 0, 0),
                  (0, 1, 1, 0, 0),
                  (0, 0, 0, 0, 0),
                  (1, 0, 2, 0, 0),
                  (0, 0, 0, 1, 0))
        flows = orders(delivered, matrix)
        self.assertEqual(flows,
                         ((0, 10**27 + 3, 0, 0, 0),
                          (0, 3, 2, 0, 0),
                          (0, 0, 0, 0, 0),
                          (3, 0, 6, 0, 0),
                          (0, 0, 0, 2, 0)))
        self.assertEqual(tuple(map(sum, flows)), delivered)
        receipts = receipt_totals(flows)
        self.assertEqual(receipts, (3, 10**27 + 6, 8, 2, 0))
        self.assertEqual(sum(receipts), sum(delivered))

    def test_incomplete_dimensions_are_rejected(self):
        vector = (1, 1, 1, 1, 1)
        matrix = (vector,) * len(KEYS)
        with self.assertRaises(ValueError):
            orders(vector, matrix[:-1])
        with self.assertRaises(ValueError):
            orders(vector, (*matrix[:-1], vector[:-1]))
        with self.assertRaises(ValueError):
            receipt_totals((*matrix[:-1], vector[:-1]))
        with self.assertRaises(ValueError):
            receipt_totals(matrix[:-1])
