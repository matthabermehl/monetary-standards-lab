"""Exercise household stock and payment identities with synthetic integer ticks."""
import unittest

from studies.fit.transition import household


RULE = dict(housing_to_spending=12, mortgage_to_spending=1, interest_rate=.02,
            principal_rate=.10, deposit_to_spending=2.5)


class HouseholdTests(unittest.TestCase):
    def setUp(self):
        self.rule = household.HouseholdRule(**RULE)
        self.opening = household.open_balance(800, 100, self.rule)

    def test_opening_values_existing_housing_and_offsets_legacy_debt(self):
        self.assertEqual(self.opening.housing, 800)
        self.assertEqual(self.opening.principal, 100)
        self.assertEqual(self.opening.liability, self.opening.fund_asset)
        self.assertEqual(self.opening.fund_units, 100)
        self.assertEqual(self.opening.creditor_asset, 100)
        self.assertEqual(household.deposit_gap(120, 100, self.rule), 130)
        self.assertEqual(household.deposit_gap(300, 100, self.rule), -50)
        self.assertEqual(household.open_balance(40, 100, self.rule).principal, 40)
        self.assertEqual(household.open_balance(0, 100, self.rule).principal, 0)

    def test_service_uses_only_funded_cash_and_updates_both_claims(self):
        flow = household.service(self.opening, 30, self.rule, residential_value=750)
        self.assertEqual((flow.interest_paid, flow.principal_paid, flow.paid), (2, 10, 12))
        self.assertEqual(flow.cash_postings, (-12, 12))
        self.assertEqual(flow.balance, household.Balance(750, 90))
        self.assertEqual(flow.balance.fund_units, self.opening.fund_units - flow.principal_paid)
        self.assertEqual(flow.balance.fund_asset, 90)
        self.assertEqual(flow.balance.creditor_asset, 90)
        self.assertEqual(flow.balance.liability, 90)
        # Net worth includes the fund interest once. The payment of principal
        # preserves net worth, while interest moves it between households.
        lower_open = 30 + 800 - 100
        upper_open = 12 + 100
        lower_close = 30 - 12 + flow.balance.housing - flow.balance.liability
        upper_close = 12 + 12 + flow.balance.creditor_asset
        self.assertEqual(lower_close, lower_open - 50 - 2)
        self.assertEqual(upper_close, upper_open + 2)
        # Remarking the existing residential stock cannot change liquid authority or debt.
        other = household.service(self.opening, 30, self.rule, residential_value=0)
        self.assertEqual(other.cash_postings, flow.cash_postings)
        self.assertEqual(other.balance, flow.balance.remark(0))

    def test_zero_liquidity_keeps_arrears_and_next_payment_collects_once(self):
        first = household.service(self.opening, 0, self.rule)
        self.assertEqual(first.cash_postings, (0, 0))
        self.assertEqual(first.balance, household.Balance(800, 100, 10, 2))
        self.assertEqual(first.balance.liability, 102)
        self.assertEqual(first.balance.fund_units, 100)
        self.assertEqual(first.balance.fund_asset, first.balance.creditor_asset)
        second = household.service(first.balance, 21, self.rule)
        self.assertEqual((second.interest_due, second.principal_due), (4, 20))
        self.assertEqual((second.interest_paid, second.principal_paid), (4, 17))
        self.assertEqual(second.balance, household.Balance(800, 83, 3, 0))
        self.assertEqual(second.balance.creditor_asset, 83)
        self.assertEqual(second.balance.liability,
                         first.balance.liability + second.interest_accrued - second.paid)

    def test_unpaid_principal_is_not_added_to_mortgage_and_small_tail_clears(self):
        start = household.Balance(10, 3, 3, 0)
        self.assertEqual(household.service(start, 10, self.rule).balance.principal, 0)
        self.assertEqual(household.service(household.Balance(10, 1), 1, self.rule).paid, 1)
        self.assertEqual(household.service(household.Balance(10, 0), 1, self.rule).paid, 0)
        with self.assertRaises(ValueError):
            household.Balance(10, 3, 4)
        with self.assertRaises(ValueError):
            household.service(start, -1, self.rule)


if __name__ == '__main__':
    unittest.main()
