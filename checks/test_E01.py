"""Synthetic quote acceptance checks."""

from dataclasses import replace
from fractions import Fraction
import unittest

from lab.quotes import (BorrowerPath, FutureApplication, Product, diagnostic_grid,
                        fit_continuation, investor_baskets, one_year_example, price_menu, recheck_quote)
from lab.state import Period, Stamp
from studies.cohort import replay


class QuoteAcceptanceTest(unittest.TestCase):
    def test_one_year_fixture_and_ceiling(self):
        request, segmenter, terms, funding, training, validation = one_year_example()
        result = price_menu(request, segmenter, terms, funding, training, diagnostic_grid())
        self.assertEqual(result.offer.coupon_bps, 1225)
        self.assertEqual(result.selected.marginal_baskets, Fraction(1, 40))
        self.assertEqual([row.coupon_bps for row in result.rows], list(range(-200, 3001, 25)))
        self.assertTrue(result.selected.viable)
        self.assertEqual(recheck_quote(result, validation).optimism_baskets, Fraction(449, 40))

        refused = price_menu(request, segmenter, terms, funding, training,
                             diagnostic_grid(high_bps=1200))
        self.assertIsNone(refused.offer)
        self.assertEqual(refused.reason, "below_lender_hurdle")
        self.assertEqual(refused.rows[-1].marginal_baskets, Fraction(-1, 5))


    def test_nonmonotone_selection_keeps_later_prices_and_rechecks_only_winner(self):
        request, segmenter, product, funding, training, validation = one_year_example()
        scenarios = tuple(replace(row, borrower=replace(row.borrower, coupon_limit_bps=1250))
                          if row.borrower.available_ticks[-1] else row
                          for row in training.scenarios)
        training = replace(training, scenarios=scenarios)
        result = price_menu(request, segmenter, product, funding, training, (1200, 1225, 1250, 3000))
        self.assertEqual(result.offer.coupon_bps, 1225)
        self.assertEqual([row.viable for row in result.rows], [False, True, False, False])
        self.assertEqual([row.take_up for row in result.rows],
                         [Fraction(1), Fraction(1), Fraction(1, 10), Fraction(1, 10)])
        self.assertEqual(result.rows[-1].marginal_baskets, Fraction(-101))
        self.assertEqual(recheck_quote(result, validation).row.coupon_bps, 1225)
        self.assertEqual(recheck_quote(result, validation).row.reason, "below_lender_hurdle")
        self.assertEqual(result.offer.coupon_bps, 1225)

    def test_capacity_and_investor_refusal_are_distinct(self):
        request, segmenter, product, funding, training, _ = one_year_example()
        no_capacity = price_menu(request, segmenter, product, replace(funding, subscription_ticks=10_099),
                                 training, (1225,))
        self.assertEqual(no_capacity.reason, "insufficient_capacity")
        self.assertEqual(no_capacity.rows[0].capacity_feasible_take_up, 0)
        self.assertEqual(no_capacity.rows[0].take_up, 1)
        expensive_liquidity = replace(funding, liquid_premium_baskets=Fraction(1, 40))
        refuses_tie = price_menu(request, segmenter, product, expensive_liquidity, training, (1225,))
        self.assertEqual(refuses_tie.reason, "investor_prefers_alternative")
        self.assertEqual(refuses_tie.rows[0].marginal_baskets, Fraction(1, 40))
        self.assertEqual(refuses_tie.rows[0].participant_baskets, 0)
        self.assertIsNone(refuses_tie.offer)
        declines = replace(training, scenarios=tuple(replace(
            row, borrower=replace(row.borrower, coupon_limit_bps=1225)) for row in training.scenarios))
        self.assertEqual(price_menu(request, segmenter, product, funding, declines, (1225,)).reason,
                         "borrower_declines")
        self.assertEqual(price_menu(request, segmenter, product, funding,
                                    replace(training, scenarios=()), (1225,)).reason, "no_applicants")

    def test_cash_cost_even_in_default_and_signed_dated_basket_values(self):
        request, segmenter, product, funding, training, _ = one_year_example()
        result = price_menu(request, segmenter, product, funding, training, (1225,))
        paid, missed = result.selected.scenario_values[0], result.selected.scenario_values[-1]
        for draw, receipt, liquidation in ((paid, 11_225, 11_225), (missed, 0, 0)):
            path = draw.with_loan
            by_kind = {entry.kind: (entry.when.period.quarter, sum(move.ticks for move in entry.moves))
                       for entry in path.journal}
            self.assertEqual(by_kind, {"subscription": (0, 10_100), "draw": (0, 10_000),
                                      "collection": (4, receipt), "invoice": (4, 100),
                                      "liquidation": (4, liquidation)})
            self.assertEqual(sum(dict(path.opening_cash).values()), sum(dict(path.closing_cash).values()))
            self.assertEqual(dict(path.closing_cash)["pool"], 0)
        self.assertEqual(missed.with_loan.unsold_face, (("equipment", 11_225),))
        self.assertEqual(missed.participant_baskets, -101)
        self.assertEqual(paid.participant_baskets, Fraction(45, 4))

        richer = replace(training, scenarios=tuple(replace(row, basket_price_ticks=(100, 100, 100, 100, 50))
                                                    for row in training.scenarios))
        discounted = price_menu(request, segmenter, product,
                                replace(funding, quarterly_discount=Fraction(1, 10)), richer, (1225,))
        row = discounted.selected
        self.assertEqual(row.unit_marginal_baskets, Fraction(1, 20))
        self.assertEqual(row.marginal_baskets, Fraction(1, 20) / Fraction(11, 10) ** 4)

    def test_frozen_continuation_respects_cash_and_quote_order(self):
        request, segmenter, _, funding, training, validation = one_year_example()
        product = Product("level", 1, 1)
        funding = replace(funding, subscription_ticks=10_000, loan_cost_ticks=0)
        takes_and_pays = BorrowerPath(5000, (3000,), (15_000,))
        takes_and_defaults = replace(takes_and_pays, available_ticks=(0,))
        template = training.scenarios[0]
        prior = replace(training, family="continuation-fit", scenarios=(replace(
            template, draw_id="continuation-fit:1", borrower=takes_and_pays),))
        policy = fit_continuation(((request, prior),), segmenter, product, funding, (4641,),
                                  frozen_at=request.quoted_at)
        quote_at = Stamp(Period(1), 2, 20)
        future_request = replace(request, need_id="later", quoted_at=quote_at)
        future = FutureApplication(future_request, takes_and_pays)
        training = replace(training, scenarios=(replace(
            template, borrower=takes_and_defaults, future=(future,)),))
        result = price_menu(request, segmenter, product, funding, training, (4641,), continuation=policy)
        self.assertEqual(result.rows[0].marginal_baskets, -110)
        draw = result.rows[0].scenario_values[0]
        self.assertEqual([row.reason for row in draw.with_loan.decisions], ["funded", "insufficient_capacity"])
        self.assertEqual([row.reason for row in draw.without_loan.decisions], ["funded"])
        without = draw.without_loan.journal
        self.assertLess(quote_at, next(row.when for row in without if row.kind == "draw"))
        cash_payment = next(row for row in without if row.kind == "collection")
        self.assertEqual(cash_payment.payment.payment_ticks, 11_000)
        self.assertEqual(cash_payment.when.period, Period(2))
        self.assertEqual(draw.with_loan.unsold_face, (("equipment", 11_000),))

        with self.assertRaisesRegex(ValueError, "standalone tapes"):
            fit_continuation(((request, training),), segmenter, product, funding, (4641,),
                             frozen_at=request.quoted_at)
        with self.assertRaisesRegex(ValueError, "invalid continuation rates"):
            replace(policy, rates=list(policy.rates))
        with self.assertRaisesRegex(ValueError, "duplicate continuation segment"):
            replace(policy, rates=policy.rates + policy.rates)
        with self.assertRaisesRegex(ValueError, "frozen policy"):
            price_menu(request, segmenter, product, funding, training, (4641,),
                       continuation=replace(policy, frozen_at=quote_at))
        with self.assertRaisesRegex(ValueError, "servicing phase"):
            undated = replace(future, application=replace(future_request, quoted_at=Stamp(Period(1), 0, 0)))
            price_menu(request, segmenter, product, funding,
                       replace(training, scenarios=(replace(training.scenarios[0], future=(undated,)),)),
                       (4641,), continuation=policy)

        paying_training = replace(training, scenarios=(replace(training.scenarios[0], borrower=takes_and_pays),))
        winner = price_menu(request, segmenter, product, funding, paying_training, (4641,), continuation=policy)
        self.assertEqual(winner.offer.coupon_bps, 4641)
        with self.assertRaisesRegex(ValueError, "disjoint scenario"):
            recheck_quote(winner, replace(validation, family=prior.family))

    def test_future_information_overlap_and_invalid_hurdle_are_rejected(self):
        request, segmenter, product, funding, training, validation = one_year_example()
        later = Stamp(Period(1), 0, 0)
        with self.assertRaisesRegex(ValueError, "future"):
            replace(request, verified_at=later)
        with self.assertRaisesRegex(ValueError, "cut points frozen after"):
            price_menu(request, replace(segmenter, frozen_at=later), product, funding, training, (1225,))
        with self.assertRaisesRegex(ValueError, "available at the quote"):
            price_menu(request, segmenter, product, funding, replace(training, available_at=later), (1225,))
        with self.assertRaisesRegex(ValueError, "does not match"):
            price_menu(replace(request, leverage=Fraction(4, 5)), segmenter, product, funding, training, (1225,))
        with self.assertRaisesRegex(ValueError, "training available"):
            price_menu(request, segmenter, product, funding, validation, (1225,))
        with self.assertRaisesRegex(ValueError, "nonnegative and exact"):
            price_menu(request, segmenter, product, funding, training, (1200,), hurdle_baskets=-1)
        result = price_menu(request, segmenter, product, funding, training, (1225,))
        duplicate_draw = replace(validation.scenarios[0], draw_id=training.scenarios[0].draw_id)
        with self.assertRaisesRegex(ValueError, "disjoint scenario"):
            recheck_quote(result, replace(validation, scenarios=(duplicate_draw,)))
        with self.assertRaisesRegex(ValueError, "disjoint scenario"):
            recheck_quote(result, replace(validation, family=training.family))
        renamed = replace(request, need_id="relabeled")
        rename_result = price_menu(renamed, segmenter, product, funding, training, (1225,))
        self.assertEqual(rename_result.offer.segment, result.offer.segment)
        self.assertEqual(rename_result.selected.marginal_baskets, result.selected.marginal_baskets)

    def test_cohort_investor_journal_uses_the_same_valuation(self):
        arm = replay("cap")
        prices = dict.fromkeys(range(61), 4000)
        for discount, expected in ((Fraction(0), arm.valuation.unit_real_reconciled),
                                   (Fraction(1, 100), arm.valuation.discounted_reconciled)):
            actual = (investor_baskets(arm.journal, "saver", Period(0), prices, quarterly_discount=discount)
                      - investor_baskets(arm.custody_journal, "saver", Period(0), prices,
                                         quarterly_discount=discount))
            self.assertEqual(actual, expected)
        incomplete = {period: price for period, price in prices.items() if period < 60}
        with self.assertRaisesRegex(ValueError, "dated basket price"):
            investor_baskets(arm.custody_journal, "saver", Period(0), incomplete)


if __name__ == "__main__":
    unittest.main()
