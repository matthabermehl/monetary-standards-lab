import unittest

from studies.fit.fiscal import issuers
from studies.fit.growing.credit import FundingError
from studies.fit.public import bonds
from studies.fit.rolling import finance, finance_accounts as account, finance_sources


class FinanceRulesTests(unittest.TestCase):
    def setUp(self):
        self.inputs = dict(federal_revenue=100, provincial_revenue=90,
                           federal_requested=10, provincial_requested=20, domestic_cash=10_000,
                           foreign_bid=0, rate=0.02, inflation=0.02, year=2007, quarter=1,
                           grant=5, primary=False)

    def test_surplus_can_support_funded_gross_issue_and_asset_purchase(self):
        state = issuers.State(federal=bonds.State(
            bonds=(bonds.Bond("domestic", 50, 0, 1),)))
        rules = (finance.Rule(maturity=7, asset_purchase=20, gross_issuance_goal=20), finance.Rule(12))
        pair = finance.settle(state, rules, (13, 19), **self.inputs)
        self.assertEqual(pair.federal.auction.issued, 20)
        self.assertEqual(pair.federal.auction.matured, 50)
        self.assertEqual(pair.state.federal.cash, 37)
        self.assertEqual(pair.state.federal.principal, 20)
        self.assertEqual(pair.state.federal.bonds[0].maturity, 8)
        self.assertEqual(pair.federal.operating_paid, 13)
        self.assertEqual(pair.federal.asset_purchase, 20)
        self.assertEqual(pair.state.provincial.cash, 76)

    def test_no_bids_does_not_fund_asset_and_issuance_targets(self):
        args = self.inputs | {"federal_revenue": 15, "domestic_cash": 0}
        pair = finance.settle(issuers.State(), (finance.Rule(asset_purchase=7, gross_issuance_goal=40),
                                                finance.Rule()), (15, 20), **args)
        self.assertEqual(pair.federal.asset_purchase, 0)
        self.assertEqual(pair.federal.unmet_gross_goal, 40)
        self.assertEqual(pair.state.federal.cash, 0)
        self.assertEqual(pair.federal.auction.issued, 0)

    def test_failed_federal_grant_does_not_access_provincial_cash(self):
        inputs = self.inputs | {"federal_revenue": 0, "domestic_cash": 0}
        state = issuers.State(provincial=bonds.State(cash=400))
        rules = (finance.Rule(), finance.Rule())
        with self.assertRaisesRegex(FundingError, "federal mandatory spending"):
            finance.settle(state, rules, (15, 20), **inputs)
        self.assertEqual(state.provincial.cash, 400)

    def test_independent_maturities_and_shared_foreign_bid(self):
        inputs = self.inputs | {"federal_revenue": 5, "provincial_revenue": 0,
                                 "domestic_cash": 0, "foreign_bid": 18}
        pair = finance.settle(issuers.State(), (finance.Rule(7), finance.Rule(12)), (15, 20), **inputs)
        self.assertEqual(pair.federal.auction.issued + pair.provincial.auction.issued, 18)
        self.assertEqual((pair.federal.operating_paid, pair.provincial.operating_paid), (12, 16))
        self.assertEqual(pair.state.federal.bonds[0].maturity, 8)
        self.assertEqual(pair.state.provincial.bonds[0].maturity, 13)

    def test_reference_payment_refund_remains_with_issuer(self):
        state = issuers.State()
        original = issuers.settle(state, **self.inputs)
        pair = finance.settle(state, (finance.Rule(), finance.Rule()), (13, 19), **self.inputs)
        self.assertEqual(pair.state.federal.cash, original.federal.state.cash + 2)
        self.assertEqual(pair.state.provincial.cash, original.provincial.state.cash + 1)
        self.assertEqual(pair.state.federal.principal, original.federal.state.principal)
        self.assertEqual(pair.state.provincial.principal, original.provincial.state.principal)


