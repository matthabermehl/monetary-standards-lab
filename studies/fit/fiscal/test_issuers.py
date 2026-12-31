"""Exact synthetic issuer accounting; no historical fit claim."""
import unittest

from studies.fit.growing.credit import FundingError
from studies.fit.public import bonds
from studies.fit.fiscal import issuers


class IssuersTest(unittest.TestCase):
    def test_inherited_stock_rolls_without_matching_liquid_deposits(self):
        state = issuers.State(
            bonds.State(bonds=(bonds.Bond('domestic', 900, 0, 1),
                               bonds.Bond('foreign', 100, 0, 1))),
            bonds.State(bonds=(bonds.Bond('domestic', 500, 0, 1),)))
        result = issuers.settle(state, federal_revenue=0, provincial_revenue=0,
            federal_requested=0, provincial_requested=0, domestic_cash=0,
            foreign_bid=0, rate=.03, inflation=.02, year=1997, quarter=1,
            primary=False)
        self.assertEqual((result.issued, result.matured, result.state.principal),
                         (1500, 1500, 1500))
        self.assertEqual((result.domestic_delta, result.foreign_delta, result.reserve_delta),
                         (0, 0, 0))
        self.assertEqual(result.state.provincial.central_principal, 0)

    def test_refusal_is_service_failure_without_backstop(self):
        state = issuers.State(bonds.State(bonds=(bonds.Bond('foreign', 100, 0, 1),)))
        args = dict(federal_revenue=0, provincial_revenue=0, federal_requested=0,
                    provincial_requested=0, domestic_cash=0, foreign_bid=0,
                    rate=.03, inflation=.02, year=1997, quarter=1)
        with self.assertRaises(FundingError):
            issuers.settle(state, **args, foreign_bids=False)
        with self.assertRaisesRegex(FundingError, "^federal debt service"):
            issuers.settle(state, **args, rollover_bps=0)
        with self.assertRaisesRegex(FundingError, "^provincial debt service"):
            issuers.settle(issuers.State(provincial=state.federal), **args, rollover_bps=0)
        self.assertEqual(state.principal, 100)

    def test_opening_ladders_preserve_each_holder_and_central_counterpart(self):
        state = issuers.opening(federal_face=1003, provincial_face=507,
            federal_coupon=.06, provincial_coupon=.08,
            federal_domestic_bps=6000, federal_central_bps=1000,
            provincial_domestic_bps=7000, quarters=7)
        self.assertEqual((state.federal.principal, state.provincial.principal), (1003, 507))
        self.assertEqual(state.central_principal, 100)
        self.assertEqual(state.provincial.central_principal, 0)
        self.assertEqual(state.reserve_counterpart, 100)
        self.assertEqual({b.maturity for b in state.federal.bonds}, set(range(1, 8)))
        self.assertEqual(sum(b.principal for b in state.federal.bonds if b.holder=='domestic'), 601)

    def test_grant_is_mandatory_transfer_and_not_consolidated_spending(self):
        result = issuers.settle(issuers.State(), federal_revenue=30,
            provincial_revenue=10, federal_requested=10, provincial_requested=30,
            grant=20, domestic_cash=0, foreign_bid=0, rate=.03, inflation=.02,
            year=1997, quarter=1)
        self.assertEqual((result.spending, result.revenue, result.unfunded), (40, 40, 0))
        self.assertEqual((result.federal.spending, result.provincial.revenue), (30, 30))
        self.assertEqual(result.state.cash, 0)
        with self.assertRaises(FundingError):
            issuers.settle(issuers.State(), federal_revenue=0, provincial_revenue=10,
                federal_requested=0, provincial_requested=0, grant=20,
                domestic_cash=0, foreign_bid=0, rate=.03, inflation=.02,
                year=1997, quarter=1)

    def test_coupons_cash_and_reserve_identities_with_central_roll(self):
        old = issuers.State(bonds.State(bonds=(bonds.Bond('domestic', 90, .04, 1),
                    bonds.Bond('central', 10, .4, 1)), central_equity=2),
                    bonds.State(bonds=(bonds.Bond('foreign', 80, .05, 1),)))
        result = issuers.settle(old, federal_revenue=5, provincial_revenue=3,
            federal_requested=2, provincial_requested=2, domestic_cash=0,
            foreign_bid=0, rate=.03, inflation=.02, year=1997, quarter=1)
        self.assertEqual((result.matured, result.issued_central, result.interest,
                          result.remittance), (180, 9, 2, 2))
        self.assertEqual(result.state.cash - old.cash + result.spending - result.revenue
                         + result.domestic_delta + result.foreign_delta, result.reserve_delta)
        self.assertEqual(result.state.central_principal-old.central_principal,
                         result.reserve_delta+result.state.central_equity-old.central_equity)
        self.assertEqual(result.state.reserve_counterpart,
                         result.state.central_principal-result.state.central_equity)

    def test_common_foreign_cash_cannot_be_spent_twice(self):
        result = issuers.settle(issuers.State(), federal_revenue=0,
            provincial_revenue=0, federal_requested=100, provincial_requested=100,
            domestic_cash=0, foreign_bid=80, rate=.03, inflation=.02,
            year=1997, quarter=1, primary=False)
        self.assertEqual((result.spending, result.issued_foreign), (80, 80))
        self.assertEqual((result.federal.spending, result.provincial.spending), (40, 40))

    def test_no_new_provincial_central_holdings_and_cap_retained(self):
        result = issuers.settle(issuers.State(), federal_revenue=0,
            provincial_revenue=0, federal_requested=100, provincial_requested=100,
            domestic_cash=0, foreign_bid=180, rate=.03, inflation=.02,
            year=1997, quarter=1)
        self.assertEqual(result.provincial.issued_central, 0)
        self.assertLessEqual(result.federal.issued_central*10000,
                             result.federal.issued*1000)
        with self.assertRaises(ValueError):
            issuers.State(provincial=bonds.State(bonds=(bonds.Bond('central', 1, 0, 1),)))

    def test_partial_renewal_needs_funded_net_principal_and_coupon(self):
        old = issuers.State(provincial=bonds.State(
            bonds=(bonds.Bond('domestic', 100, .04, 1),)))
        args = dict(federal_revenue=0, provincial_revenue=50,
                    federal_requested=0, provincial_requested=0, domestic_cash=0,
                    foreign_bid=0, rate=.03, inflation=.02, year=1997, quarter=1,
                    rollover_bps=5000, primary=False)
        # Fifty principal ticks can renew, but the separate coupon still needs cash.
        with self.assertRaises(FundingError):
            issuers.settle(old, **args)
        paid = issuers.settle(old, **(args | {'provincial_revenue': 51}))
        self.assertEqual((paid.matured, paid.issued, paid.interest,
                          paid.domestic_delta, paid.state.principal), (100, 50, 1, 51, 50))

    def test_independent_treasury_cash_and_next_quarter_remittance(self):
        old = issuers.State(bonds.State(cash=30, central_equity=2),
                            bonds.State(bonds=(bonds.Bond('domestic', 100, .08, 2),)))
        args = dict(federal_revenue=0, provincial_revenue=2,
                    federal_requested=0, provincial_requested=0, domestic_cash=0,
                    foreign_bid=0, rate=.03, inflation=.02, year=1997, quarter=1,
                    primary=False)
        first = issuers.settle(old, **args)
        self.assertEqual((first.state.federal.cash, first.state.provincial.cash,
                          first.remittance, first.interest), (32, 0, 2, 2))
        second = issuers.settle(first.state, **(args | {'quarter': 2}))
        self.assertEqual((second.state.federal.cash, second.state.provincial.principal,
                          second.remittance), (32, 100, 0))
        with self.assertRaises(FundingError):
            issuers.settle(old, **(args | {'provincial_revenue': 0}))

    def test_domestic_new_cash_bid_scales_with_whole_available_pool(self):
        result = issuers.settle(issuers.State(), federal_revenue=0,
            provincial_revenue=0, federal_requested=100, provincial_requested=0,
            domestic_cash=10000, foreign_bid=0, rate=.03, inflation=.02,
            year=1997, quarter=1, primary=False)
        self.assertEqual((result.spending, result.domestic_delta), (100, -100))

    def test_unrenewable_central_stock_has_no_unconditional_rollover(self):
        old = issuers.State(bonds.State(bonds=(bonds.Bond('central', 100, 0, 1),)))
        with self.assertRaises(FundingError):
            issuers.settle(old, federal_revenue=0, provincial_revenue=0,
                federal_requested=0, provincial_requested=0, domestic_cash=0,
                foreign_bid=0, rate=.03, inflation=.02, year=1997, quarter=1)


if __name__ == '__main__':
    unittest.main()
