"""Exact synthetic term-fund examples through the cash and contract APIs."""
from fractions import Fraction
import unittest

from lab.contracts import LoanTerms
from lab.ledger import Ledger
from lab.pool import PoolError, Sale, TermFund
from lab.pool.custody import Custody, Fee, matched_custody, matched_value
from lab.state import Account, Actor, Amount, Event, Period, Stamp, Unit


MONEY = Unit("base", "currency", 1)


def at(quarter, sequence):
    return Stamp(Period(quarter), 0, sequence)


def fund():
    return TermFund(MONEY, "pool", {"pool": 0, "saver": 100, "borrower": 25, "provider": 0,
                                    "buyer": 10, "custodian": 0}, cost_reserve=10, horizon=3)


def terms(principal):
    return LoanTerms(principal, 4, 4, "level", Fraction(0), 100)


class PoolTest(unittest.TestCase):
    def test_prefunding_and_surprise_invoice_report_separate_results(self):
        pool = fund()
        self.assertTrue(pool.subscribe(at(0, 1), "subscription", "saver", 100, Fraction(105), Fraction(100)).accepted)
        self.assertFalse(pool.commit_draw(at(0, 2), "too-large", "borrower", terms(91), due=Period(0)).accepted)
        self.assertTrue(pool.commit_draw(at(0, 3), "loan", "borrower", terms(90), due=Period(0)).accepted)
        self.assertEqual(pool.unencumbered_cash, 0)
        pool.draw(at(0, 4), "loan")
        self.assertEqual(pool.cash["pool"], 10)
        self.assertEqual(pool.invoice(at(0, 5), "scheduled", "provider", 10, due=Period(0)).unpaid, 0)
        self.assertEqual(pool.breaches, ())
        self.assertEqual(pool.invoice(at(1, 1), "surprise", "provider", 7, due=Period(1)).unpaid, 7)
        pool.close_quarter(at(1, 2))
        self.assertEqual([(row.obligation_id, row.shortfall) for row in pool.breaches], [("surprise", 7)])
        self.assertEqual(sum(pool.cash.values()), 135)

    def test_d01_collections_liquidate_unsold_claim_once_without_par_promise(self):
        pool = fund()
        pool.subscribe(at(0, 1), "subscription", "saver", 100, Fraction(105), Fraction(100))
        pool.commit_draw(at(0, 2), "loan", "borrower", terms(90), due=Period(0))
        pool.draw(at(0, 3), "loan")
        payment = pool.service(at(1, 1), "loan", earnings=100, protected=0)
        self.assertEqual(payment.payment_ticks, 22)
        self.assertEqual(pool.distribute(at(1, 2), "distribute", 60), {"saver": 22})
        self.assertEqual(pool.breaches, ())
        pool.service(at(2, 1), "loan", earnings=100, protected=pool.cash["borrower"])
        pool.service(at(3, 1), "loan", earnings=100, protected=pool.cash["borrower"])
        report = pool.liquidate(at(3, 2))
        self.assertEqual([(row.claim_id, row.face, row.proceeds) for row in report.claims],
                         [("loan", 68, 0)])
        self.assertEqual(report.payout, {"saver": 10})
        self.assertEqual(pool.cash["saver"], 32)
        before = (pool.cash, pool.journal)
        with self.assertRaisesRegex(PoolError, "liquidated"):
            pool.liquidate(at(3, 3))
        self.assertEqual((pool.cash, pool.journal), before)

    def test_subscription_is_voluntary_and_zero_approvals_still_keep_fixed_cost(self):
        pool = fund()
        self.assertFalse(pool.subscribe(at(0, 1), "declines", "saver", 100, Fraction(105), Fraction(110)).accepted)
        refusal = pool.commit_draw(at(0, 2), "loan", "borrower", terms(12), due=Period(0))
        self.assertEqual(refusal.reason, "no_subscriptions")
        before = (pool.cash, pool.journal)
        with self.assertRaisesRegex(PoolError, "no unpaid draw"):
            pool.draw(at(0, 3), "loan")
        self.assertEqual((pool.cash, pool.journal), before)
        pool.invoice(at(0, 3), "setup", "provider", 6, due=Period(0))
        pool.close_quarter(at(0, 4))
        terminal = pool.liquidate(at(3, 1))
        self.assertEqual((pool.units, pool.loans, terminal.payout, terminal.unpaid_costs), ({}, {}, {}, 6))
        self.assertEqual(pool.cash["saver"], 100)
        self.assertEqual(matched_value(pool, matched_custody(pool, "custodian"), {3: 2}), -3)

    def test_disbursement_cannot_reenter_the_same_pool_as_subscription_cash(self):
        pool = fund()
        pool.subscribe(at(0, 1), "seed", "saver", 100, 105, 100)
        pool.commit_draw(at(0, 2), "first", "borrower", terms(60), due=Period(0))
        pool.draw(at(0, 3), "first")
        self.assertEqual(pool.cash["borrower"], 85)
        denied = pool.subscribe(at(0, 4), "reinvest", "borrower", 60, 65, 60)
        self.assertEqual(denied.reason, "subscription_window_closed")
        rejected = pool.commit_draw(at(0, 5), "circular", "borrower", terms(60), due=Period(0))
        self.assertEqual(rejected.reason, "insufficient_unencumbered_cash")
        self.assertEqual(pool.units, {"saver": 100})
        self.assertEqual(pool.cash["pool"], 40)

    def test_delayed_draw_and_declared_payout_breaches_outlive_later_cash_payment(self):
        pool = fund()
        pool.subscribe(at(0, 1), "seed", "saver", 100, 105, 100)
        pool.commit_draw(at(0, 2), "active", "borrower", terms(80), due=Period(0))
        pool.draw(at(0, 3), "active")
        pool.commit_draw(at(0, 4), "missed", "buyer", terms(5), due=Period(0))
        pool.close_quarter(at(0, 5))
        with self.assertRaisesRegex(PoolError, "missed its deadline"):
            pool.draw(at(1, 1), "missed")
        pool.service(at(1, 1), "active", earnings=100, protected=0)
        pool.declare_payout(at(1, 2), "promise", 20, due=Period(1))
        pool.close_quarter(at(1, 3))
        self.assertEqual(pool.pay_declared(at(2, 1), "promise"), {"saver": 20})
        self.assertEqual([(row.kind, row.shortfall) for row in pool.breaches],
                         [("draw", 5), ("declared_payout", 20)])

    def test_backing_is_segregated_and_terminal_sale_must_be_funded(self):
        pool = fund()
        pool.subscribe(at(0, 1), "sub", "saver", 100, 105, 100)
        pool.commit_draw(at(0, 2), "loan", "borrower", terms(90), due=Period(0))
        pool.draw(at(0, 3), "loan")
        pool.service(at(1, 1), "loan", earnings=100, protected=0)
        pool.distribute(at(1, 2), "partial", 22)
        for quarter in (2, 3):
            pool.service(at(quarter, 1), "loan", earnings=0, protected=pool.cash["borrower"])
        before = (pool.cash, pool.journal, pool.loans)
        with self.assertRaisesRegex(PoolError, "insufficient cash: buyer"):
            pool.liquidate(at(3, 2), (Sale("loan", "buyer", 11),))
        self.assertEqual((pool.cash, pool.journal, pool.loans), before)
        terminal = pool.liquidate(at(3, 2), (Sale("loan", "buyer", 10),))
        self.assertEqual((terminal.claims[0].unrecovered, terminal.payout), (58, {"saver": 20}))
        custody = matched_custody(pool, "custodian", (Fee(at(2, 2), "saver", "provider", 4),))
        self.assertEqual((custody.cash["saver"], custody.cash["custodian"], custody.titles), (96, 0, {}))
        self.assertEqual(matched_value(pool, custody, {1: 2, 3: 4}), -8)

        standalone = Custody(MONEY, "custodian", pool.opening)
        standalone.deposit(at(0, 1), "saver", 100)
        with self.assertRaisesRegex(PoolError, "fee exceeds"):
            standalone.charge(Fee(at(1, 1), "borrower", "provider", 1))
        self.assertEqual(standalone.cash["custodian"], sum(standalone.titles.values()))
        self.assertEqual(standalone.redeem(at(1, 1), "saver"), 100)

    def test_terminal_honors_reserved_payout_before_the_surprise_invoice(self):
        pool = fund()
        pool.subscribe(at(0, 1), "seed", "saver", 100, 105, 100)
        pool.commit_draw(at(0, 2), "loan", "borrower", terms(90), due=Period(0))
        pool.draw(at(0, 3), "loan")
        pool.service(at(1, 1), "loan", earnings=100, protected=0)
        pool.declare_payout(at(1, 2), "declared", 22, due=Period(3))
        billed = pool.invoice(at(1, 3), "surprise", "provider", 32, due=Period(3))
        self.assertEqual(billed.unpaid, 22)
        for quarter in (2, 3):
            pool.service(at(quarter, 1), "loan", earnings=0, protected=pool.cash["borrower"])
        terminal = pool.liquidate(at(3, 2))
        self.assertEqual(terminal.payout, {"saver": 22})
        self.assertEqual(terminal.unpaid_costs, 22)
        self.assertEqual([(row.kind, row.shortfall) for row in pool.breaches], [("invoice", 22)])

    def test_cash_audit_replays_against_b03_ledger_without_outside_funding(self):
        pool = fund()
        pool.subscribe(at(0, 1), "sub", "saver", 100, 105, 100)
        pool.commit_draw(at(0, 2), "loan", "borrower", terms(90), due=Period(0))
        pool.draw(at(0, 3), "loan")
        pool.invoice(at(0, 4), "setup", "provider", 10, due=Period(0))
        for quarter in (1, 2, 3):
            pool.service(at(quarter, 1), "loan", earnings=100, protected=1)
        pool.liquidate(at(3, 2), (Sale("loan", "buyer", 10),))
        custody = matched_custody(pool, "custodian")
        for path in (pool, custody):
            actors = {name: i for i, name in enumerate(path.opening, 1)}
            cash = Ledger(
                actors=tuple(Actor(actor, "fixture", Period(0), "east") for actor in actors.values()),
                accounts=tuple(Account(name, actor, Amount(0, MONEY)) for name, actor in actors.items()),
                opening={name: balance for name, balance in path.opening.items() if balance},
                as_of=at(0, 0),
            )
            sequence = 0
            for row in path.journal:
                for move in row.moves:
                    sequence += 1
                    event_id = f"cash-{sequence}"
                    event = Event(event_id, at(row.when.period.quarter, sequence), row.kind,
                                  actors[move.source], "pool_audit")
                    cash.transfer(event, event_id, move.source, move.destination, Amount(move.ticks, MONEY))
            self.assertEqual({name: cash.account(name).balance.ticks for name in path.opening}, path.cash)
            self.assertEqual(cash.stock(MONEY), 135)

    def test_matched_valuation_rejects_internal_fees_and_invoices(self):
        opening = {"pool": 0, "custodian": 0, "a": 60, "b": 40}
        pool = TermFund(MONEY, "pool", opening, cost_reserve=0, horizon=1)
        pool.subscribe(at(0, 1), "first", "a", 60, 61, 60)
        pool.subscribe(at(0, 2), "second", "b", 40, 41, 40)
        pool.liquidate(at(1, 2))
        custody = matched_custody(pool, "custodian", (Fee(at(1, 1), "a", "a", 50),))
        self.assertEqual(pool.cash, custody.cash)
        with self.assertRaisesRegex(PoolError, "separate investor and operating counterparties"):
            matched_value(pool, custody, {1: 1})

        other = TermFund(MONEY, "pool", opening, cost_reserve=10, horizon=1)
        other.subscribe(at(0, 1), "first", "a", 60, 61, 60)
        other.invoice(at(0, 2), "internal-invoice", "b", 10, due=Period(0))
        other.subscribe(at(0, 3), "second", "b", 40, 41, 40)
        other.liquidate(at(1, 1))
        with self.assertRaisesRegex(PoolError, "separate investor and operating counterparties"):
            matched_value(other, matched_custody(other, "custodian"), {1: 1})

    def test_pro_rata_pass_through_assigns_every_tick(self):
        pool = TermFund(MONEY, "pool", {"pool": 0, "a": 50, "b": 50, "borrower": 10},
                        cost_reserve=0, horizon=1)
        pool.subscribe(at(0, 1), "second", "b", 50, 51, 50)
        pool.subscribe(at(0, 2), "first", "a", 50, 51, 50)
        pool.commit_draw(at(0, 3), "loan", "borrower", terms(36), due=Period(0))
        pool.draw(at(0, 4), "loan")
        pool.service(at(1, 1), "loan", earnings=100, protected=0)
        self.assertEqual(pool.distribute(at(1, 2), "pass-through", 10), {"a": 5, "b": 4})
        report = pool.liquidate(at(1, 3))
        self.assertEqual(report.payout, {"a": 32, "b": 32})
        self.assertEqual(pool.breaches, ())
