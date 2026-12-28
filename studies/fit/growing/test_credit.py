"""Exact stock and cash-flow examples for the reduced growth model."""

import unittest

from .credit import Book, FundingError


class CreditTests(unittest.TestCase):
    def setUp(self):
        self.opening = Book(1200, 320, 480, 2000, 500)

    def test_issue_service_and_unwind_advance(self):
        opened = self.opening.fund("F", 2601, 8000, 100, 0)
        self.assertEqual(opened.book, Book(1701, 320, 580, 2601, 651, 151))
        self.assertEqual((opened.draw, opened.rationed, opened.interest, opened.repo_interest),
                         (601, False, 100, 0))
        self.assertEqual(opened.retained, 0)
        paid = opened.book.pay(100, 300, 200)
        self.assertEqual(paid, Book(1101, 420, 1080, 2601, 651, 151))
        sold = paid.sell(40, 160)
        self.assertEqual(sold, Book(1301, 380, 920, 2601, 651, 151))
        closed = sold.fund("F", 2000, 8000, 30, 10)
        self.assertEqual(closed.book, Book(670, 390, 940, 2000, 500))
        self.assertEqual((closed.draw, closed.rationed, closed.interest, closed.repo_interest),
                         (-601, False, 30, 10))
        for book in (self.opening, opened.book, paid, sold, closed.book):
            self.assertEqual(book.deposits, book.loan)
            self.assertEqual(book.equity, 500)
            self.assertEqual(book.reserves - book.advance, 500)

    def test_fixed_stock_twins_and_reserve_floor(self):
        bitcoin = self.opening.fund("B", 5000, 20_000, 10, 0)
        fixed = self.opening.fund("K", 5000, 20_000, 10, 0)
        fiat = self.opening.fund("F", 5000, 20_000, 10, 0)
        self.assertEqual(bitcoin, fixed)
        self.assertEqual(bitcoin.book, Book(3190, 320, 490, 4000, 500))
        self.assertEqual(bitcoin.draw, 2000)
        self.assertTrue(bitcoin.rationed)
        self.assertEqual(fiat.book, Book(4190, 320, 490, 5000, 1250, 750))
        self.assertFalse(fiat.rationed)

    def test_collateral_and_capital_each_bind(self):
        collateral = self.opening.fund("F", 3000, 4501, 0, 0)
        self.assertEqual(collateral.book.loan, 2250)
        self.assertTrue(collateral.rationed)
        capital = self.opening.fund("F", 12_000, 30_000, 0, 0)
        self.assertEqual(capital.book.loan, 10_000)
        self.assertTrue(capital.rationed)

    def test_retention_caps_payout_and_survives_repayment(self):
        opened = self.opening.fund("F", 6301, 20_000, 100, 0, retain=True)
        self.assertEqual(opened.retained, 5)
        self.assertEqual(opened.book, Book(5401, 320, 575, 6301, 1576, 1076))
        self.assertEqual(opened.book.equity, 505)

        grown = opened.book.fund("F", 9000, 20_000, 40, 10, retain=True)
        self.assertEqual(grown.retained, 30)
        self.assertEqual(grown.book, Book(8060, 330, 575, 9000, 2250, 1750))
        self.assertEqual(grown.book.equity, 535)

        sold = grown.book.pay(10, 20, 30).sell(7, 13)
        closed = sold.fund("F", 2000, 20_000, 30, 10, retain=True)
        self.assertEqual(closed.retained, 0)
        self.assertEqual((closed.draw, closed.rationed), (-7000, False))
        self.assertEqual(closed.book, Book(990, 343, 632, 2000, 500))
        self.assertEqual(closed.book.equity, 535)

    def test_retained_earnings_support_next_draw_only(self):
        first = self.opening.fund("F", 12_000, 30_000, 300, 0, retain=True)
        self.assertTrue(first.rationed)
        self.assertEqual((first.book.loan, first.retained, first.book.equity), (10_000, 300, 800))
        second = first.book.fund("F", 12_000, 30_000, 40, 10, retain=True)
        self.assertFalse(second.rationed)
        self.assertEqual((second.book.loan, second.retained, second.book.equity), (12_000, 30, 830))

    def test_fixed_stock_reserve_floor_applies_to_deposits(self):
        opening = Book(1200, 320, 480, 2100, 500)
        bitcoin = opening.fund("B", 5000, 20_000, 10, 0, retain=True)
        fixed = opening.fund("K", 5000, 20_000, 10, 0, retain=True)
        self.assertEqual(bitcoin, fixed)
        self.assertTrue(fixed.rationed)
        self.assertEqual(fixed.retained, 0)
        self.assertEqual(fixed.book, Book(3190, 320, 490, 4100, 500))
        self.assertEqual(fixed.book.deposits, 4000)

    def test_long_growth_accounting(self):
        book = self.opening
        total_retained = 0
        for _ in range(200):
            target = book.loan + book.loan // 40
            result = book.fund("F", target, 2 * target, book.loan // 100,
                               book.advance // 200, retain=True)
            self.assertFalse(result.rationed)
            total_retained += result.retained
            book = result.book
            self.assertEqual(book.loan, target)
            self.assertEqual(book.loan - book.deposits, total_retained)
            self.assertEqual(book.equity, 500 + total_retained)
            self.assertEqual(book.reserves - book.advance, 500)
        self.assertGreater(book.loan, 20 * self.opening.equity)

    def test_contraction_cannot_spend_funds_twice_or_call_overhang(self):
        opening = Book(5, 995, 1000, 2000, 500)
        with_overhang = opening.fund("K", 2100, 100, 1, 0)
        self.assertEqual(with_overhang.book, Book(4, 995, 1001, 2000, 500))
        self.assertEqual(with_overhang.draw, 0)
        self.assertTrue(with_overhang.rationed)
        shrinking = opening.fund("K", 1000, 100, 1, 0)
        self.assertEqual(shrinking.book, Book(0, 995, 1001, 1996, 500))
        self.assertEqual(shrinking.draw, -4)
        self.assertTrue(shrinking.rationed)

    def test_zero_opening_does_not_manufacture_funds(self):
        empty = Book(0, 0, 0, 0, 0)
        for regime in "FBK":
            result = empty.fund(regime, 1, 20, 0, 0)
            self.assertEqual(result.book, empty)
            self.assertEqual(result.draw, 0)
            self.assertTrue(result.rationed)

    def test_failed_payments_and_bad_balances(self):
        with self.assertRaisesRegex(FundingError, "producer interest"):
            self.opening.fund("F", 5000, 20_000, 1201, 0)
        with self.assertRaisesRegex(FundingError, "repo interest"):
            self.opening.fund("F", 5000, 20_000, 10, 1)
        advanced = self.opening.fund("F", 2601, 8000, 0, 0).book
        with self.assertRaisesRegex(FundingError, "repo interest"):
            advanced.fund("F", 5000, 20_000, 700, 652)
        with self.assertRaisesRegex(FundingError, "net interest"):
            advanced.fund("F", 5000, 20_000, 5, 6)
        with self.assertRaisesRegex(ValueError, "advance"):
            advanced.fund("K", 2000, 8000, 0, 0)
        with self.assertRaisesRegex(ValueError, "regime"):
            self.opening.fund("FB", 2000, 8000, 0, 0)
        with self.assertRaises(ValueError):
            self.opening.fund("F", -1, 8000, 0, 0)
        with self.assertRaises(ValueError):
            self.opening.pay(0, 400, 801)
        with self.assertRaises(ValueError):
            self.opening.sell(321, 0)
        with self.assertRaises(ValueError):
            self.opening.sell(False, 0)
        with self.assertRaises(ValueError):
            Book(1200, 320, 480, 1999, 500)
        with self.assertRaises(FundingError):
            Book(1200, 320, 480, 2000, 499, 500)
        with self.assertRaises(FundingError):
            Book(1200, 320, 480, 2001, 499, 500)
        with self.assertRaisesRegex(FundingError, "collateral"):
            Book(1200, 320, 480, 2000, 1501, 1001)
        self.assertEqual(self.opening, Book(1200, 320, 480, 2000, 500))


if __name__ == "__main__":
    unittest.main()
