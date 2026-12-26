"""Independent acceptance for signed-coupon and zero-rate schedules."""
from fractions import Fraction as F
from itertools import product
import unittest

from lab.contracts import LoanTerms, PilotChargeOff, advance, originate, quarterly_coupon
from tools.oracle import ledger as oracle_ledger


class LoanScheduleTest(unittest.TestCase):
    def test_all_quarters_match_oracle_and_threshold_reversal(self):
        cases = [("level", 40), ("cap", 40), ("cap", 60), ("share", 40), ("share", 60)]
        for (design, expiry), threshold, path in product(
            cases, (3, 4), ("rebound", "no_rebound", "permanent"),
        ):
            with self.subTest(design=design, expiry=expiry, threshold=threshold, path=path):
                terms = LoanTerms(100_000, 40, expiry, design, F(0), 10_000, F(1, 4))
                state = originate(terms)
                wages = [10_000] * 60
                wages[8:16] = [5500] * 8
                if path == "rebound":
                    wages[16:24] = [14_500] * 8
                if path == "permanent":
                    wages[16:] = [5500] * 44
                oracle = oracle_ledger(design, expiry=expiry, threshold=threshold, path=path)
                received = 0
                seller = terms.principal_ticks
                payroll = sum(wages)
                self.assertEqual((seller, payroll, state.balance_ticks),
                                 (100 * oracle[0].seller, 100 * oracle[0].payroll,
                                  100 * oracle[0].principal_left))
                for quarter, earnings in enumerate(wages, 1):
                    expected = oracle[quarter]
                    if state.closure:
                        got = (0, 0, 0, 0, None)
                    else:
                        result = advance(state, quarter, earnings, earnings - 4000,
                                         pilot=PilotChargeOff(threshold))
                        state = result.state
                        got = (result.payment_ticks, result.arrears_memo_ticks,
                               state.balance_ticks, result.loss_ticks, state.closure)
                    received += got[0]
                    self.assertEqual(got, (100 * expected.payment, 100 * expected.arrears,
                                           100 * expected.principal_left, 100 * expected.write_off,
                                           expected.closure or None), quarter)
                    self.assertEqual(received, 100 * expected.saver)
                    self.assertEqual(earnings - got[0], 100 * expected.spending)
                    seller += earnings - got[0]
                    payroll -= earnings
                    self.assertEqual((seller, payroll), (100 * expected.seller, 100 * expected.payroll))

    def test_signed_fractional_interest_and_closing_rounding(self):
        # Each quarter has no settled cash. Independent exact compounding on 101 ticks.
        for rate, expected_postings in [(F(1, 300), [0, 1, 0]), (F(-1, 300), [0, -1, 0])]:
            with self.subTest(rate=rate):
                state = originate(LoanTerms(101, 3, 3, "level", rate, 1000))
                for q, expected_posting in enumerate(expected_postings, 1):
                    result = advance(state, q, 0, 0)
                    exact_opening = 101 * (1 + rate) ** (q - 1)
                    exact_balance = 101 * (1 + rate) ** q
                    self.assertEqual(result.exact_interest_ticks, exact_opening * rate)
                    self.assertEqual(result.interest_ticks, expected_posting)
                    self.assertEqual(result.negative_amortization, rate > 0)
                    self.assertEqual(state.balance_ticks + result.interest_ticks,
                                     result.payment_ticks + result.state.balance_ticks + result.loss_ticks)
                    state = result.state
                    self.assertEqual(state.balance_ticks + state.accrual_carry_ticks +
                                     result.terminal_rounding_ticks, exact_balance)
                self.assertEqual(state.closure, "expiry")
                self.assertEqual(state.accrual_carry_ticks, 0)

    def test_coupon_conversion_preserves_small_signed_rates(self):
        for sign in (1, -1):
            quarter = F(sign, 100_000)
            annual = (1 + quarter) ** 4 - 1
            self.assertLess(abs(quarterly_coupon(annual) - quarter), F(1, 10**48))
            self.assertGreater(sign * quarterly_coupon(F(sign, 10**60)), 0)
        self.assertEqual(quarterly_coupon(0), 0)

    def test_arrears_memo_never_increases_interest_base(self):
        # Missing the first instalment creates a positive memo and leaves the debt unpaid.
        state = originate(LoanTerms(100_000, 4, 4, "level", F(1, 100), 40_000))
        first = advance(state, 1, 0, 0)
        second = advance(first.state, 2, 0, 0)
        self.assertGreater(first.state.arrears_ticks, 0)
        self.assertEqual(first.state.balance_ticks, 101_000)
        self.assertEqual(second.state.balance_ticks, 102_010)
        self.assertEqual(second.interest_ticks, 1010)
        self.assertGreater(second.state.arrears_ticks, first.state.arrears_ticks)

    def test_cap_floor_catchup_and_expiry_freeze_without_pilot_loss(self):
        terms = LoanTerms(100, 2, 2, "cap", F(0), 100, F(1, 3))
        result = advance(originate(terms), 1, 20, 0)
        self.assertEqual(result.state.arrears_ticks, 6)
        self.assertEqual(result.forgone_service_ticks, 44)
        final = advance(result.state, 2, 20, 20)
        self.assertEqual(final.payment_ticks, 6)
        self.assertEqual(final.arrears_memo_ticks, 6)
        self.assertEqual((final.state.closure, final.state.balance_ticks, final.loss_ticks),
                         ("expiry", 94, 0))
        with self.assertRaisesRegex(ValueError, "payment after closure"):
            advance(final.state, 3, 20, 20)

    def test_maturity_balloon_reconciles_a_rounded_schedule_and_rejects_extra_payment(self):
        # A 5-tick loan paid over two quarters has a 2.5-tick schedule.
        terms = LoanTerms(5, 2, 2, "level", F(0), 100)
        first = advance(originate(terms), 1, 100, 100)
        self.assertEqual(first.payment_ticks, 2)
        final = advance(first.state, 2, 100, 100)
        self.assertEqual((final.payment_ticks, final.state.balance_ticks, final.state.closure),
                         (3, 0, "repaid"))
        with self.assertRaisesRegex(ValueError, "payment after closure"):
            advance(final.state, 3, 100, 1)
        with self.assertRaisesRegex(ValueError, "quarter must follow"):
            advance(first.state, 3, 100, 1)

    def test_arrears_carry_compounds_without_counting_as_principal(self):
        for rate, expected in [(F(1, 100), 44), (F(-1, 100), 37)]:
            with self.subTest(rate=rate):
                state = originate(LoanTerms(100_000, 40, 60, "cap", rate, 10_000))
                for quarter in range(1, 11):
                    state = advance(state, quarter, 160 if quarter == 1 else 0, 0).state
                self.assertEqual(state.arrears_ticks, expected)
                self.assertEqual(state.arrears_ticks + state.arrears_carry_ticks, 40 * (1 + rate)**9)
                self.assertEqual(state.balance_ticks + state.accrual_carry_ticks, 100_000 * (1 + rate)**10)

    def test_forgone_service_cannot_include_amounts_above_debt(self):
        state = originate(LoanTerms(100, 2, 2, "share", F(0), 100))
        first = advance(state, 1, 180, 180)
        final = advance(first.state, 2, 20, 20)
        self.assertEqual((first.payment_ticks, final.payment_ticks), (90, 10))
        self.assertEqual(final.forgone_service_ticks, 0)

    def test_arrears_residual_is_disclosed_and_cleared_on_cure_and_expiry(self):
        for rate in (F(1, 100), F(-1, 100)):
            with self.subTest(rate=rate):
                terms = LoanTerms(100_000, 2, 2, "cap", rate, 10_000)
                first = advance(originate(terms), 1, 160, 0)
                frozen = advance(first.state, 2, 0, 0)
                self.assertEqual(frozen.state.closure, "expiry")
                self.assertEqual(frozen.state.arrears_carry_ticks, 0)
                self.assertEqual(frozen.arrears_memo_ticks + frozen.arrears_rounding_ticks,
                                 40 * (1 + rate))
                terms = LoanTerms(100_000, 40, 60, "share", rate, 10_000)
                first = advance(originate(terms), 1, 160, 0)
                self.assertGreater(first.state.arrears_ticks, 0)
                paid = advance(first.state, 2, 0, 1000)
                self.assertIsNone(paid.state.closure)
                self.assertEqual((paid.state.arrears_ticks, paid.state.arrears_carry_ticks), (0, 0))
                self.assertEqual(paid.payment_ticks + paid.arrears_rounding_ticks,
                                 first.state.arrears_ticks * (1 + rate))
