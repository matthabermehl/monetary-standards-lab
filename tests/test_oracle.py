"""Independent expected values for the hand checks in docs/CREDIT.md."""

import unittest
from fractions import Fraction as F
from itertools import product

from tools.oracle import capped_balance, ledger, payment_capacity, quote_surplus


def resolution(rows):
    closing, = (r for r in rows if r.closure)
    return closing.quarter, closing.saver, closing.write_off, closing.closure


class LoanExamples(unittest.TestCase):
    def test_published_table(self):
        cases = [
            ("level", 40, (16, 320, 680, "default")),
            ("cap", 40, (40, 910, 90, "expiry")),
            ("cap", 60, (44, 1000, 0, "repaid")),
            ("share", 40, (40, 1000, 0, "repaid")),
        ]
        for contract, term, expected in cases:
            with self.subTest(contract=contract, term=term):
                self.assertEqual(resolution(ledger(contract, expiry=term)), expected)

    def test_arrears_are_already_in_principal(self):
        level = ledger("level")
        self.assertEqual((level[15].arrears, level[15].principal_left), (70, 695))
        self.assertEqual((level[16].arrears, level[16].payment), (80, 15))
        rescued = ledger("level", threshold=4)
        self.assertEqual(rescued[16].principal_left, 680)
        self.assertEqual((rescued[17].payment, rescued[17].arrears), (105, 0))
        self.assertEqual(resolution(rescued), (40, 1000, 0, "repaid"))
        # At exactly four missed instalments the inclusive threshold triggers.
        self.assertEqual(resolution(ledger("level", threshold=4, path="permanent")),
                         (18, 350, 650, "default"))

    def test_permitted_reductions_and_last_payment(self):
        cap, share = ledger("cap", expiry=60), ledger("share")
        for rows in (cap, share):
            self.assertEqual([r.payment for r in rows[9:17]], [F("13.75")] * 8)
            self.assertFalse(any(r.arrears for r in rows))
        self.assertEqual([r.payment for r in share[17:25]], [F("36.25")] * 8)
        self.assertEqual([r.payment for r in cap[17:25]], [25] * 8)
        self.assertEqual((cap[40].principal_left, cap[44].payment), (90, 15))

    def test_persistent_and_temporary_income_loss(self):
        for contract in ("share", "cap"):
            for path, term, expected in [
                ("no_rebound", 40, (40, 910, 90, "expiry")),
                ("no_rebound", 60, (44, 1000, 0, "repaid")),
                ("permanent", 40, (40, 640, 360, "expiry")),
                ("permanent", 60, (60, 915, 85, "expiry")),
            ]:
                with self.subTest(contract=contract, path=path, term=term):
                    self.assertEqual(resolution(ledger(contract, path=path, expiry=term)), expected)

    def test_funded_accounts_and_ticks_in_every_quarter(self):
        terms = [("level", 40), ("cap", 40), ("cap", 60), ("share", 40), ("share", 60)]
        paths = {"rebound": 6000, "no_rebound": 5640, "permanent": 3660}
        for (contract, expiry), path, threshold in product(terms, paths, (3, 4)):
            with self.subTest(contract=contract, expiry=expiry, path=path, threshold=threshold):
                rows = ledger(contract, expiry=expiry, threshold=threshold, path=path)
                self.assertEqual([r.quarter for r in rows], list(range(61)))
                self.assertEqual((rows[0].payroll, rows[0].saver, rows[0].seller,
                                  rows[0].borrower, rows[0].principal_left),
                                 (paths[path], 0, 1000, 0, 1000))
                self.assertEqual((rows[-1].payroll, rows[-1].principal_left), (0, 0))
                self.assertEqual(sum(bool(r.closure) for r in rows), 1)
                for prev, r in zip(rows, rows[1:]):
                    balances = (r.payroll, r.saver, r.seller, r.borrower)
                    self.assertEqual(sum(balances), 1000 + paths[path])
                    self.assertEqual(r.borrower, 0)
                    self.assertEqual(prev.payroll - r.payroll, r.earnings)
                    self.assertEqual(r.saver - prev.saver, r.payment)
                    self.assertEqual(r.seller - prev.seller, r.spending)
                    self.assertGreaterEqual(r.spending, 40)
                    self.assertEqual(prev.principal_left, r.payment + r.write_off + r.principal_left)
                    for x in (*balances, r.payment, r.spending, r.write_off, r.principal_left, r.arrears):
                        self.assertGreaterEqual(x, 0)
                        self.assertIsInstance(x, F)
                        self.assertEqual((100 * x).denominator, 1)


class AnalyticExamples(unittest.TestCase):
    def test_negative_amortization_and_smaller_advance(self):
        rate, payment = F(1, 100), 9
        self.assertEqual(capped_balance(1000, rate, payment), (1001, True))
        self.assertEqual(capped_balance(900, rate, payment), (900, False))
        self.assertEqual(capped_balance(800, rate, payment), (799, False))
        self.assertEqual(capped_balance(1, rate, payment), (0, False))
        self.assertEqual(payment_capacity(25, 0, 40), 1000)
        largest = payment_capacity(payment, rate, 40)
        self.assertEqual(largest, 900 * (1 - F(100, 101) ** 40))
        self.assertLess(largest, 900)
        for _ in range(40):
            largest = largest * (1 + rate) - payment
        self.assertEqual(largest, 0)

    def test_quote_covers_servicing_cost_in_both_states(self):
        self.assertEqual(quote_surplus(1200), F("-0.20"))
        self.assertEqual(quote_surplus(1225), F("0.025"))
        viable = [bp for bp in range(-200, 3001, 25) if quote_surplus(bp) >= 0]
        self.assertEqual(min(viable), 1225)


if __name__ == "__main__":
    unittest.main()
