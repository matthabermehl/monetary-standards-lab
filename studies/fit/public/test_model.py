"""End-to-end synthetic transactions, including interruptions and unfunded plans."""
from dataclasses import replace
from unittest import TestCase
from studies.fit.growing.model import innovations
from studies.fit.housing.test_model import fixture
from . import model, trade, volume


def synthetic(n=24, **changes):
    base = fixture(n)
    labour = tuple(model.Staff(1_000_000, 210_000, 1_000_000, 230_000) for _ in range(n+1))
    policy = model.design(base.policy, labour, trade.Basis(.32, .17, .53, 1.4),
                          (trade.Signal(fx=1.4),) * n)
    return replace(base, policy=replace(policy, **changes))


def example(case):
    return model.run(innovations(151025, len(case.oil)), case.p, case.labour, case.policy, case.oil)


class PublicTest(TestCase):
    def test_opening_split_preserves_each_firms_inventory_and_capital(self):
        run = example(synthetic(1))
        self.assertIsNone(run.failure)
        row, state, detail = run.rows[0], run.states[0], run.details[0]
        last = run.prefix.rows[-1]
        earlier, pooled = run.prefix.states[-2:]
        inherited = run.prefix.details[-1].stocks
        withdrawn = last.public - detail.services.procurement_lots
        self.assertGreater(withdrawn, 0)
        self.assertEqual(row.produced, last.produced - withdrawn)
        self.assertEqual(row.produced, sum(state.produced))
        self.assertEqual(row.investment + detail.services.capital_lots, last.investment)
        self.assertEqual(row.produced - detail.setup - row.purchases - row.public - row.investment,
                         row.inventory - run.prefix.rows[-2].inventory)
        self.assertEqual(state.inventory, pooled.inventory)
        self.assertEqual(detail.services.capital_stock_lots, sum(x[3] for x in inherited))
        for i, original in enumerate(inherited):
            with self.subTest(firm=i):
                removed = pooled.produced[i] - state.produced[i]
                self.assertGreaterEqual(removed, 0)
                self.assertEqual(removed, pooled.sales[i] - state.sales[i])
                self.assertEqual(removed, pooled.final[i] - state.final[i])
                self.assertEqual(state.inventory[i] - earlier.inventory[i],
                                 state.produced[i] - state.sales[i] - detail.route.resource_cost[i])
                self.assertEqual(detail.stocks[i], (*original[:3], 0, original[4]))
                self.assertEqual(state.capital[i], pooled.capital[i] - original[3])

    def test_three_bond_holders_through_maturity_and_remittance(self):
        # Without the extra levy, a deficit calls all three buyers in quarter one.
        run = example(synthetic(broad_levy=0))
        self.assertIsNone(run.failure)
        first = run.details[1].auction
        for holder in ("domestic", "foreign", "central"):
            self.assertGreater(getattr(first, "issued_" + holder), 0)
            self.assertGreater(getattr(run.details[2].auction, "interest_" + holder), 0)
        self.assertEqual(first.interest, 0)
        for t, d in enumerate(run.details[1:], 1):
            before = run.details[t-1]
            old, now = run.rows[t-1].book, run.rows[t].book
            a = d.auction
            for holder in ("domestic", "foreign", "central"):
                with self.subTest(quarter=t, holder=holder):
                    issued = getattr(a, "issued_" + holder)
                    due = getattr(run.details[t-20].auction, "issued_" + holder) if t > 20 else 0
                    self.assertEqual(getattr(a, "matured_" + holder), due)
                    prior = sum(b.principal for b in before.treasury.bonds if b.holder == holder)
                    outstanding = sum(b.principal for b in d.treasury.bonds if b.holder == holder)
                    self.assertEqual(outstanding, prior + issued - due)
                    if holder != "central":
                        self.assertEqual(getattr(a, holder + "_delta"),
                                         due + getattr(a, "interest_" + holder) - issued)
            self.assertEqual(a.remittance, before.treasury.central_equity)
            self.assertEqual(d.treasury.central_equity, a.interest_central)
            self.assertEqual((now.reserves - now.advance) - (old.reserves - old.advance),
                             a.issued_central - a.matured_central - a.interest_central + a.remittance)
            self.assertEqual(d.trade.state.cash, before.trade.state.cash + sum(d.trade.import_cost)
                             - d.trade.export_receipts + a.foreign_delta)

    def test_consumer_deflator_updates_beliefs_then_next_policy_signal(self):
        run = example(synthetic(7))
        self.assertIsNone(run.failure)
        prices = [v.price for v in volume.measure(run.rows, run.details)]
        self.assertNotAlmostEqual(prices[1], run.rows[1].price)
        history = [q.price for q in run.prefix.rows[-5:-1]] + prices
        for t, row in enumerate(run.rows[1:], 1):
            state = run.states[t]
            self.assertAlmostEqual(state.belief.error + state.expected,
                                   (prices[t] / prices[t-1])**4 - 1)
            self.assertAlmostEqual(row.inflation_signal, history[t+3] / history[t-1] - 1)

    def test_live_budget_and_physical_closure(self):
        result = example(synthetic())
        self.assertIsNone(result.failure)
        self.assertEqual(len(result.rows), 25)
        measures = volume.measure(result.rows, result.details)
        self.assertEqual(result.rows[0].capital + result.details[0].services.capital_stock_lots,
                         result.prefix.rows[-1].capital)
        for t in range(1, len(result.rows)):
            row, state, d = result.rows[t], result.states[t], result.details[t]
            before = result.details[t-1]
            self.assertEqual(sum(result.allocations[t]), row.investment + d.services.capital_lots)
            self.assertTrue(all(x[3] == 0 for x in d.stocks))
            self.assertEqual(row.public, d.services.procurement_lots + d.services.capital_lots)
            self.assertLessEqual(d.protected + state.high_savings.locked, row.book.high)
            self.assertEqual(d.trade.state.cash, before.trade.state.cash + d.auction.foreign_delta
                             + sum(d.trade.import_cost) - d.trade.export_receipts)
            self.assertEqual(d.treasury.cash, before.treasury.cash + row.tax_low + row.tax_high
                             + d.auction.remittance + d.auction.issued - d.auction.debt_service
                             - d.services.spending_ticks)
            self.assertAlmostEqual(measures[t].contribution.output,
                                   measures[t].output / measures[t-1].output - 1)
