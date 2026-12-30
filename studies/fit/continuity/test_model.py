from dataclasses import fields, replace
from unittest import TestCase

from studies.fit.growing.model import innovations
from studies.fit.renewal import model as prior
from studies.fit.renewal.test_model import configuration
from . import model


def setup(n=16, **changes):
    p, supply, previous, signals = configuration(n, liquidity=.623819)
    design = model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)}, **changes)
    return p, supply, design, signals


class Continuity(TestCase):
    def test_old_conditions_reproduce_every_settlement(self):
        params = configuration(16, liquidity=.623819)
        args = setup(trade_credit=False, facilities=False, smooth_sales=False,
                     phase_inventory=False, surveyed=False, restricted=False)
        for law in ("uniform", "downturn"):
            tape = innovations(1, 16, law=law)
            reference = prior.compare(tape, *params)
            for arm, run in model.compare(tape, *args).items():
                self.assertEqual(run.rows, reference[arm].rows)
                self.assertEqual(run.failure, reference[arm].failure)
                for now, old in zip(run.states, reference[arm].states, strict=True):
                    for f in fields(old):
                        self.assertEqual(getattr(now, f.name), getattr(old, f.name))

    def test_claims_savings_and_shared_fiscal_accounts(self):
        tape = innovations(7, 16)
        p, labour, policy, oil = setup()
        runs = model.compare(tape, p, labour, policy, oil)
        self.assertEqual(runs["B"], runs["K"])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            first = run.states[0]
            self.assertEqual(first.belief.anchor, .02 if arm=="F" else -.02)
            self.assertGreater(sum(map(sum, first.claims)), 0)
            self.assertGreater(first.low_savings.locked + first.high_savings.locked, 0)
            for i, s in enumerate(run.states[1:], 1):
                a, b = run.rows[i-1:i+1]
                prev = run.states[i-1]
                self.assertEqual(b.book.loan, a.book.loan + b.funding.draw
                                 - sum(s.losses) - sum(s.repaid))
                self.assertLessEqual(s.low_savings.locked, b.book.low)
                self.assertLessEqual(s.high_savings.locked, b.book.high)
                self.assertEqual(sum(map(sum, prev.claims)), sum(map(sum, s.trade_paid))
                                 + sum(map(sum, s.trade_losses)))
                self.assertEqual(s.belief.credibility, policy.credibility)
                self.assertEqual(s.belief.experience, i)
                self.assertEqual(sum(s.planned) - sum(s.produced), b.short_production)
                for buyer, row in enumerate(s.claims):
                    self.assertEqual(row[buyer], 0)
                    for seller, value in enumerate(row):
                        self.assertLessEqual(value, s.payments[buyer][seller])
                        self.assertEqual(prev.claims[buyer][seller],
                                         s.trade_paid[buyer][seller]+s.trade_losses[buyer][seller])

    def test_information_and_opening_plans(self):
        p, labour, policy, oil = setup()
        tape = innovations(2, 16)
        basic = model.simulate("F", tape, p, labour, policy, oil)
        changed = model.simulate("F", tape, p, labour, policy, oil[:7]+(replace(oil[7], demand=.7),)+oil[8:])
        self.assertEqual(basic.rows[:8], changed.rows[:8])
        self.assertEqual(basic.states[:8], changed.states[:8])
        self.assertNotEqual(basic.states[8].decisions, changed.states[8].decisions)
        direct = replace(policy, smooth_sales=False)
        earlier = model.simulate("F", tape, p, labour, direct, oil)
        self.assertEqual(earlier.states[1].planned, basic.states[1].planned)

    def test_deliberate_violation(self):
        args = setup()
        run = model.simulate("F", innovations(4, 16), *args)
        current = run.states[1]
        for bad in (replace(current, trade_paid=((1,)*10,)*10),
                    replace(current, claims=((1,)*10,)*10),
                    replace(current, released_savings=-1),
                    replace(current, low_savings=replace(current.low_savings, due=(0,)*4)),
                    replace(current, facility=replace(current.facility, limit=(10**22,)*10)),
                    replace(current, dividends=(10**15,)*10)):
            with self.assertRaises(ArithmeticError):
                model.validate(run.rows[0], run.states[0], run.rows[1], bad, args[2])
