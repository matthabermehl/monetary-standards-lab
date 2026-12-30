"""Quarterly fiscal settlement against independently specified cash flows."""

import unittest
from fractions import Fraction

from studies.fit.growing.credit import FundingError
from studies.fit.public.bonds import Bid, Bond, State, market_bid, primary_bps_for, settle


class BondsTest(unittest.TestCase):
    def test_only_unlocked_eligible_bids_finance_discretionary_spending(self):
        result = settle(
            State(), revenue=50, requested=200, domestic_cash=30, foreign_cash=80,
            rate=.04, domestic_bid=Bid(100, .03), foreign_bid=Bid(100, .05),
        )
        self.assertEqual(
            (result.spending, result.unfunded, result.domestic_delta,
             result.foreign_delta, result.reserve_delta, result.state.principal),
            (80, 120, -30, 0, 0, 30),
        )

    def test_routine_purchase_is_bounded_by_market_and_absolute_limit(self):
        result = settle(
            State(), revenue=0, requested=1000, domestic_cash=60, foreign_cash=20,
            rate=.04, domestic_bid=Bid(80), foreign_bid=Bid(20),
            primary_bps=2000, primary_limit=12,
        )
        self.assertEqual(
            (result.spending, result.issued_domestic, result.issued_foreign,
             result.issued_central, result.reserve_delta, result.state.principal),
            (92, 60, 20, 12, 12, 92),
        )
        no_bids = settle(
            State(), revenue=0, requested=1000, domestic_cash=200, foreign_cash=200,
            rate=.04, primary_bps=2000, primary_limit=1000,
        )
        self.assertEqual((no_bids.spending, no_bids.issued_central), (0, 0))

    def test_auction_clears_largest_feasible_integer_issue(self):
        for domestic in range(6):
            for foreign in range(6):
                for limit in (0, 1, 5):
                    for bps in (0, 1300, 2000, 6600):
                        for request in range(16):
                            expected = max(
                                d + f + c
                                for d in range(domestic + 1)
                                for f in range(foreign + 1)
                                for c in range(limit + 1)
                                if d + f + c <= request and c * 10_000 <= (d + f + c) * bps
                            )
                            result = settle(
                                State(), revenue=0, requested=request, domestic_cash=domestic,
                                foreign_cash=foreign, rate=.03, domestic_bid=Bid(domestic),
                                foreign_bid=Bid(foreign), primary_bps=bps, primary_limit=limit,
                            )
                            self.assertEqual(result.issued, expected)
                            self.assertLessEqual(result.issued_domestic, domestic)
                            self.assertLessEqual(result.issued_foreign, foreign)
                            self.assertLessEqual(result.issued_central, limit)
                            self.assertLessEqual(result.issued_central * 10_000, expected * bps)
                            self.assertEqual(result.state.principal, expected)
                            self.assertEqual(
                                result.spending + result.domestic_delta + result.foreign_delta,
                                result.reserve_delta,
                            )

    def test_surplus_carries_and_can_finance_next_quarter(self):
        first = settle(State(), revenue=90, requested=50, domestic_cash=0, foreign_cash=0, rate=.02)
        second = settle(first.state, revenue=20, requested=75, domestic_cash=0, foreign_cash=0,
                        rate=.02)
        self.assertEqual(first.state.cash, 40)
        self.assertEqual((second.spending, second.state.cash, second.unfunded), (60, 0, 15))
        self.assertEqual(second.state.principal, 0)

    def test_rollover_has_real_subscribers_and_services_before_spending(self):
        opening = State(bonds=(Bond("domestic", 100, .04, 1),))
        result = settle(
            opening, revenue=5, requested=70, mandatory=5, domestic_cash=0, foreign_cash=106,
            rate=.05, foreign_bid=Bid(106), maturity=8,
        )
        self.assertEqual(
            (result.interest, result.matured, result.debt_service, result.issued_foreign,
             result.spending, result.domestic_delta, result.foreign_delta, result.state.cash),
            (1, 100, 101, 106, 10, 101, -106, 0),
        )
        self.assertEqual(result.state.bonds, (Bond("foreign", 106, .05, 9),))
        self.assertEqual(result.financed_deficit, 6)
        with self.assertRaisesRegex(FundingError, "debt service"):
            settle(opening, revenue=5, requested=70, domestic_cash=0, foreign_cash=0, rate=.05,
                   domestic_bid=Bid(110))
        with self.assertRaisesRegex(FundingError, "mandatory spending"):
            settle(opening, revenue=101, requested=70, mandatory=5, domestic_cash=0,
                   foreign_cash=0, rate=.05)
        self.assertEqual(opening.bonds, (Bond("domestic", 100, .04, 1),))

    def test_primary_acquisition_redemption_coupon_and_lagged_remittance(self):
        opening = State()
        first = settle(opening, revenue=0, requested=400, domestic_cash=320, foreign_cash=0,
                       rate=.10, domestic_bid=Bid(320), primary_bps=2000, primary_limit=100,
                       maturity=2)
        second = settle(first.state, revenue=20, requested=0, domestic_cash=0, foreign_cash=0,
                        rate=0)
        third = settle(second.state, revenue=400, requested=0, domestic_cash=0, foreign_cash=0,
                       rate=0)
        fourth = settle(third.state, revenue=0, requested=0, domestic_cash=0, foreign_cash=0,
                        rate=0)
        self.assertEqual(
            [(row.issued_central, row.matured_central, row.interest_central, row.remittance,
              row.reserve_delta, row.state.central_equity, row.state.cash)
             for row in (first, second, third, fourth)],
            [(80, 0, 0, 0, 80, 0, 0), (0, 0, 2, 0, -2, 2, 10),
             (0, 80, 2, 2, -80, 2, 2), (0, 0, 0, 2, 2, 0, 4)],
        )
        self.assertEqual(third.state.principal, 0)
        for old, result, revenue in zip(
            (opening, first.state, second.state, third.state), (first, second, third, fourth),
            (0, 20, 400, 0), strict=True,
        ):
            self.assertEqual(
                result.state.cash - old.cash + result.spending - revenue
                + result.domestic_delta + result.foreign_delta, result.reserve_delta,
            )
            self.assertEqual(
                result.state.central_principal - old.central_principal,
                result.reserve_delta + result.state.central_equity - old.central_equity,
            )

    def test_fractional_coupons_carry_to_next_quarter(self):
        first = settle(State(bonds=(Bond("foreign", 100, .06, 2),)), revenue=10,
                       requested=0, domestic_cash=0, foreign_cash=0, rate=0)
        second = settle(first.state, revenue=95, requested=0, domestic_cash=0, foreign_cash=0,
                        rate=0)
        self.assertEqual(first.state.bonds[0].coupon_remainder, Fraction(1, 2))
        self.assertEqual((first.interest, second.interest, second.foreign_delta), (1, 2, 102))

    def test_market_bid_varies_with_yields_outlook_and_alternatives(self):
        args = dict(inflation=.02, real_hurdle=.01, outside_rate=.025, max_bps=2000,
                    full_spread=.02)
        self.assertEqual([market_bid(1000, rate=r, **args).ticks for r in (.029, .04, .06)],
                         [0, 100, 200])
        self.assertEqual(market_bid(1000, rate=.04, **(args | {"inflation": .03})).ticks, 0)
        self.assertEqual(market_bid(1000, rate=.04, **(args | {"outside_rate": .039})).ticks, 10)
        self.assertEqual(market_bid(0, rate=.09, **args).ticks, 0)

    def test_primary_schedule_documents_changes_and_has_explicit_off_switch(self):
        self.assertEqual([primary_bps_for(*q) for q in (
            (1997, 1), (2009, 3), (2010, 4), (2011, 4), (2015, 4),
            (2017, 1), (2017, 4), (2019, 3)
        )], [1000, 500, 1500, 2000, 1500, 1400, 1300, 1300])
        off = settle(State(), revenue=0, requested=100, domestic_cash=80, foreign_cash=0,
                     rate=.03, domestic_bid=Bid(80), primary_bps=0, primary_limit=20)
        self.assertEqual((off.spending, off.issued_central), (80, 0))


if __name__ == "__main__":
    unittest.main()
