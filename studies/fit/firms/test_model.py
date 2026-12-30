from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import Parameters, Shock, innovations
from studies.fit.labour.supply import path
from studies.fit.labour.test_supply import fixture
from studies.fit.network.test_model import example
from .model import compare, opening, simulate, validate


class FirmTests(TestCase):
    def test_supplier_income_and_previous_information(self):
        p = Parameters()
        labour = path(fixture(), p)
        policy, oil = example()
        args = ("F", (Shock(),) * 90, p, labour, policy)
        flat = simulate(*args, example(fall=False)[1])
        shock = simulate(*args, oil)
        self.assertIsNone(shock.failure)
        self.assertEqual(shock.states[:5], flat.states[:5])
        self.assertLess(shock.states[5].receipts[1], flat.states[5].receipts[1])
        self.assertLess(shock.rows[5].book.cash[1], flat.rows[5].book.cash[1])
        self.assertLess(shock.states[6].payroll[1], flat.states[6].payroll[1])
        for t in range(1, 91):
            row, before = shock.rows[t], shock.rows[t-1]
            self.assertEqual(row.book.equity, before.book.equity + row.funding.retained
                             - sum(row.funding.losses))
            self.assertEqual(row.produced + before.inventory,
                             row.inventory + row.investment + row.public + row.purchases)

    def test_same_book_for_both_labels_and_cash_tampering(self):
        policy, oil = example()
        p = Parameters()
        args = (innovations(1, 90), p, path(fixture(), p), policy, oil)
        for common in (True, False):
            runs = compare(*args, common=common)
            self.assertEqual(runs["B"], runs["K"])
            self.assertNotEqual(runs["F"], runs["B"])
            for run in runs.values():
                self.assertIsNone(run.failure)
                old, row = run.rows[:2]
                opening, current = run.states[:2]
                cash = list(row.book.cash)
                cash[1] += 1
                cash[0] -= 1
                bad = replace(row, book=replace(row.book, cash=tuple(cash)))
                with self.assertRaisesRegex(ArithmeticError, "firm"):
                    validate(old, opening, bad, current)
                with self.assertRaisesRegex(ArithmeticError, "firm"):
                    validate(old, opening, row, replace(current, inventory=current.inventory[::-1]))

    def test_reject_misposted_invoices_households_and_inactive_firms(self):
        policy, oil = example()
        p = Parameters()
        run = simulate("F", (Shock(),)*90, p, path(fixture(), p), policy, oil)
        old, row = run.rows[:2]
        prior, current = run.states[:2]
        b = row.book
        for bad in (replace(current, payments=tuple(r[::-1] for r in current.payments)),
                    replace(current, active=(False,)*5), replace(current, defaults=(True,)*5),
                    replace(current, decisions=())):
            with self.assertRaises(ArithmeticError):
                validate(old, prior, row, bad)
        for bad in (replace(row, book=replace(b, low=b.low-1, high=b.high+1)),
                    replace(row, wear=row.wear+1)):
            with self.assertRaises(ArithmeticError):
                validate(old, prior, bad, current)

    def test_timing_controls_leave_prefixes_and_fiat_anchor_intact(self):
        policy, oil = example()
        p = Parameters()
        args = (innovations(12, 90), p, path(fixture(), p), policy, oil)
        reference = compare(*args)
        first = compare(*args, experiment="first_year")
        wait = compare(*args, experiment="episode_waiting")
        self.assertEqual(first["F"], reference["F"])
        for arm, base in reference.items():
            self.assertEqual(first[arm].rows[:5], base.rows[:5])
            self.assertEqual(first[arm].states[:5], base.states[:5])
            self.assertEqual(wait[arm].rows[:72], base.rows[:72])
            self.assertEqual(wait[arm].states[:72], base.states[:72])
            self.assertTrue(all(not sum(s.expired) for s in wait[arm].states[72:80]))
        self.assertNotEqual(first["B"].rows[5], reference["B"].rows[5])

    def test_zero_reserves_stop_before_either_rate_rule(self):
        p = Parameters()
        policy, oil = example()
        row, state = opening(p, policy)
        empty = replace(row, book=replace(row.book, reserves=0))
        with patch("studies.fit.firms.model.opening", return_value=(empty, state)):
            for arm in ("F", "B", "K"):
                with self.subTest(arm=arm):
                    run = simulate(arm, (Shock(),)*90, p, path(fixture(), p), policy, oil)
                    self.assertEqual(run.failure, "quarter 1: zero reserves for scarcity signal")
                    self.assertEqual(run.rows, (empty,))

    def test_zero_initial_plant_cannot_normalize_capacity(self):
        policy, _ = example()
        tiny = replace(policy, weights=(10**9, 1, 10**9, 10**9, 10**9))
        with self.assertRaisesRegex(ValueError, "opening capital"):
            opening(Parameters(), tiny)

    def test_refuse_calendar_and_double_oil(self):
        policy, oil = example()
        p = Parameters()
        labour = path(fixture(), p)
        with self.assertRaises(ValueError):
            simulate("F", (Shock(),)*90, p, labour, policy, oil[:-1])
        with self.assertRaises(ValueError):
            simulate("K", (Shock(),)*90, p, labour[:-1] + (replace(labour[-1], investment_factor=.9),),
                     policy, oil)
