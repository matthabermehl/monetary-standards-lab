"""Trace the finite nonbank pool with hand-computed synthetic fixtures."""
from dataclasses import FrozenInstanceError, replace
import unittest
from unittest.mock import patch

from studies.fit.transition.household import HouseholdRule

from . import mortgage


RULE = HouseholdRule(12, 3, .013, .10, 2.5)


class MortgageTest(unittest.TestCase):
    def step(self, loan, **inputs):
        defaults = dict(price=100, available=5, liquid_low=0, liquid_high=0,
                        income=100, rate=.08, rule=RULE, demand=0)
        return mortgage.step(loan, **(defaults | inputs))

    def test_funded_purchase_settles_title_and_seller_proceeds(self):
        start = mortgage.opening(0, 0)
        receipt = self.step(start, liquid_low=40, liquid_high=160, demand=3)
        self.assertEqual((receipt.purchased, receipt.available, receipt.loan.owned), (2, 3, 2))
        self.assertEqual((receipt.originated, receipt.down_payment, receipt.payment), (160, 40, 40))
        self.assertEqual((receipt.loan.principal, receipt.loan.fund_asset), (160, 160))
        self.assertEqual((40 - receipt.payment, 160 + receipt.payment), (0, 200))
        self.assertEqual((receipt.interest, receipt.principal_paid, receipt.cash_out), (0, 0, 0))
        with self.assertRaises(FrozenInstanceError):
            receipt.loan.owned = 3

    def test_each_underwriting_and_market_limit_can_bind(self):
        start = mortgage.opening(0, 0)
        for change in ({'liquid_high': 79}, {'liquid_low': 19}, {'income': 25},
                       {'available': 0}, {'demand': 0}, {'originate': False}):
            with self.subTest(change=change):
                base = dict(liquid_low=20, liquid_high=80, demand=1)
                receipt = self.step(start, **(base | change))
                self.assertEqual((receipt.purchased, receipt.originated, receipt.payment), (0, 0, 0))
        cash = self.step(start, liquid_low=100, demand=1, originate=False)
        self.assertEqual((cash.purchased, cash.originated, cash.payment), (1, 0, 100))

    def test_only_existing_cash_and_service_are_available_for_a_draw(self):
        receipt = self.step(mortgage.opening(1, 50), liquid_low=26, liquid_high=74,
                            demand=1)
        self.assertEqual((receipt.interest, receipt.principal_paid), (1, 5))
        self.assertEqual((receipt.purchased, receipt.originated, receipt.payment), (1, 80, 26))
        self.assertEqual(receipt.loan.principal, 125)
        self.assertEqual(receipt.available + receipt.loan.owned, 6)

    def test_purchase_budget_caps_post_service_cash_without_locking_remaining_deposits(self):
        start = mortgage.opening(1, 50)
        available_cash = dict(liquid_low=106, liquid_high=74, demand=1)
        budgeted = self.step(start, **available_cash, purchase_budget=20)
        self.assertEqual((budgeted.purchased, budgeted.originated, budgeted.down_payment), (1, 80, 20))
        self.assertEqual((budgeted.payment, 106 - budgeted.payment), (26, 80))
        all_cash = self.step(start, **available_cash)
        self.assertEqual((all_cash.purchased, all_cash.originated, all_cash.down_payment), (1, 0, 100))
        no_budget = self.step(start, **available_cash, purchase_budget=0)
        self.assertEqual((no_budget.purchased, no_budget.originated, no_budget.payment), (0, 0, 6))

    def test_cash_out_is_funded_and_constrained_by_liquidity_equity_and_income(self):
        start = mortgage.opening(1, 60)
        for change, draw in (({}, 26), ({'liquid_high': 3}, 10), ({'income': 20}, 4),
                             ({'price': 50}, 0), ({'refinance': False}, 0),
                             ({'liquid_low': 107}, 0)):
            with self.subTest(change=change):
                receipt = self.step(start, **(dict(liquid_low=7, liquid_high=50) | change))
                self.assertEqual((receipt.interest, receipt.principal_paid), (1, 6))
                self.assertEqual((receipt.cash_out, receipt.originated, receipt.payment), (draw, 0, 7 - draw))
                self.assertEqual((receipt.loan.principal, receipt.loan.owned), (54 + draw, 1))
        unfunded = self.step(start, liquid_low=6)
        self.assertEqual((unfunded.cash_out, unfunded.loan.principal_arrears), (0, 1))

    def test_arrears_cure_and_interest_is_simple_at_current_rate(self):
        start = mortgage.opening(2, 100)
        first = self.step(start)
        second = self.step(first.loan, liquid_low=3, demand=1, liquid_high=500, rate=.12)
        self.assertEqual((second.interest, second.principal_paid, second.payment), (3, 0, 3))
        self.assertEqual((second.loan.principal, second.loan.principal_arrears,
                          second.loan.interest_arrears, second.loan.delinquent_quarters), (100, 20, 2, 2))
        self.assertEqual(second.purchased, 0)
        cured = self.step(second.loan, liquid_low=34, refinance=False)
        self.assertEqual((cured.interest, cured.principal_paid, cured.payment), (4, 30, 34))
        self.assertEqual(cured.loan, mortgage.opening(2, 70))
        tail = self.step(mortgage.opening(1, 1), liquid_low=1, refinance=False)
        self.assertEqual((tail.payment, tail.loan.principal, tail.loan.owned), (1, 0, 1))

    def test_foreclosure_writes_off_only_the_unrecovered_claim(self):
        loan = mortgage.opening(2, 200)
        for _ in range(2):
            prior = self.step(loan, price=60, demand=1)
            self.assertFalse(prior.defaulted)
            loan = prior.loan
        receipt = self.step(loan, price=60, demand=1)
        self.assertTrue(receipt.defaulted)
        self.assertEqual((receipt.foreclosed, receipt.recovery, receipt.loss), (2, 120, 92))
        self.assertEqual((receipt.payment, receipt.cash_out, receipt.originated, receipt.purchased), (0, 0, 0, 0))
        self.assertEqual((receipt.loan, receipt.available), (mortgage.opening(0, 0), 7))
        self.assertEqual(receipt.recovery + receipt.loss, loan.fund_asset + receipt.interest_accrued)

    def test_foreclosure_returns_borrower_equity_only_when_funded(self):
        first = self.step(mortgage.opening(1, 20))
        second = self.step(first.loan)
        waiting = self.step(second.loan, liquid_high=79)
        self.assertEqual((waiting.defaulted, waiting.foreclosed, waiting.payment), (False, 0, 0))
        final = self.step(waiting.loan, liquid_high=80)
        self.assertEqual((final.defaulted, final.foreclosed, final.recovery, final.loss), (True, 1, 20, 0))
        self.assertEqual((final.surplus, final.payment, final.available), (80, -80, 6))

    def test_invariant_violations_are_rejected(self):
        with self.assertRaises(ValueError):
            mortgage.opening(0, 1)
        with self.assertRaises(ValueError):
            replace(mortgage.opening(1, 1), principal_arrears=2, delinquent_quarters=1)
        with self.assertRaises(ValueError):
            replace(mortgage.opening(1, 1), interest_arrears=1)
        for invalid in (dict(price=0), dict(available=-1), dict(rate=float('nan')),
                        dict(demand=1.5), dict(liquid_high=-1), dict(liquid_low=True),
                        dict(purchase_budget=-1)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.step(mortgage.opening(1, 0), **invalid)


    def test_reconciliation_rejects_faulty_purchase_postings(self):
        for faulty in ((1, 100, 0), (1, 0, 100), (1, 80, 19), (2, 80, 20)):
            with self.subTest(faulty=faulty), patch.object(mortgage, '_purchase', return_value=faulty):
                with self.assertRaisesRegex(ArithmeticError, 'does not reconcile'):
                    self.step(mortgage.opening(0, 0), liquid_low=100, liquid_high=80,
                              demand=1, purchase_budget=20)


if __name__ == '__main__':
    unittest.main()
