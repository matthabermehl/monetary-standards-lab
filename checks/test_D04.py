"""Exact synthetic household budget and service checks."""

from dataclasses import replace
from fractions import Fraction as F
import unittest

from evidence.population import sample_households, synthetic_population
from lab.contracts import LoanTerms, originate
from lab.households import (
    Basket, Budget, Household, Housing, Need, Plan, RentalOffer, Work, aggregate_hardship,
    clear_quarter,
)
from lab.workout import Offer, Rule, Servicing, auction, open_estate, service


class HouseholdAcceptance(unittest.TestCase):
    basket = Basket("local", 2, (
        Need("housing", 1, 30, F(1, 4)),
        Need("food", 4, 10, F(1, 4)),
        Need("heat", 2, 10, F(1, 4)),
        Need("transport", 2, 5, F(1, 4)),
    ))
    owner = Household(1, 2, "local", 0, Housing("owner", 1))

    def reconcile(self, *rows):
        for row in rows:
            self.assertEqual(
                row.budget.state.liquid_ticks + row.budget.work.earnings_ticks
                + row.budget.transfers_ticks,
                row.claim_paid_ticks + row.move_paid_ticks + row.state.liquid_ticks
                + sum(item.paid_ticks for item in row.delivered),
            )

    def test_protection_can_entirely_remove_the_service_effect_of_relief(self):
        budget = Budget(self.owner, self.basket, Work(100, 2))
        self.assertEqual(budget.creditor_capacity_ticks, 100)
        paid, = clear_quarter(1, (Plan(budget, 100),))
        relief, = clear_quarter(1, (Plan(budget, 20),))
        self.assertEqual((paid.shortfall, relief.shortfall), (0, 0))
        self.assertEqual((paid.state.liquid_ticks, relief.state.liquid_ticks), (30, 110))
        self.assertEqual((paid.paid_hours, paid.required_hours), (100, 50))
        self.reconcile(paid, relief)

    def test_lower_protection_changes_service_and_a_separate_buffer_can_absorb_it(self):
        work = Work(40, 2)
        full = Budget(self.owner, self.basket, work)
        lower = replace(full, protected_share=F(1, 2))
        buffered = replace(lower, state=replace(self.owner, liquid_ticks=20))
        self.assertEqual((full.creditor_capacity_ticks, lower.creditor_capacity_ticks,
                          buffered.creditor_capacity_ticks), (0, 30, 50))
        with self.assertRaisesRegex(ValueError, "unprotected"):
            Plan(lower, 31)
        paid, = clear_quarter(1, (Plan(lower, 30),))
        relief, = clear_quarter(1, (Plan(lower, 0),))
        cushion, = clear_quarter(1, (Plan(buffered, 30),))
        self.assertEqual([item.quantity for item in paid.delivered], [1, 4, 1, 0])
        self.assertEqual((paid.shortfall, relief.shortfall, cushion.shortfall), (F(3, 8), 0, 0))
        self.assertEqual((paid.state.liquid_ticks, relief.state.liquid_ticks,
                          cushion.state.liquid_ticks), (0, 10, 0))
        self.reconcile(paid, relief, cushion)

    def test_c03_opening_liquidity_and_job_loss_remain_in_person_totals(self):
        samples = sample_households(synthetic_population("concentrated"), seed=17, size=10)
        sample = next(draw for draw in samples if draw.household.tenure == "owner"
                      and draw.household.liquid_buffer_ticks == 0)
        owner = Household.from_profile(sample, people=2, region="local", housing=Housing("owner", 1))
        self.assertEqual((owner.household_id, owner.liquid_ticks),
                         (sample.household_id, sample.household.liquid_buffer_ticks))
        with self.assertRaisesRegex(ValueError, "tenure"):
            Household.from_profile(sample, people=2, region="local", housing=Housing("rental", 1))
        opening, = clear_quarter(1, (Plan(Budget(owner, self.basket, Work(10, 7))),))
        jobless, = clear_quarter(2, (
            Plan(Budget(opening.state, self.basket, Work(0, 0), transfers_ticks=10)),
        ))
        self.assertEqual((opening.paid_hours, opening.required_hours), (10, F(100, 7)))
        self.assertEqual((jobless.paid_hours, jobless.required_hours), (0, None))
        self.assertEqual((opening.shortfall, jobless.shortfall), (0, F(11, 16)))
        summary = aggregate_hardship((opening, jobless))
        self.assertEqual((summary.person_quarters, summary.hardship_person_quarters,
                          summary.undefined_hours_person_quarters, summary.mean_shortfall),
                         (4, 2, 2, F(11, 32)))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            aggregate_hardship((jobless, jobless))
        self.reconcile(opening, jobless)

    def test_stockout_separates_local_reference_hours_from_unfilled_service(self):
        other = Basket("north", 1, (
            Need("housing", 1, 80, F(1, 2)),
            Need("heat", 4, 15, F(1, 2), available=1),
        ))
        person = Household(20, 1, "north", 0, Housing("owner", 1))
        stocked, = clear_quarter(1, (Plan(Budget(person, other, Work(100, 2))),))
        self.assertEqual((stocked.required_hours, stocked.paid_hours, stocked.shortfall),
                         (70, 100, F(3, 8)))
        self.assertEqual((other.nonhousing_reference_ticks, stocked.delivered[1].quantity,
                          stocked.delivered[1].reason), (60, 1, "stockout"))
        combined = aggregate_hardship((stocked, *clear_quarter(
            1, (Plan(Budget(self.owner, self.basket, Work(100, 2))),)
        )))
        self.assertEqual((combined.person_quarters, combined.mean_shortfall), (3, F(1, 8)))
        self.reconcile(stocked)

    def test_unsold_foreclosure_retains_service_and_a_sale_removes_it(self):
        rule = Rule()
        first = service(Servicing(originate(LoanTerms(100, 8, 8, "level", F(0), 100))),
                        1, 0, 0, rule=rule)
        second = service(first.state, 2, 0, 0, rule=rule)
        estate = open_estate(second, rule=rule, borrower_id=1, asset_id=10,
                             claim_id=101, creditor_id=3)
        unsold = auction(estate, 3, (), reserve_ticks=50, cost_ticks=5)
        sold = auction(unsold.estate, 4, (Offer(1, 10, 2, 4, 4, 80, 80),),
                       reserve_ticks=50, cost_ticks=5)
        budget = Budget(self.owner, self.basket, Work(40, 2))
        before, = clear_quarter(3, (Plan(budget, estate=unsold.estate),))
        with self.assertRaisesRegex(ValueError, "future estate"):
            clear_quarter(3, (Plan(budget, estate=sold.estate),))
        after, = clear_quarter(4, (Plan(replace(budget, state=before.state), estate=sold.estate),))
        self.assertEqual((before.displaced, before.shortfall, before.delivered[0].quantity),
                         (False, 0, 1))
        self.assertEqual((after.displaced, after.shortfall, after.delivered[0].quantity),
                         (True, F(1, 4), 0))
        self.assertEqual((after.state.rental_requested_at, after.housing_reason),
                         (4, "no_rental_offer"))
        self.reconcile(before, after)

    def test_unfunded_owner_operations_do_not_transfer_title(self):
        owner = replace(self.owner, housing=Housing("owner", 1, 1000))
        row, = clear_quarter(1, (Plan(Budget(owner, self.basket, Work(40, 2))),))
        self.assertEqual((row.state.housing, row.displaced, row.delivered[0].quantity),
                         (owner.housing, False, 0))
        self.reconcile(row)

    def test_denied_applicants_queue_once_and_move_before_rental_service(self):
        old = Household(2, 2, "local", 0, rental_requested_at=1)
        new = Household(1, 2, "local", 0)
        old_budget = Budget(old, self.basket, Work(65, 2))
        new_budget = replace(old_budget, state=new)
        fallback = Housing("temporary", 1, 55)
        requests = (Plan(new_budget, seek_rental=True), Plan(old_budget, fallback=fallback))
        offers = (RentalOffer("local", Housing("rental", 1, 35), 1, 10, 1),)
        waiting, moving = clear_quarter(2, requests, offers)
        self.assertEqual(clear_quarter(2, requests[::-1], offers), (waiting, moving))
        self.assertEqual((waiting.housing_reason, waiting.state.rental_requested_at,
                          waiting.shortfall), ("rental_queue", 2, F(1, 4)))
        self.assertEqual((moving.housing_reason, moving.rental_wait_quarters,
                          moving.delivered[0].reason, moving.move_paid_ticks),
                         ("moving_delay", 1, "temporary_housing", 10))
        self.assertEqual((moving.state.liquid_ticks, moving.shortfall), (0, F(1, 8)))
        rehoused, = clear_quarter(3, (Plan(replace(old_budget, state=moving.state)),))
        self.assertEqual((rehoused.housing_reason, rehoused.move_paid_ticks,
                          rehoused.delivered[0].paid_ticks, rehoused.state.liquid_ticks),
                         ("rehoused", 0, 35, 25))
        self.assertIsNone(rehoused.state.rental_requested_at)
        self.reconcile(waiting, moving, rehoused)

    def test_unaffordable_offer_keeps_slot_for_next_applicant(self):
        poor = Household(1, 2, "local", 10)
        rich = Household(2, 2, "local", 100)
        budgets = tuple(Budget(person, self.basket, Work(0, 0)) for person in (poor, rich))
        offers = (RentalOffer("local", Housing("rental", 1, 35), 1, 10),)
        unsuccessful, successful = clear_quarter(1, tuple(Plan(b, seek_rental=True) for b in budgets),
                                                offers)
        self.assertEqual((unsuccessful.housing_reason, successful.housing_reason),
                         ("unaffordable_rental", "rehoused"))
        self.reconcile(unsuccessful, successful)

    def test_empty_batch_and_duplicate_or_skipped_quarters(self):
        self.assertEqual(clear_quarter(1, ()), ())
        self.assertIsNone(aggregate_hardship(()).mean_shortfall)
        plan = Plan(Budget(self.owner, self.basket, Work(40, 2)))
        with self.assertRaisesRegex(ValueError, "duplicate household"):
            clear_quarter(1, (plan, plan))
        row, = clear_quarter(1, (plan,))
        with self.assertRaisesRegex(ValueError, "one quarter"):
            clear_quarter(3, (Plan(replace(plan.budget, state=row.state)),))