class FinanceAccountsTests(unittest.TestCase):
    def test_cash_financing_can_increase_with_an_operating_surplus(self):
        old, now = "1997-Q1", "1997-Q2"
        book = {"federal": {old: 100, now: 101}}
        p = {"federal_" + name: {now: value} for name, value in (
            ("net_lending", 2), ("interest", 6), ("asset_transactions", 8),
            ("liability_transactions", 7), ("deposits_transactions", 1),
            ("bond_transactions", 3), ("financial_account_net_lending", 1))}
        p["federal_asset_book"] = {old: 50, now: 55}
        p["federal_liability_book"] = {old: 105, now: 115}
        p["issue_federal"] = {now: 18}
        p["retire_federal"] = {now: 15}
        p["net_issue_federal"] = {now: 3}
        b = account.bridge(p, book, "federal", old, now)
        self.assertEqual((b.primary_net_lending, b.borrowing_discrepancy), (8, 1))
        self.assertEqual((b.gross_bond_issues, b.bond_other_changes), (18, -2))
        self.assertEqual((b.asset_other_changes, b.liabilities_other_changes), (-3, 3))
        p["federal_financial_account_net_lending"][now] = 2
        with self.assertRaisesRegex(ValueError, "invalid financial accounting identity"):
            account.bridge(p, book, "federal", old, now)

    def test_pension_funds_keep_separate_flows(self):
        q = "1997-Q1"
        p = {}
        for plan, payments, benefits, income, contributions in (
                ("cpp", 12, 10, 3, 11), ("qpp", 7, 6, 1, 4)):
            for k, a in dict(expenditure=payments, benefits=benefits, investment_income=income,
                             contributions=contributions, revenue=contributions + income).items():
                p[plan + "_" + k] = {q: a}
        self.assertEqual(account.pension(p, "cpp", q).balance, 2)
        self.assertEqual(account.pension(p, "qpp", q).balance, -2)
        flows = tuple(account.pension(p, plan, q) for plan in account.PENSIONS)
        p["social_security_asset_transactions"] = {q: 9}
        p["social_security_liability_transactions"] = {q: 9}
        p["social_security_financial_account_net_lending"] = {q: 0}
        account.pension_reconciliation(p, q, flows)
        p["social_security_asset_transactions"][q] = 10
        with self.assertRaisesRegex(ValueError, "financial account does not reconcile"):
            account.pension_reconciliation(p, q, flows)
        p["social_security_financial_account_net_lending"][q] = 1
        with self.assertRaisesRegex(ValueError, "CPP and QPP balances do not reconcile"):
            account.pension_reconciliation(p, q, flows)
        p["qpp_revenue"][q] = 6
        with self.assertRaisesRegex(ValueError, "qpp income or benefit coverage"):
            account.pension(p, "qpp", q)


class SourceTests(unittest.TestCase):
    def test_observation_end_bounds_are_distinct(self):
        requests = finance_sources.requests()
        regular = requests["development"][0]
        archived = requests["development-issuance"][0]
        self.assertIn("endReferencePeriod=2019-07-01", regular)
        self.assertIn("endReferencePeriod=2017-10-01", archived)
        self.assertIn("endReferencePeriod=2013-10-01", requests["training"][0])
        self.assertIn("endReferencePeriod=2014-10-01", requests["bridge"][0])

    def test_reject_future_observation_within_archived_series(self):
        spec = finance_sources.SERIES[0]
        bounds = ("2019-07-01", "2019-07-01")
        obs = dict(refPer="2019-07-01", refPerRaw="2019-09-01", refPer2=None, refPerRaw2=None,
                   frequencyCode=9, scalarFactorCode=6, securityLevelCode=0, statusCode=0, value=100,
                   releaseTime="2019-11-29T08:30:00")
        row = dict(vectorId=spec.vector, productId=str(spec.pid), coordinate=spec.coordinate,
                   vectorDataPoint=[obs])
        self.assertEqual(finance_sources.extract([row], (spec,), bounds),
                         {spec.name: {"2019-Q3": 100}})
        obs["refPer"] = "2019-10-01"
        with self.assertRaisesRegex(ValueError, "unexpected reference date"):
            finance_sources.extract([row], (spec,), bounds)


if __name__ == "__main__":
    unittest.main()
