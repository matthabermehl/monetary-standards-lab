"""Mechanical checks, independent of the training moments."""
from dataclasses import replace
from decimal import Decimal, localcontext
import math
from unittest import TestCase
from unittest.mock import patch

from .credit import FundingError
from .model import LOTS, NOMINAL, Parameters, Shock, compare, coupon_ticks, fisher, innovations, simulate


def expected_coupon(principal, rate, spread="0"):
    with localcontext() as context:
        context.prec = 50
        annual = 1 + Decimal(str(rate)) + Decimal(spread)
        return round(principal * (annual.sqrt().sqrt() - 1))


class ModelTests(TestCase):
    def test_coupon_half_tick_boundary(self):
        self.assertEqual(coupon_ticks(3_785_449_503_936, .03678497675, .015), 48_083_425_175)
        # Exact quarterly 12.5% on 4 and 12 ticks, tied to even.
        annual = 1.125**4 - 1
        self.assertEqual(coupon_ticks(4, annual), 0)
        self.assertEqual(coupon_ticks(12, annual), 2)

    def test_identical_operations_collapse_all_arms(self):
        from .credit import Book
        fund = Book.fund

        def fixed(self, regime, *args, **kwargs):
            return fund(self, "K", *args, **kwargs)

        with patch.object(Book, "fund", fixed), patch(
                "studies.fit.growing.model._rates", return_value=.03):
            controls = compare(innovations(43802, 70))
        self.assertIsNone(controls["F"].failure)
        self.assertEqual(controls["F"], controls["B"])

    def test_one_engine_one_tape_and_no_foresight(self):
        for law in ("uniform", "downturn"):
            tape = innovations(43801, 90, law=law)
            runs = compare(iter(tape))
            self.assertEqual(runs["K"], runs["B"])
            for regime, history in runs.items():
                self.assertIsNone(history.failure)
                self.assertEqual(history.rows[:21], simulate(regime, tape[:20]).rows)
                self.assertEqual(history.rows[0], runs["F"].rows[0])
            self.assertNotEqual(runs["F"].rows[-1].price, runs["B"].rows[-1].price)

    def test_control_detects_changed_branch(self):
        def faulty(arm, tape, p):
            return simulate(arm, tape, replace(p, trend=.01) if arm == "K" else p)

        with patch("studies.fit.growing.model.simulate", side_effect=faulty):
            with self.assertRaisesRegex(ArithmeticError, "label"):
                compare([Shock()])

    def test_first_divergence_is_reserve_funding(self):
        pair = compare([Shock(), Shock()])
        f, b = (pair[key].rows[1] for key in ("F", "B"))
        self.assertGreater(f.book.advance, 0)
        self.assertEqual(f.book.reserves, b.book.reserves + f.book.advance)
        self.assertEqual(replace(f, book=b.book, funding=b.funding), b)
        self.assertEqual(f.book.deposits, b.book.deposits)
        self.assertEqual(f.funding.draw, b.funding.draw)
        self.assertNotEqual(pair["F"].rows[2].annual_rate, pair["B"].rows[2].annual_rate)

    def test_every_payment_stock_and_valuation(self):
        for arm, history in compare(innovations(43803, 180)).items():
            self.assertIsNone(history.failure)
            for start, end in zip(history.rows, history.rows[1:]):
                bank = end.funding
                self.assertEqual(end.produced + start.inventory,
                                 end.inventory + end.purchases + end.investment + end.public)
                self.assertEqual(end.capital + end.wear, start.capital + end.investment)
                self.assertEqual(end.public * end.quote, end.tax_low + end.tax_high)
                self.assertEqual(end.book.low - start.book.low,
                                 end.payroll_low + bank.repo_interest - end.tax_low - end.quote * end.low)
                self.assertEqual(end.book.high - start.book.high,
                                 end.payroll_high + bank.interest - bank.repo_interest - bank.retained
                                 + end.dividend - end.tax_high - end.quote * end.high)
                self.assertEqual(end.book.firm - start.book.firm,
                                 bank.draw - bank.interest - end.payroll_low - end.payroll_high
                                 - end.dividend + (end.purchases + end.public) * end.quote)
                self.assertEqual(end.book.loan - start.book.loan, bank.draw)
                self.assertEqual(end.book.equity, start.book.equity + bank.retained)
                self.assertEqual(end.book.reserves - end.book.advance, NOMINAL // 2)
                if arm != "F":
                    self.assertEqual(end.book.advance, 0)
                self.assertEqual(bank.interest,
                                 expected_coupon(start.book.loan, start.annual_rate, ".015"))
                self.assertEqual(bank.repo_interest,
                                 expected_coupon(start.book.advance, start.annual_rate))
                if end.period >= 5:
                    self.assertAlmostEqual(end.inflation_signal,
                                           start.price / history.rows[end.period - 5].price - 1)
                self.assertAlmostEqual(end.consumption * end.price / NOMINAL,
                                       end.purchases * end.quote / NOMINAL)

    def test_cross_price_baskets_include_inventory_drawdown(self):
        # Prior basket of 6 consumer and 4 other units, valued at 1 each.
        # New basket of 24 consumer and -1 other, with prices 0.5 and 1.
        self.assertAlmostEqual(fisher(10, 6, 11, 12, 2), math.sqrt(23 / 10 * 11 / 7))
        self.assertAlmostEqual(fisher(10, 6, 11, 12, 1), 1.1)
        with self.assertRaises(FundingError):
            fisher(10, 21, 11, 12, 2)
        for arm in compare(innovations(43804, 70), Parameters(conversion_growth=0)).values():
            self.assertIsNone(arm.failure)
            for row in arm.rows:
                self.assertAlmostEqual(row.output / LOTS, row.produced / LOTS)
                self.assertEqual(row.price, row.quote)
                self.assertEqual(row.consumption, row.purchases)

    def test_no_shocks_capital_policy_and_impossible_payroll(self):
        tape = (Shock(),) * 200
        growth = simulate("F", tape)
        payout = simulate("F", tape, Parameters(retain=False))
        self.assertIsNone(growth.failure)
        self.assertGreater(growth.rows[-1].book.equity, NOMINAL // 2)
        self.assertFalse(any(row.funding.rationed for row in growth.rows[1:]))
        self.assertTrue(any(row.funding.rationed for row in payout.rows[1:]))
        for arm in "FBK":
            failed = simulate(arm, iter(tape), Parameters(credit_multiple=.5))
            self.assertEqual(failed.failure, "quarter 1: unfunded production")
            self.assertEqual(len(failed.rows), 1)

    def test_supported_inputs(self):
        for invalid in (dict(trend=-1.), dict(conversion_growth=-1.), dict(cost_sd=math.inf),
                        dict(retain=0), dict(repricing=0)):
            with self.assertRaises(ValueError):
                Parameters(**invalid)
        with self.assertRaises(ValueError):
            simulate("S", ())
        with self.assertRaises(ValueError):
            Shock(technology=math.nan)
