"""Synthetic supplier failures through the existing equipment market."""

from unittest import TestCase

from studies.fit.adaptive import market

from . import network


WEIGHTS = ((1, 0, 2, 1, 0), (0, 1, 2, 1, 0), (0, 0, 1, 0, 0),
           (0, 0, 0, 1, 0), (0, 0, 3, 0, 1))
SHIPMENTS = ((2, 0, 0, 8, 0), (0, 2, 0, 8, 0), (0,) * 5,
             (0, 0, 0, 10, 0), (0, 0, 0, 0, 2))
ACTIVE = (True, True, False, True, True)
INVENTORY = (10, 10, 0, 10, 10)
REQUESTED = (8, 8, 0, 0, 8)


def plan(state=None, **changes):
    inputs = dict(active=ACTIVE, shipments=SHIPMENTS, inventory=INVENTORY,
                  requested=REQUESTED)
    inputs.update(changes)
    return network.plan(WEIGHTS, state, **inputs)


class SupplierNetworkTests(TestCase):
    def test_closed_source_qualifies_after_two_observations(self):
        waiting = plan()
        self.assertIs(waiting.matrix, WEIGHTS)
        self.assertEqual(waiting.state.outage, (0, 0, 1, 0, 0))
        self.assertEqual(waiting.blocked, (4, 4, 0, 0, 6))
        self.assertEqual(waiting.resource_cost, (0,) * 5)
        ready = plan(waiting.state)
        self.assertEqual(ready.state.outage, (0, 0, 2, 0, 0))
        self.assertEqual(ready.capacity, (0, 0, 0, 4, 0))
        self.assertEqual(ready.redirected[0], (0, 0, 0, 2, 0))
        self.assertEqual(ready.redirected[1], (0, 0, 0, 2, 0))
        self.assertEqual(ready.matrix[0], (2, 0, 2, 4, 0))
        self.assertEqual(ready.matrix[1], (0, 2, 2, 4, 0))
        self.assertEqual(ready.matrix[4], WEIGHTS[4])
        self.assertEqual(ready.blocked, (2, 2, 0, 0, 6))
        self.assertEqual(ready.resource_cost, (0, 0, 0, 1, 0))

    def test_stock_cap_and_cash_rationing_are_both_binding(self):
        ready = plan(plan().state)
        goods = (5, 5, 0, 5, 2)
        usable, cost = network.charge(ready, goods)
        self.assertEqual(usable, (5, 5, 0, 4, 2))
        result = market.clear(REQUESTED, ready.matrix, usable, (20, 100, 0, 0, 100), 10)
        self.assertEqual(result.shipments[0], (2, 0, 0, 1, 0))
        self.assertEqual(result.shipments[1], (0, 2, 0, 3, 0))
        self.assertEqual(result.shipments[4], (0, 0, 0, 0, 2))
        self.assertEqual(result.cash, (10, 70, 0, 40, 100))
        self.assertEqual(tuple(sum(column) + stock + lost for column, stock, lost in
                               zip(zip(*result.shipments), result.remaining, cost)), goods)
        with self.assertRaisesRegex(ArithmeticError, "stock"):
            network.charge(ready, (5, 5, 0, 4, 2))

    def test_recent_external_dispatch_and_stock_are_required(self):
        last = plan().state
        nothing = tuple((0,) * 5 for _ in REQUESTED)
        reset = plan(last, shipments=nothing)
        self.assertIs(reset.matrix, WEIGHTS)
        waiting = plan(reset.state)
        self.assertIs(waiting.matrix, WEIGHTS)
        limited = plan(waiting.state, inventory=(10, 10, 0, 2, 10))
        self.assertEqual(limited.capacity, (0, 0, 0, 1, 0))
        self.assertEqual(limited.redirected[0][3], 1)
        self.assertEqual(limited.redirected[1][3], 0)
        self.assertEqual(limited.resource_cost[3], 1)

    def test_remaining_orders_can_use_a_second_qualified_seller(self):
        matrix = ((1, 0, 8, 2, 1), *WEIGHTS[1:])
        shipments = ((2, 0, 0, 8, 20), *SHIPMENTS[1:])
        requested = (12, 8, 0, 0, 8)
        inputs = dict(active=ACTIVE, shipments=shipments, inventory=INVENTORY, requested=requested)
        last = network.plan(matrix, None, **inputs)
        current = network.plan(matrix, last.state, **inputs)
        self.assertEqual(current.capacity, (0, 0, 0, 4, 5))
        # Buyer 0 initially proposes 5 and 3 diverted lots to the two sellers.
        # Seller 3 accepts 2 lots from each buyer. Seller 4 can take 2 more.
        self.assertEqual(current.redirected[0], (0, 0, 0, 2, 5))
        self.assertEqual(current.redirected[1], (0, 0, 0, 2, 0))
        self.assertEqual(current.matrix[0], (1, 0, 1, 4, 6))
        self.assertEqual(current.blocked, (1, 2, 0, 0, 6))

    def test_fresh_defaults_and_restarts_use_the_original_route(self):
        last = plan().state
        new_default = plan(last, available=(True, True, False, False, True))
        self.assertIs(new_default.matrix, WEIGHTS)
        resumed = plan(last, available=(True,) * 5)
        self.assertIs(resumed.matrix, WEIGHTS)
        self.assertEqual(resumed.blocked, (0,) * 5)
        operated = plan(resumed.state, active=(True,) * 5)
        self.assertEqual(operated.state.outage, (0,) * 5)
        failed_again = plan(operated.state)
        self.assertIs(failed_again.matrix, WEIGHTS)

    def test_disabled_switch_reproduces_clearing(self):
        unchanged = plan(plan().state, enabled=False)
        self.assertIs(unchanged.matrix, WEIGHTS)
        self.assertEqual(unchanged.redirected, ((0,) * 5,) * 5)
        usable, cost = network.charge(unchanged, INVENTORY)
        self.assertEqual(cost, (0,) * 5)
        money = (100,) * 5
        self.assertEqual(market.clear(REQUESTED, unchanged.matrix, usable, money, 10),
                         market.clear(REQUESTED, WEIGHTS, INVENTORY, money, 10))
