"""Synthetic workout acceptance through an unpaid D01 loan."""

from fractions import Fraction as F
import unittest

from lab.contracts import LoanTerms, originate
from lab.workout import (
    Claim, Offer, Rule, Servicing, auction, collect_recourse, open_estate, service,
)


class WorkoutAcceptance(unittest.TestCase):
    def test_d01_balance_recovery_delay_and_allowance(self):
        state = Servicing(originate(LoanTerms(100, 8, 8, "level", F(0), 100)))
        rule = Rule(sale_delay=2)
        first = service(state, 1, 0, 0, rule=rule)
        second = service(first.state, 2, 0, 0, rule=rule)
        estate = open_estate(second, rule=rule, borrower_id=1, asset_id=10,
                             claim_id=101, creditor_id=2, allowance_ticks=10)
        early = Offer(1, 10, 3, 3, 4, 100, 100)
        expired = Offer(2, 10, 4, 2, 3, 100, 100)
        good = Offer(3, 10, 5, 4, 4, 80, 80)
        wait = auction(estate, 3, (early,), reserve_ticks=50, cost_ticks=5)
        self.assertEqual(wait.reason, "waiting")
        self.assertEqual(wait.estate.title_holder, "estate")
        sold = auction(wait.estate, 4, (expired, good), reserve_ticks=50, cost_ticks=5)
        [movement] = sold.movements
        self.assertEqual((sold.sale_ticks, sold.cost_ticks, movement.paid_ticks), (80, 5, 75))
        self.assertEqual((movement.loss_ticks, movement.allowance_used_ticks,
                          movement.incremental_loss_ticks), (25, 10, 15))
        self.assertEqual((sold.estate.title_holder, sold.estate.displaced_at,
                          sold.estate.borrower_housing_service), (5, 4, 0))
        self.assertEqual(sold.estate.status, "closed")

    def default_entry(self, rule):
        state = Servicing(originate(LoanTerms(100, 8, 8, "level", F(0), 100)))
        for quarter in range(1, rule.missed_quarters + 1):
            entry = service(state, quarter, 0, 0, rule=rule)
            state = entry.state
        return entry

    def estate(self, rule, *, other_claims=(), allowance_ticks=0):
        return open_estate(self.default_entry(rule), rule=rule, borrower_id=1, asset_id=10,
                           claim_id=101, creditor_id=2, allowance_ticks=allowance_ticks,
                           other_claims=other_claims)

    def test_unsettled_earnings_cannot_fund_protected_recourse_collections(self):
        estate = self.estate(Rule(recourse_quarters=2, recourse_share=F(1, 2)))
        sold = auction(estate, 3, (Offer(1, 10, 5, 3, 3, 80, 80),),
                       reserve_ticks=50, cost_ticks=5)
        quarter = collect_recourse(sold.estate, 4, 100, 80, 10)
        self.assertEqual((quarter.collected_ticks, quarter.estate.claims[0].balance_ticks), (0, 25))

    def test_self_claim_is_rejected_for_the_primary_and_other_claims(self):
        rule = Rule()
        with self.assertRaisesRegex(ValueError, "self-claim"):
            open_estate(self.default_entry(rule), rule=rule, borrower_id=1, asset_id=10,
                        claim_id=101, creditor_id=1)
        with self.assertRaisesRegex(ValueError, "self-claim"):
            self.estate(rule, other_claims=(Claim(102, 1, 1),))

    def test_ages_arrears_fifo_and_cures_before_default(self):
        rule = Rule(missed_quarters=4)
        state = Servicing(originate(LoanTerms(100, 5, 5, "level", F(0), 100)))
        first = service(state, 1, 0, 0, rule=rule)
        partial = service(first.state, 2, 100, 6, rule=rule)
        self.assertEqual([(row.due_quarter, row.ticks) for row in partial.state.arrears],
                         [(1, 14), (2, 20)])
        cure = service(partial.state, 3, 100, 54, rule=rule)
        self.assertEqual((cure.state.status, cure.state.arrears, cure.state.loan.balance_ticks),
                         ("cured", (), 40))
        self.assertEqual(cure.state.consecutive_misses, 0)

    def test_permitted_service_reduction_and_expiry_are_distinct_from_default(self):
        rule = Rule()
        opening = Servicing(originate(LoanTerms(100, 2, 2, "cap", F(0), 100)))
        first = service(opening, 1, 0, 0, rule=rule)
        self.assertEqual((first.payment.forgone_service_ticks, first.state.status), (50, "current"))
        end = service(first.state, 2, 0, 0, rule=rule)
        estate = open_estate(end, rule=rule, borrower_id=1, asset_id=10, claim_id=101, creditor_id=2)
        self.assertEqual((estate.cause, estate.claims[0].balance_ticks), ("expiry", 100))
        with self.assertRaisesRegex(ValueError, "ended"):
            service(end.state, 3, 100, 100, rule=rule)

    def test_unsold_remains_open_and_retries_with_a_later_funded_bid(self):
        estate = self.estate(Rule())
        offers = (
            Offer(1, 10, 2, 1, 2, 140, 140),
            Offer(2, 10, 2, 4, 5, 120, 120),
            Offer(3, 10, 2, 3, 3, 110, 100),
            Offer(4, 11, 2, 3, 3, 100, 100),
            Offer(5, 10, 2, 3, 3, 60, 60),
        )
        unsold = auction(estate, 3, offers, reserve_ticks=65, cost_ticks=5)
        self.assertEqual((unsold.reason, unsold.estate.status, unsold.estate.displaced_at),
                         ("unsold", "listed", None))
        self.assertEqual((unsold.estate.claims[0].balance_ticks, unsold.estate.title_holder,
                          unsold.estate.borrower_housing_service, unsold.cost_ticks),
                         (100, "estate", 1, 0))
        cleared = auction(unsold.estate, 4, offers, reserve_ticks=65, cost_ticks=5)
        self.assertEqual((cleared.winner.offer_id, cleared.owner_surplus_ticks), (2, 15))
        with self.assertRaisesRegex(ValueError, "unavailable"):
            auction(cleared.estate, 5, offers, reserve_ticks=65, cost_ticks=5)

    def test_waterfall_prioritizes_liens_and_splits_same_rank_without_losing_ticks(self):
        estate = self.estate(Rule(), other_claims=(Claim(400, 6, 15), Claim(202, 5, 30),
                                                  Claim(201, 4, 30), Claim(110, 3, 10, lien_rank=2)))
        offers = (Offer(2, 10, 4, 3, 3, 160, 160), Offer(1, 10, 5, 3, 3, 160, 160))
        result = auction(estate, 3, offers, reserve_ticks=50, cost_ticks=5)
        self.assertEqual(auction(estate, 3, offers[::-1], reserve_ticks=50, cost_ticks=5), result)
        self.assertEqual(result.winner.offer_id, 1)
        self.assertEqual({move.before.claim_id: move.paid_ticks for move in result.movements},
                         {101: 100, 110: 10, 201: 18, 202: 18, 400: 9})
        self.assertEqual(sum(move.paid_ticks for move in result.movements)
                         + result.owner_surplus_ticks + result.cost_ticks, result.sale_ticks)
        self.assertEqual(sum(move.loss_ticks for move in result.movements), 30)

    def test_recourse_preserves_deficiency_and_uses_allowance_once(self):
        estate = self.estate(Rule(recourse_quarters=2, recourse_share=F(1, 2)), allowance_ticks=30)
        sold = auction(estate, 3, (Offer(1, 10, 5, 3, 3, 80, 80),),
                       reserve_ticks=50, cost_ticks=5)
        [sale] = sold.movements
        self.assertEqual((sold.estate.status, sale.paid_ticks, sale.after.balance_ticks, sale.loss_ticks,
                          sale.allowance_released_ticks), ("recourse", 75, 25, 0, 5))
        with self.assertRaisesRegex(ValueError, "next quarter"):
            collect_recourse(sold.estate, 3, 500, 0, 500)
        first = collect_recourse(sold.estate, 4, 40, 20, 32)
        [first_payment] = first.movements
        self.assertEqual((first.collected_ticks, first_payment.after.balance_ticks,
                          first_payment.allowance_released_ticks), (6, 19, 6))
        last = collect_recourse(first.estate, 5, 30, 20, 30)
        [final] = last.movements
        self.assertEqual((last.collected_ticks, final.loss_ticks, final.allowance_used_ticks,
                          final.allowance_released_ticks, last.estate.status), (5, 14, 14, 5, "closed"))
        movements = (sale, first_payment, final)
        self.assertEqual(sum(move.paid_ticks + move.loss_ticks for move in movements), 100)
        self.assertEqual(sum(move.allowance_used_ticks + move.allowance_released_ticks
                             for move in movements), 30)
        self.assertEqual(sum(move.incremental_loss_ticks for move in movements), -16)

    def test_fractional_interest_freezes_on_transfer_without_adding_the_arrears_memo(self):
        rule = Rule()
        state = Servicing(originate(LoanTerms(101, 4, 4, "level", F(1, 300), 100)))
        first = service(state, 1, 0, 0, rule=rule)
        second = service(first.state, 2, 0, 0, rule=rule)
        estate = open_estate(second, rule=rule, borrower_id=1, asset_id=10,
                             claim_id=101, creditor_id=2)
        self.assertEqual(estate.claims[0].balance_ticks, 102)
        self.assertEqual(102 + estate.terminal_rounding_ticks, 101 * F(301, 300) ** 2)
        self.assertTrue(estate.arrears_at_entry)
        unsold = auction(estate, 3, (), reserve_ticks=30, cost_ticks=5)
        self.assertEqual(unsold.estate.claims[0].balance_ticks, 102)
