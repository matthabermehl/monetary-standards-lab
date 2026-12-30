"""Independent exact-cash examples for foreign sovereign saving and trade."""
import unittest
from . import external as x
from studies.fit.public import trade


class ExternalTest(unittest.TestCase):
    def test_replenishment_uses_only_the_remaining_stock_gap(self):
        # Max target implies a 100-tick reserve against prior receipts of 1000.
        for held, bps in ((0, 250), (60, 100), (100, 0), (110, 0)):
            state = x.State(40, held, 10000)
            new = x.replenish(state, 1000)
            self.assertEqual(new.cash, state.cash)
            self.assertEqual(x.trade_controls(new, mode="stock"), (40, bps))
            closed = x.settle(new, imports=1000, exports=1000-bps//10, mode="stock")
            self.assertEqual(closed.investor, held+bps//10)
        self.assertEqual(x.replenish(x.State(0, 20, 10000), 0).retention_bps, 0)
        with self.assertRaises(ValueError):
            x.replenish(state, -1)

    def test_opening_partitions_one_existing_deposit(self):
        s = x.opening(101)
        self.assertEqual((s.working, s.investor, s.cash), (91, 10, 101))
        self.assertEqual(x.opening(0).cash, 0)

    def test_receipts_retained_for_later_auction_not_residual_buyer(self):
        p = x.prepare(x.opening(0), rate=.04, outside_rate=.02)
        self.assertEqual(p.bid, 0)
        cash, withheld = x.trade_controls(p.state)
        self.assertEqual(cash, 0)
        reserve = 1000 * withheld // 10000
        s = x.settle(p.state, imports=1000, exports=1000-reserve, bid=p.bid)
        self.assertEqual((s.cash, s.investor, s.working), (reserve, reserve, 0))
        nxt = x.prepare(s, rate=.04, outside_rate=.02)
        self.assertGreater(nxt.bid, 0)
        bought = x.settle(nxt.state, issued=nxt.bid, bid=nxt.bid)
        self.assertEqual(bought.cash+nxt.bid, reserve)

    def test_net_new_bid_allows_same_quarter_service_rollover(self):
        s = x.State(working=70, investor=30)
        end = x.settle(s, issued=85, debt_service=60, bid=25)
        self.assertEqual((end.cash, end.working, end.investor), (75, 70, 5))
        with self.assertRaises(ValueError):
            x.settle(s, issued=86, debt_service=60, bid=25)
        with self.assertRaises(ValueError):
            x.settle(s, issued=91, debt_service=60, bid=100)

    def test_adjustment_gradual_and_adverse_yield_releases_trade_cash(self):
        start = x.State(0, 1000)
        one = x.prepare(start, rate=.01, outside_rate=.04)
        two = x.prepare(one.state, rate=.01, outside_rate=.04)
        self.assertEqual((one.state.investor, two.state.investor), (750, 563))
        self.assertEqual((one.bid, one.target_bps, one.state.cash), (0, 0, 1000))
        self.assertGreater(one.state.working, start.working)
        depreciation = x.prepare(x.opening(1000), rate=.04, outside_rate=.02,
                                 expected_fx_change=.05)
        attractive = x.prepare(x.opening(1000), rate=.04, outside_rate=.02)
        self.assertLess(depreciation.bid, attractive.bid)
        self.assertLess(depreciation.target_bps, attractive.target_bps)

    def test_legacy_controls_and_integer_conservation_every_quarter(self):
        for mode, buffer in (("exhaustion", 0), ("fixed_buffer", 1000), ("portfolio", None)):
            state = x.opening(1003)
            cumulative = state.cash
            for quarter in range(12):
                p = x.prepare(state, rate=.06, outside_rate=.02, mode=mode)
                spendable, retained = x.trade_controls(p.state, mode=mode)
                if buffer is not None:
                    self.assertEqual((spendable, retained), (state.cash, buffer))
                issued = p.bid // 2
                service = 17
                after_issue = x.settle(p.state, issued=issued, debt_service=service,
                                      bid=p.bid, mode=mode)
                spendable, retained = x.trade_controls(after_issue, mode=mode)
                imports = 101 + quarter
                exports = spendable + imports - imports*retained//10000
                state = x.settle(after_issue, imports=imports, exports=exports, mode=mode)
                cumulative += service-issued+imports-exports
                self.assertEqual(state.cash, cumulative)
                if mode == "exhaustion":
                    self.assertEqual(state.cash, 0)
                elif mode == "fixed_buffer":
                    self.assertEqual(state.cash, imports//10)

    def test_real_trade_entrypoint_keeps_one_full_foreign_deposit(self):
        basis = trade.Basis(.4, .3, .2, 1.)
        opening = x.opening(1000)
        p = x.prepare(opening, rate=.04, outside_rate=.02)
        auction = x.settle(p.state, issued=p.bid, debt_service=11, bid=p.bid)
        cash, buffer = x.trade_controls(auction)
        order = trade.prepare(basis, trade.State(cash, 1.), trade.Signal(),
                              budgets=(500, 500), quote=1, scale=10000,
                              students=10, cash_buffer_bps=buffer)
        delivered = trade.close(order, order.exports)
        closed = x.settle(auction, imports=sum(delivered.import_cost),
                          exports=delivered.export_receipts)
        self.assertEqual(closed.working, delivered.state.cash-
                         sum(delivered.import_cost)*buffer//10000)
        self.assertEqual(closed.cash, 1000+11-p.bid+sum(delivered.import_cost)-
                         delivered.export_receipts)
        self.assertGreater(closed.investor, 0)
        self.assertGreater(delivered.export_receipts, 0)

    def test_deliberate_overspend_and_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            x.settle(x.State(9, 100), exports=10)
        for call in (lambda: x.opening(-1), lambda: x.State(True, 0),
                     lambda: x.prepare(x.opening(10), rate=float('nan'), outside_rate=.02),
                     lambda: x.trade_controls(x.opening(10), mode='unknown'),
                     lambda: x.settle(x.opening(10), imports=-1)):
            with self.assertRaises(ValueError):
                call()


if __name__ == '__main__':
    unittest.main()
