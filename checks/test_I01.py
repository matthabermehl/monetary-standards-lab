"""Exact synthetic ownership, delivery, and durable choice checks."""

from dataclasses import replace
from fractions import Fraction as F
import unittest

from lab.durables import (
    AccessOffer, Component, Machine, Market, Plan, RepairOffer, SaleOffer, Warranty,
    clear_quarter, present_cost,
)


class DurableAcceptance(unittest.TestCase):
    def test_replacement_prices_and_equivalent_savings_yield_reverse_preference(self):
        decline = F(98, 100)
        short = (1000, *(0,) * 19, 1000, *(0,) * 20)
        falling = (*short[:20], 1000 * decline**5, *short[21:])
        long = (1950, *(0,) * 40)
        self.assertEqual(present_cost(short), 2000)
        self.assertEqual(present_cost(long), 1950)
        self.assertEqual(present_cost(falling), F("1903.9207968"))
        # Only quarters 0 and 20 have flows. The exact 20-quarter factor
        # is the fifth power of the equivalent annual accumulation factor.
        annual_yield = 1 / decline - 1
        dated_outlays = (short[0], short[20])
        fixed_yield = present_cost(dated_outlays, (1, (1 + annual_yield)**5))
        self.assertEqual(fixed_yield, present_cost(falling))
        self.assertLess(present_cost(falling), present_cost(long))

    def test_bearing_repair_leaves_other_wear_and_serial_cycles_intact(self):
        bearing = Component("bearing", age=8, cycles=100, failed=True)
        motor = Component("motor", age=7, cycles=90)
        washer = Machine(1, 1, 1, "local", "basic", 0, 10, (bearing, motor), cycles=105)
        result = clear_quarter(1, (washer,), {1: 80, 2: 0},
                               (Plan(1, "local", 0, "repair", 1),),
                               Market(repairs=(RepairOffer("local", "bearing", 2, 20, 1),),
                                      technician_slots=(("local", 1),)))
        after, = result.machines
        self.assertEqual(after.cycles, 105)
        self.assertEqual(after.components, (Component("bearing"), replace(motor, age=8)))
        self.assertEqual(result.balances, ((1, 60), (2, 20)))
        self.assertEqual(result.outcomes[0].delivered_cycles, 0)

    def test_addressed_cycle_exposure_selects_fault_without_delivering_cycles(self):
        # At this address, occurrence is about .3543 and cause is .5857.
        # Hazards .25 + .25 give probability .3935 and assign the second
        # half to the motor. One expected cycle gives only .3127.
        bearing = Component("bearing", wear_rate=F(1, 8))
        motor = Component("motor", age=1, age_rate=F(1, 4))
        unit = Machine(1, 1, 1, "local", "basic", 0, 10, (bearing, motor))
        unrelated = replace(unit, serial=9, user=9, owner=9)
        plan = Plan(1, "local", 2, "keep")
        failed = clear_quarter(2, (unit,), {1: 0}, (plan,), world=6)
        self.assertEqual(failed.events[0].component, "motor")
        self.assertEqual((failed.machines[0].cycles, failed.outcomes[0].unmet_kg), (0, 10))
        perturbed = clear_quarter(2, (unrelated, replace(unit, components=(motor, bearing))),
                                  {1: 0, 9: 0}, (Plan(9, "local", 9, "forgo"), plan), world=6)
        self.assertEqual(next(e for e in perturbed.events if e.serial == 1), failed.events[0])
        low = clear_quarter(2, (unit,), {1: 0}, (replace(plan, exposure_cycles=1),), world=6)
        self.assertEqual((low.events, low.machines[0].cycles, low.outcomes[0].delivered_kg),
                         ((), 2, 10))
        zero = replace(unit, components=(Component("bearing"), Component("motor")))
        unexposed = clear_quarter(2, (zero,), {1: 0}, (plan,), world=6)
        self.assertEqual((unexposed.events, unexposed.outcomes[0].delivered_cycles), ((), 2))
        offer = replace(zero, serial=2, owner=2, user=None)
        upgrade = Plan(1, "local", 2, "upgrade", 2)
        after = clear_quarter(2, (unit, offer), {1: 10, 2: 0}, (upgrade,),
                              Market(sales=(SaleOffer(2, 10),)), world=6)
        self.assertEqual((after.outcomes[0].action_result, after.payments),
                         ("no_working_owned_incumbent", ()))
        self.assertEqual(tuple(event.kind for event in after.events), ("failure",))

    def test_repair_queue_uses_real_parts_slots_and_rented_substitute(self):
        failed = Component("bearing", age=8, cycles=12, failed=True)
        new = Machine(1, 1, 1, "local", "basic", 0, 10, (failed,), cycles=12)
        old = replace(new, serial=2, owner=2, user=2, repair_since=1)
        balances = {1: 50, 2: 25, 3: 0, 4: 0}
        plans = Plan(1, "local", 4, "repair", 1, substitute="rent"), Plan(2, "local", 3, "repair", 2)
        rental = AccessOffer("local", "rent", 4, 8, 1, 2, 300, 6, 1)
        part = RepairOffer("local", "bearing", 3, 20, 2, ready_at=3)
        market = Market((part,), (("local", 1),), access=(rental,))
        delayed = clear_quarter(2, (new, old), balances, plans, market)
        self.assertEqual(delayed.outcomes[0].action_result, "parts_in_transit")
        self.assertEqual(delayed.outcomes[0].unmet_kg, 10)
        self.assertTrue(delayed.outcomes[1].without_access)
        self.assertEqual(delayed.remaining_market.repairs[0].parts, 2)
        result = clear_quarter(3, delayed.machines, dict(delayed.balances), plans, market)
        ready, waiting = result.outcomes[1], result.outcomes[0]
        self.assertEqual((ready.action_result, ready.repair_wait_quarters, ready.delivered_kg),
                         ("repaired", 2, 15))
        self.assertEqual((waiting.action_result, waiting.repair_wait_quarters, waiting.service_source,
                          waiting.delivered_kg, waiting.energy_wh, waiting.user_minutes, waiting.trips),
                         ("no_technician", 1, "rent", 10, 600, 12, 1))
        self.assertEqual((result.machines[0].cycles, result.machines[1].cycles,
                          result.remaining_market.repairs[0].parts, result.remaining_market.access[0].slots),
                         (12, 15, 1, 0))
        self.assertEqual(result.remaining_market.technician_slots, (("local", 0),))
        self.assertEqual(dict(result.balances), {1: 34, 2: 5, 3: 20, 4: 16})
        self.assertEqual(clear_quarter(3, delayed.machines[::-1], dict(delayed.balances),
                                      plans[::-1], market), result)

    def test_unfunded_warranty_has_no_free_repair_and_own_cash_can_cover(self):
        unit = Machine(1, 1, 1, "local", "basic", 0, 10,
                       (Component("bearing", failed=True),), warranty=Warranty(9, 4),
                       parts_through=1)
        plan = Plan(1, "local", 2, "repair", 1)
        quote = RepairOffer("local", "bearing", 2, 20, 1)
        market = Market((quote,), (("local", 1),))
        refused = clear_quarter(2, (unit,), {1: 0, 2: 0}, (plan,),
                                replace(market, insolvent_warrantors=(9,)))
        self.assertEqual((refused.outcomes[0].warranty_status, refused.payments,
                          refused.outcomes[0].action_result, refused.outcomes[0].delivered_kg),
                         ("payer_insolvent", (), "unaffordable_repair", 0))
        self.assertEqual(refused.remaining_market.repairs, (quote,))
        just_funded = clear_quarter(2, (unit,), {1: 20, 2: 0, 9: 19}, (plan,), market)
        self.assertEqual((just_funded.outcomes[0].warranty_status, just_funded.payments[0].payer,
                          just_funded.outcomes[0].delivered_kg), ("payer_unfunded", 1, 10))
        covered = clear_quarter(2, (unit,), {1: 0, 2: 0, 9: 20}, (plan,), market)
        self.assertEqual((covered.outcomes[0].warranty_status, covered.payments[0].payer,
                          covered.outcomes[0].delivered_kg), ("covered", 9, 10))
        self_supplied = clear_quarter(2, (unit,), {1: 20, 9: 0}, (plan,),
                                      replace(market, repairs=(replace(quote, provider=9),)))
        self.assertEqual((self_supplied.outcomes[0].warranty_status, self_supplied.payments,
                          self_supplied.remaining_market.repairs[0].parts), ("covered", (), 0))
        expired_support = replace(market, repairs=(replace(quote, manufacturer_supply=True),))
        blocked = clear_quarter(2, (unit,), {1: 0, 2: 0, 9: 20}, (plan,), expired_support)
        self.assertEqual((blocked.outcomes[0].action_result, blocked.payments),
                         ("manufacturer_support_expired", ()))
        with self.assertRaisesRegex(ValueError, "missing cash account"):
            clear_quarter(2, (unit,), {1: 0, 2: 0}, (plan,), market)

    def test_upgrade_waits_for_delivery_resale_preserves_serial_and_retirement_is_separate(self):
        old = Machine(1, 1, 1, "local", "basic", 0, 10, (Component("bearing"),),
                      energy_wh_per_cycle=700)
        new = replace(old, serial=2, owner=3, user=None, vintage=1, energy_wh_per_cycle=200)
        upgrade = Plan(1, "local", 3, "upgrade", 2)
        balances = {1: 100, 2: 25, 3: 0}
        sale = Market(sales=(SaleOffer(2, 90, ready_at=2),))
        waiting = clear_quarter(1, (old, new), balances, (upgrade,), sale)
        self.assertEqual((waiting.outcomes[0].action_result, waiting.outcomes[0].energy_wh,
                          waiting.machines[1].owner, waiting.payments),
                         ("delivery_pending", 2100, 3, ()))
        upgraded = clear_quarter(2, waiting.machines, dict(waiting.balances), (upgrade,), sale)
        self.assertEqual([e.kind for e in upgraded.events], ["first_sale", "elective_upgrade"])
        self.assertEqual([(m.serial, m.owner, m.user, m.retired_at, m.cycles) for m in upgraded.machines],
                         [(1, 1, None, None, 3), (2, 1, 1, None, 3)])
        self.assertEqual(upgraded.outcomes[0].energy_wh, 600)
        self.assertEqual(dict(upgraded.balances), {1: 10, 2: 25, 3: 90})
        resale = clear_quarter(3, upgraded.machines, dict(upgraded.balances),
                               (Plan(2, "local", 3, "buy", 1),),
                               Market(sales=(SaleOffer(1, 20),)))
        self.assertEqual([(m.serial, m.owner, m.user, m.retired_at, m.cycles) for m in resale.machines],
                         [(1, 2, 2, None, 6), (2, 1, 1, None, 3)])
        self.assertEqual([(e.kind, e.previous_owner) for e in resale.events], [("resale", 1)])
        self.assertEqual(dict(resale.balances), {1: 30, 2: 5, 3: 90})
        retired = clear_quarter(4, resale.machines, dict(resale.balances),
                                (Plan(2, "local", 3, "retire", 1),))
        self.assertEqual((retired.events[0].kind, retired.machines[0].retired_at,
                          retired.outcomes[0].unmet_kg), ("working_retired", 4, 15))
        self.assertEqual({m.serial for m in retired.machines}, {1, 2})

    def test_failed_unit_left_after_replacement_can_be_retired_by_owner(self):
        failed = Machine(1, 1, 1, "local", "basic", 0, 3, (Component("bearing", failed=True),))
        available = replace(failed, serial=2, owner=2, user=None, components=(Component("bearing"),))
        bought = clear_quarter(0, (failed, available), {1: 10, 2: 0},
                               (Plan(1, "local", 3, "buy", 2),), Market(sales=(SaleOffer(2, 10),)))
        self.assertEqual((bought.events[1].kind, bought.machines[0].user),
                         ("failed_unit_replaced", None))
        retired = clear_quarter(1, bought.machines, dict(bought.balances),
                                (Plan(1, "local", 3, "retire", 1),))
        self.assertEqual((retired.events[0].kind, retired.machines[0].retired_at,
                          retired.machines[1].user, retired.outcomes[0].delivered_kg),
                         ("failed_retired", 1, 1, 15))

    def test_liquidity_from_d04_can_limit_durable_access_without_removing_demand(self):
        from lab.households import Basket, Budget, Household, Housing, Need, Plan as BudgetPlan, Work
        from lab.households import clear_quarter as budget_quarter

        home = Household(1, 2, "local", 0, Housing("owner", 1))
        basket = Basket("local", 2, (Need("housing", 1, 10, F(1, 2)), Need("food", 1, 20, F(1, 2))))
        budget, = budget_quarter(1, (BudgetPlan(Budget(home, basket, Work(30, 1))),))
        new = Machine(1, 2, None, "local", "basic", 1, 3, (Component("bearing"),))
        shared = AccessOffer("local", "share", 2, 10, 1, 2, 300)
        market = Market(sales=(SaleOffer(1, 11),), access=(shared,))
        plan = Plan(1, "local", 3, "buy", 1, substitute="share")
        poor = clear_quarter(1, (new,), {1: budget.state.liquid_ticks, 2: 0}, (plan,), market)
        self.assertEqual((poor.outcomes[0].action_result, poor.outcomes[0].requested_kg,
                          poor.outcomes[0].delivered_kg, poor.outcomes[0].unmet_kg,
                          poor.outcomes[0].service_source, poor.machines[0].owner),
                         ("unaffordable_purchase", 15, 10, 5, "share", 2))
        rich = clear_quarter(1, (new,), {1: 11, 2: 0}, (plan,), market)
        self.assertEqual((rich.outcomes[0].delivered_kg, rich.machines[0].owner), (15, 1))
        self.assertEqual((budget.state.liquid_ticks, dict(poor.balances)), (10, {1: 0, 2: 10}))

    def test_unused_machines_remain_in_stock_and_lower_use_loses_service(self):
        unit = Machine(1, 1, 1, "local", "basic", 0, 3, (Component("bearing"),),
                       energy_wh_per_cycle=450)
        plan = Plan(1, "local", 3, "keep", exposure_cycles=3)
        using = clear_quarter(1, (unit,), {1: 0}, (plan,))
        waiting = clear_quarter(1, (unit,), {1: 0}, (replace(plan, action="wait", exposure_cycles=0),))
        self.assertEqual((using.machines[0].cycles, using.outcomes[0].delivered_kg,
                          using.outcomes[0].energy_wh), (3, 15, 1350))
        self.assertEqual((waiting.machines[0].cycles, waiting.outcomes[0].unmet_kg,
                          waiting.outcomes[0].energy_wh), (0, 15, 0))
        self.assertEqual((waiting.machines[0].owner, waiting.machines[0].user, waiting.events),
                         (1, 1, ()))

    def test_empty_and_invalid_title_or_exposure(self):
        self.assertEqual(clear_quarter(0, (), {}, ()).outcomes, ())
        unit = Machine(1, 1, 1, "local", "basic", 0, 3, (Component("bearing"),))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            clear_quarter(1, (unit, replace(unit, serial=2)), {1: 0}, ())
        with self.assertRaisesRegex(ValueError, "unassigned"):
            clear_quarter(1, (unit,), {1: 0}, (), Market(sales=(SaleOffer(1, 0),)))
        with self.assertRaisesRegex(ValueError, "exposure"):
            clear_quarter(1, (unit,), {1: 0}, (Plan(1, "local", 4, "keep", exposure_cycles=4),))

    def test_repair_option_for_working_machine_keeps_the_same_default_failure_exposure(self):
        unit = Machine(1, 1, 1, "local", "basic", 0, 3,
                       (Component("bearing", wear_rate=100),))
        plan = Plan(1, "local", 3, "repair", 1)
        result = clear_quarter(0, (unit,), {1: 0}, (plan,))
        self.assertEqual((result.events[0].component, result.outcomes[0].action_result,
                          result.outcomes[0].delivered_cycles), ("bearing", "no_parts", 0))

    def test_unlisted_purchase_differs_from_an_invalid_listing(self):
        request = Plan(1, "local", 3, "buy", 999)
        missing = clear_quarter(1, (), {1: 200}, (request,))
        self.assertEqual(missing.outcomes[0].action_result, "no_sale_offer")
        self.assertEqual(missing.outcomes[0].delivered_cycles, 0)
        self.assertEqual(missing.payments, ())
        with self.assertRaisesRegex(ValueError, "sale requires a working"):
            clear_quarter(1, (), {1: 200}, (request,), Market(sales=(SaleOffer(999, 90),)))

    def test_competing_buyers_cannot_double_sell_stock_or_use_same_quarter_receipts(self):
        stock = (
            Machine(1, 4, None, "local", "basic", 0, 3, (Component("bearing"),)),
            Machine(2, 2, None, "local", "basic", 0, 3, (Component("bearing"),), commissioned=True),
        )
        market = Market(sales=(SaleOffer(1, 10), SaleOffer(2, 10)))
        balances = {1: 10, 2: 0, 3: 10, 4: 0, 5: 10}
        plans = (
            Plan(1, "local", 1, "buy", 2), Plan(2, "local", 1, "buy", 1),
            Plan(3, "local", 1, "buy", 1), Plan(5, "local", 1, "buy", 1),
        )
        result = clear_quarter(0, stock, balances, plans[::-1], market)
        self.assertEqual([row.action_result for row in result.outcomes],
                         ["purchased", "unaffordable_purchase", "purchased", "no_sale_offer"])
        self.assertEqual([(m.serial, m.owner) for m in result.machines], [(1, 3), (2, 1)])
        self.assertEqual(result.remaining_market.sales, ())
        replay = balances.copy()
        for payment in result.payments:
            replay[payment.payer] -= payment.ticks
            replay[payment.recipient] += payment.ticks
        self.assertEqual(dict(result.balances), replay)
        self.assertEqual(replay, {1: 0, 2: 10, 3: 0, 4: 10, 5: 10})
