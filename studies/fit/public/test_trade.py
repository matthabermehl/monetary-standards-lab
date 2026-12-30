"""Regression coverage for household funding, foreign deposits and FX."""
from dataclasses import replace
import unittest

from . import trade


class TradeTest(unittest.TestCase):
    def setUp(self):
        self.basis = trade.Basis(.36, .17, .55, 1.25)
        self.state = trade.State(80_000_000_000, self.basis.fx)
        self.budget = (190_000_000_000, 390_000_000_000)
        self.quote = 1_000_000

    def orders(self, *, state=None, signal=trade.Signal(), **options):
        return trade.prepare(self.basis, self.state if state is None else state, signal,
                             budgets=self.budget, quote=self.quote, scale=1_000_000,
                             students=9_000, **options)

    def test_funded_orders_at_representative_scale(self):
        orders = self.orders()
        self.assertEqual(orders.imports, (104_500, 214_500))
        self.assertEqual(orders.domestic, (85_500, 175_500))
        self.assertEqual(orders.exports, (61_200, 289_800, 9_000))
        self.assertEqual(orders.import_cost, (104_500_000_000, 214_500_000_000))
        result = trade.close(orders, (56_200, 240_000, 8_000))
        self.assertEqual(result.export_receipts, 304_200_000_000)
        self.assertEqual(result.state.cash, 94_800_000_000)
        self.assertEqual(result.state.net_exports, -.0148)
        self.assertEqual(result.import_quote, self.quote)

    def test_export_cash_carry_is_funded_and_import_pass_through_is_partial(self):
        no_cash = trade.State(0, self.basis.fx)
        full = self.orders(state=no_cash, signal=trade.Signal(import_prices=1.2))
        carry = self.orders(state=no_cash, signal=trade.Signal(import_prices=1.2),
                            cash_buffer_bps=1000, pass_through=.25)
        self.assertEqual(carry.import_quote, 1_050_000)
        self.assertEqual(full.import_quote, 1_200_000)
        close = trade.close(carry, carry.exports)
        self.assertGreaterEqual(close.state.cash, sum(carry.import_cost)//10)
        self.assertLess(close.state.cash, sum(carry.import_cost)//10 + self.quote)
        self.assertEqual(close.state.cash + close.export_receipts, sum(close.import_cost))
        with self.assertRaises(ValueError):
            self.orders(cash_buffer_bps=-1)

    def test_no_buyer_without_receipts_or_cash(self):
        state = trade.State(0, self.basis.fx)
        orders = trade.prepare(self.basis, state, trade.Signal(), budgets=(0, 0),
                               quote=self.quote, scale=1_000_000, students=9_000)
        self.assertEqual(orders.exports, (0, 0, 0))
        self.assertEqual(trade.close(orders, (0, 0, 0)).state, state)
        with self.assertRaises(ValueError):
            trade.close(orders, (0, 0, 1))

    def test_same_quarter_receipts_then_remaining_cash(self):
        orders = self.orders(state=trade.State(0, self.basis.fx))
        self.assertEqual(sum(orders.exports), 319_000)
        result = trade.close(orders, orders.exports)
        self.assertEqual(result.state.cash, 0)
        unfilled = trade.close(orders, (0, 0, 0))
        following = self.orders(state=unfilled.state, fixed_fx=True)
        self.assertEqual(unfilled.state.cash, 319_000_000_000)
        self.assertEqual(sum(following.exports), 360_000)
        with self.assertRaises(ValueError):
            trade.close(orders, (orders.exports[0] + 1, *orders.exports[1:]))

    def test_currency_passes_through_and_group_budgets_hold(self):
        stronger_usd = self.orders(signal=trade.Signal(fx=1.70))
        base = self.orders()
        self.assertGreater(stronger_usd.fx, base.fx)
        self.assertGreater(stronger_usd.import_quote, base.import_quote)
        self.assertLess(sum(stronger_usd.imports), sum(base.imports))
        self.assertGreater(sum(stronger_usd.exports), sum(base.exports))
        for budget, spent, domestic in zip(self.budget, stronger_usd.import_cost,
                                           stronger_usd.domestic):
            self.assertLessEqual(spent + domestic*self.quote, budget)
            self.assertLess(budget-spent-domestic*self.quote, self.quote)
        fixed = self.orders(signal=trade.Signal(fx=1.70), fixed_fx=True)
        self.assertEqual(fixed, base)

    def test_world_demand_oil_and_us_price_have_separate_effects(self):
        base = self.orders()
        foreign = self.orders(signal=trade.Signal(foreign_demand=1.10), fixed_fx=True)
        oil = self.orders(signal=trade.Signal(oil=.6), fixed_fx=True)
        flat = self.orders(signal=trade.Signal(oil=.6), fixed_fx=True, fixed_commodity=True)
        self.assertGreater(foreign.exports[1], base.exports[1])
        self.assertGreater(foreign.exports[0], base.exports[0])
        self.assertLess(oil.exports[0], base.exports[0])
        self.assertEqual(oil.exports[1:], base.exports[1:])
        self.assertEqual(flat, base)

        foreign_price = self.orders(signal=trade.Signal(import_prices=1.25),
                                    reference_quote=1_000_000, fixed_fx=True)
        self.assertEqual(foreign_price.import_quote, 1_250_000)
        self.assertLess(sum(foreign_price.imports), sum(base.imports))

    def test_next_fx_responds_to_settled_trade_balance(self):
        base = self.orders()
        deficit = self.orders(state=replace(self.state, net_exports=-.10))
        surplus = self.orders(state=replace(self.state, net_exports=.10))
        self.assertGreater(deficit.fx, base.fx)
        self.assertLess(surplus.fx, base.fx)

    def test_opening_snapshot_has_no_trade(self):
        result = trade.snapshot(self.basis, 10, quote=self.quote)
        self.assertEqual(result.state, trade.State(10, self.basis.fx))
        self.assertEqual(result.import_quote, self.quote)
        self.assertEqual(result.export_receipts, 0)
        self.assertEqual(result.exports, (0, 0, 0))
        self.assertEqual(result.imports, (0, 0))


if __name__ == "__main__":
    unittest.main()
