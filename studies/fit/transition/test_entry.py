"""Synthetic openings with mature closures and a constrained household buyer."""

from dataclasses import replace
from unittest import TestCase

from studies.fit.adaptive.model import Book
from studies.fit.continuity import model, savings
from studies.fit.continuity.test_model import setup
from studies.fit.firms import bank
from studies.fit.formation import model as formation, projects, savings as term_savings
from studies.fit.formation.test_model import setup as formation_setup
from studies.fit.growing.model import coupon_ticks, innovations

from . import entry


ZERO = (0,) * 10


def fixture(high=400):
    p, _, policy, _ = setup(4)
    old, initial = model.opening(p, policy)
    book = Book((0, 0, 0, 30, *ZERO[4:]), 100, high, (0, 0, 0, 500, *ZERO[4:]), 100)
    capital = (12, 20, 0, *initial.capital[3:])
    inventory = (8, 4, 20, *initial.inventory[3:])
    old = replace(old, quote=10, high=10, book=book, capital=sum(capital), inventory=sum(inventory))
    closed = replace(initial, capital=capital, inventory=inventory, spread=bank.spread(book),
                     active=(False, False, False) + (True,) * 7, confidence=(-.3,) * 10,
                     expansion_plan=(0, 0, 0, *initial.expansion_plan[3:]),
                     high_savings=savings.Savings((30, 50, 0, 0)))
    initial = replace(initial, sales=(4, 5, 6, *initial.sales[3:]))
    age = (4, 5, 6, *ZERO[3:])
    loss = (30, 100, 500, *ZERO[3:])
    return old, closed, initial, age, loss


class EntryTests(TestCase):
    def test_equity_and_loss_recovery_post_distinct_opening_legs(self):
        old, closed, initial, age, loss = fixture()
        row, state, sale = entry.opening(old, closed, initial, age, loss)
        self.assertEqual(sale.seed, (26, 33, *ZERO[2:]))
        self.assertEqual(sale.recovery, (30, 60, *ZERO[2:]))
        self.assertEqual(sale.entered, (True, True, False, *([False] * 7)))
        self.assertEqual(row.book.high, 251)
        self.assertEqual(row.book.cash, (26, 33, 0, 30, *ZERO[4:]))
        self.assertEqual(row.book.deposits, old.book.deposits - 90)
        self.assertEqual(row.book.equity, old.book.equity + 90)
        self.assertEqual(row.book.debt, old.book.debt)
        self.assertEqual(row.book.reserves, old.book.reserves)
        self.assertEqual(row.book.low, old.book.low)
        self.assertEqual(row.book.advance, old.book.advance)
        self.assertLess(bank.spread(row.book), state.spread)
        self.assertEqual(state.spread, closed.spread)
        self.assertEqual(coupon_ticks(row.book.debt[3], old.annual_rate, state.spread), 9)
        self.assertEqual(coupon_ticks(row.book.debt[3], old.annual_rate, bank.spread(row.book)), 6)
        self.assertEqual(state, replace(closed, active=(True, True, *closed.active[2:]),
                                        confidence=(0., 0., *closed.confidence[2:])))
        self.assertEqual(row, replace(old, book=row.book))

    def test_budget_is_shared_in_firm_order_and_cannot_touch_locked_deposits(self):
        old, closed, initial, age, loss = fixture(high=260)
        row, state, sale = entry.opening(old, closed, initial, age, loss)
        self.assertEqual(sale.entered, (True, *([False] * 9)))
        self.assertEqual(row.book.high, 204)
        self.assertFalse(state.active[1])
        old = replace(old, book=replace(old.book, high=169))
        row, state, sale = entry.opening(old, closed, initial, age, loss)
        self.assertEqual((row, state), (old, closed))
        self.assertFalse(any(sale.entered))

    def test_waiting_disabled_and_exhausted_estates(self):
        old, closed, initial, age, loss = fixture()
        for outcome in (entry.opening(old, closed, initial, age, loss, enabled=False),
                        entry.opening(old, closed, initial, (3, 3, *age[2:]), loss)):
            row, state, sale = outcome
            self.assertIs(row, old)
            self.assertIs(state, closed)
            self.assertEqual(sale.seed, ZERO)
            self.assertEqual(sale.recovery, ZERO)
            self.assertFalse(any(sale.entered))

    def test_plant_with_no_recorded_bank_loss_only_needs_seed(self):
        old, closed, initial, age, loss = fixture(high=140)
        row, state, sale = entry.opening(old, closed, initial, age, (0, *loss[1:]))
        self.assertEqual(row.book.high, 114)
        self.assertEqual(row.book.equity, old.book.equity)
        self.assertTrue(state.active[0])
        self.assertEqual(sale.recovery, ZERO)

    def test_validator_detects_unfunded_deposits_and_stock_creation(self):
        old, closed, initial, age, loss = fixture()
        row, state, sale = entry.opening(old, closed, initial, age, loss)
        with self.assertRaisesRegex(ArithmeticError, "entry ledger"):
            entry.validate(old, closed, replace(row, book=replace(row.book, high=row.book.high + 1)),
                           state, sale)
        with self.assertRaisesRegex(ArithmeticError, "entry ledger"):
            entry.validate(old, closed, row, replace(state, capital=(13, *state.capital[1:])), sale)

    def test_operating_quarter_uses_reopened_plant_and_new_equity(self):
        p, labour, policy, oil = formation_setup(16)
        first = replace(policy.activity[0], cash_to_revenue=.025)
        policy = replace(policy, activity=(first, *policy.activity[1:]))
        prefix = formation.history(p, policy)
        self.assertIsNone(prefix.failure)
        old, prior = prefix.rows[-1], prefix.states[-1]
        age, loss = list(ZERO), list(ZERO)
        for closed in prefix.states:
            for i, live in enumerate(closed.active):
                age[i] = 0 if live else age[i] + 1
                loss[i] = closed.losses[i] or loss[i]
        old = replace(old, book=formation.settle_advance(old.book))
        initial = prefix.states[0]
        opened, ready, sale = entry.opening(old, prior, initial, tuple(age), tuple(loss))
        self.assertTrue(any(sale.entered))
        settings = formation._policy(policy)
        inflation = formation._inflation(prefix.rows, p.expectation_anchor)
        history = formation._recent(prefix.states, settings)
        shock = innovations(2, 16)[0]
        for arm in ("F", "B", "K"):
            with self.subTest(arm=arm):
                row, current = model._step(arm, p, shock, opened, ready, initial, labour[0], labour[1],
                                           settings, oil[0], inflation, history,
                                           investment=projects._investment, term=term_savings)
                self.assertEqual(row.period, opened.period + 1)
                for i, entered in enumerate(sale.entered):
                    if entered:
                        self.assertEqual(prior.decisions[i].pending, ((), ()))
                        self.assertTrue(current.active[i])
                        self.assertGreater(current.produced[i], 0)
