"""Independent cash-flow cases for the retrospective five-firm diagnostic."""
from dataclasses import FrozenInstanceError, replace
import unittest

from studies.fit.growing.credit import FundingError
from .bank import Book, spread


class BankTests(unittest.TestCase):
    def opening(self):
        return Book((100, 100, 100, 100, 100), 200, 300,
                    (200, 200, 200, 200, 200), 100)

    def fund(self, book, targets=(200,)*5, regime="F", **kw):
        return book.fund(regime, targets, (20000,)*5, 0., 0., **kw)

    def identities(self, before, result):
        after = result.book
        self.assertEqual(after.loan, before.loan + result.draw - sum(result.losses))
        self.assertEqual(result.draw, sum(result.changes))
        self.assertEqual(result.interest, sum(result.paid))
        margin = result.interest - result.repo_interest
        self.assertEqual(after.deposits, before.deposits + result.draw - result.retained
                         - min(0, margin))
        self.assertEqual(after.equity, before.equity - sum(result.losses) + result.retained
                         + min(0, margin))
        self.assertEqual(after.reserves-after.advance, before.reserves-before.advance)

    def test_unwanted_debt_overhang_is_not_credit_rationing(self):
        book = self.opening()
        result = self.fund(book, targets=(0,)*5)
        self.assertFalse(result.rationed)
        self.assertEqual(result.collateral_shortfall, (0,)*5)
        self.assertEqual(result.bank_shortfall, (0,)*5)
        tight = book.fund("F", (240,)*5, (420,)*5, 0., 0.)
        self.assertEqual(tight.collateral_shortfall, (30,)*5)
        self.assertEqual(tight.bank_shortfall, (0,)*5)
        self.assertTrue(tight.rationed)

    def test_closing_advance_requires_eligible_collateral(self):
        thin = Book((1, 0, 0, 0, 0), 0, 0, (2, 0, 0, 0, 0), 0)
        with self.assertRaisesRegex(FundingError, "closing advance"):
            thin.fund("F", (0,)*5, (0,)*5, 0., 0.)

    def test_partial_coupon_default_exact_loss_and_preserved_households(self):
        before = Book((3, 100, 100, 100, 100), 200, 300, (100,)*5, 600)
        result = before.fund("F", (100,)*5, (20000,)*5, .4641, 0.)
        # 1.4641 == 1.1**4: coupon 10, mandatory principal 1.
        self.assertEqual(result.due, (10,)*5)
        self.assertEqual(result.paid, (3, 10, 10, 10, 10))
        self.assertEqual(result.defaults, (True, False, False, False, False))
        self.assertEqual(result.losses, (100, 0, 0, 0, 0))
        self.assertEqual(result.book.cash, (0, 90, 90, 90, 90))
        self.assertEqual((result.book.low, result.book.high), (200, 343))
        self.identities(before, result)

    def test_mandatory_service_precedes_refinance_and_lower_target_keeps_cash(self):
        before = Book((9, 100, 100, 100, 100), 0, 0, (1000,)*5, 500)
        result = self.fund(before, targets=(2000, 0, 1000, 1000, 1000))
        self.assertTrue(result.defaults[0])
        self.assertEqual(result.losses[0], 991)
        self.assertEqual(result.book.cash[1], 90)
        self.assertEqual(result.book.debt[1], 990)

    def test_loss_spills_to_healthy_credit_and_spread(self):
        healthy = Book((20,)*5, 400, 500, (200,)*5, 240)
        stressed = replace(healthy, cash=(0, 40, 20, 20, 20))
        normal = self.fund(healthy, targets=(400,)*5)
        loss = self.fund(stressed, targets=(400,)*5)
        self.assertEqual(loss.losses, (200, 0, 0, 0, 0))
        self.assertLess(loss.book.debt[2], normal.book.debt[2])
        self.assertGreater(loss.spread, normal.spread)
        self.assertEqual(loss.spread, spread(loss.book))
        self.identities(stressed, loss)

    def test_equal_claims_have_no_index_priority_and_permutation_equivariance(self):
        before = self.opening()
        result = self.fund(before, targets=(401,)*5, regime="K")
        self.assertEqual(len(set(result.changes)), 1)
        order = (3, 0, 4, 2, 1)
        targets = (300, 400, 500, 600, 700)
        first = self.fund(before, targets=targets, regime="K")
        second = self.fund(before, targets=tuple(targets[i] for i in order), regime="K")
        self.assertEqual(second.changes, tuple(first.changes[i] for i in order))
        self.identities(before, result)

    def test_reserve_twins_fiat_and_retention(self):
        before = replace(self.opening(), reserves=125)
        fixed = self.fund(before, targets=(1000,)*5, regime="B")
        self.assertEqual(fixed, self.fund(before, targets=(1000,)*5, regime="K"))
        fiat = self.fund(before, targets=(1000,)*5)
        self.assertGreater(fiat.book.loan, fixed.book.loan)
        self.assertLessEqual(fixed.book.deposits, 8*fixed.book.reserves)
        self.assertEqual(fiat.book.advance, max(0, (fiat.book.loan+3)//4-125))
        result = before.fund("F", (1000,)*5, (20000,)*5, .4641, 0., retain=True)
        self.assertGreater(result.retained, 0)
        self.identities(before, result)

    def test_bank_failure_and_negative_equity_are_explicit(self):
        insolvent = Book((100,)*5, 500, 500, (100,)*5, 0)
        self.assertEqual(insolvent.equity, -1000)
        with self.assertRaisesRegex(FundingError, "bank failure.*equity"):
            self.fund(insolvent)
        before = Book((0, 100, 100, 100, 100), 1, 0, (100,)*5, 0)
        with self.assertRaisesRegex(FundingError, "bank failure.*loss"):
            self.fund(before)

    def test_issuer_coupon_and_negative_margin_hit_equity_without_haircut(self):
        # Annual gross 1.4641 yields an exact 10% quarterly coupon.
        before = Book((0,)*5, 0, 0, (100,)*5, 1000, 100)
        result = before.fund("F", (0,)*5, (0,)*5, .4641, 0.)
        self.assertEqual(result.losses, (100,)*5)
        self.assertEqual((result.interest, result.repo_interest), (0, 10))
        self.assertEqual((result.book.low, result.book.high), (10, 0))
        self.assertEqual(result.book.equity, before.equity-510)
        self.identities(before, result)
        with self.assertRaisesRegex(FundingError, "fixed-stock"):
            before.fund("B", (0,)*5, (0,)*5, 0., 0.)

    def test_exact_amortization_boundary_collateral_and_spread(self):
        before = Book((1, 2, 0, 0, 0), 0, 0, (101, 101, 0, 0, 0), 100)
        result = self.fund(before, targets=(101,)*5)
        self.assertEqual(result.defaults, (True, False, False, False, False))
        self.assertEqual(result.losses, (100, 0, 0, 0, 0))
        self.assertEqual(result.changes[:2], (-1, 0))
        self.assertEqual(result.book.cash[:2], (0, 2))
        self.identities(before, result)
        capped = before.fund("F", (1000,)*5, (0, 202, 0, 0, 0), 0., 0.)
        self.assertEqual(capped.book.debt, (0, 101, 0, 0, 0))
        for equity, expected in ((250, .015), (125, .045), (50, .063)):
            book = Book((0,)*5, 500, 500, (200,)*5, equity)
            self.assertAlmostEqual(spread(book), expected)

    def test_zero_immutable_and_deliberately_corrupt_inputs(self):
        empty = Book((0,)*5, 0, 0, (0,)*5, 0)
        self.assertEqual(self.fund(empty, targets=(0,)*5).book, empty)
        with self.assertRaises(FrozenInstanceError):
            empty.low = 1
        for cash in ((0,)*4, [0]*5, (False, 0, 0, 0, 0), (-1, 0, 0, 0, 0)):
            with self.assertRaises(ValueError):
                Book(cash, 0, 0, (0,)*5, 0)
        for rates in ((float("nan"), 0.), (0., -1.), (-.1, 0.)):
            with self.assertRaises(ValueError):
                empty.fund("F", (0,)*5, (0,)*5, *rates)


if __name__ == "__main__":
    unittest.main()
