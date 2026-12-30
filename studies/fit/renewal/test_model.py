"""Integrated checks on dated information, physical units and settlement."""
from dataclasses import fields, replace
from unittest import TestCase

from studies.fit.adaptive import beliefs, model as adaptive
from studies.fit.adaptive.conditions import Balance, Signal
from studies.fit.adaptive.test_model import fixture
from studies.fit.growing.model import innovations
from . import model


def configuration(n=12, **kwargs):
    p, supply, policy, signals = fixture(n)
    design = model.Design(**{f.name: getattr(policy, f.name) for f in fields(policy)}, **kwargs)
    return p, supply, design, signals


class Renewal(TestCase):
    def test_exact_rounded_payroll_funds_last_lot(self):
        p, supply, policy, _ = configuration(1)
        runs = model.compare(innovations(1, 1), p, supply, policy, (Signal(impulse=.1),))
        for arm, history in runs.items():
            row, plant = history.rows[1], history.states[1]
            self.assertEqual(plant.credit.invoices[0], 0)
            self.assertEqual(plant.produced[0], 126355, arm)
            self.assertEqual(plant.payroll[0], row.funding.book.cash[0])
        self.assertEqual(runs['F'].states[1].payroll[0], 82963560154)

    def test_underfunded_rounded_payroll(self):
        for price in (1.125, 7.5, 21.975):
            for cash in range(100):
                feasible = max(n for n in range(21) if round(n * price) <= cash)
                self.assertEqual(model.affordable(20, cash, price), feasible)

    def test_legacy_control_reproduces_original(self):
        p, supply, old, oil = fixture()
        _, _, policy, _ = configuration(projects=False, invoices=False, pressure="level")
        for law in ("uniform", "downturn"):
            tape = innovations(5, 12, law=law)
            original = adaptive.compare(tape, p, supply, old, oil)
            new = model.compare(tape, p, supply, policy, oil)
            for arm, run in new.items():
                self.assertEqual(run.rows, original[arm].rows)
                self.assertEqual(run.failure, original[arm].failure)
                for state, prior in zip(run.states, original[arm].states, strict=True):
                    for f in fields(prior):
                        self.assertEqual(getattr(state, f.name), getattr(prior, f.name))

    def test_change_signal_is_dated_and_not_repeated(self):
        b = beliefs.initial(.02)
        expected = []
        for now, previous in ((.3, .3), (.4, .3), (.4, .4)):
            signal = model.pressure_signal("change", now, previous)
            expected.append(beliefs.forecast(b, signal, .22, 0))
        for got, target in zip(expected, (.02, .0024, .02), strict=True):
            self.assertAlmostEqual(got, target)
        self.assertEqual(model.pressure_signal("level", .4, .3), .4)
        self.assertEqual(model.pressure_signal("off", .4, .3), 0.)
        for kwargs in (dict(pressure="future"), dict(liquidity=float("nan")), dict(liquidity=0)):
            with self.assertRaises(ValueError):
                configuration(**kwargs)

    def test_dated_inputs_and_project_execution(self):
        p, supply, policy, oil = configuration(liquidity=.62)
        args = innovations(1, 12), p, supply, policy
        base = model.compare(*args, oil)
        changed = model.compare(*args, oil[:6] + (Signal(demand=.8),) + oil[7:])
        self.assertEqual(base["B"], base["K"])
        for arm, run in base.items():
            self.assertIsNone(run.failure)
            self.assertEqual(run.states[0].belief.anchor, .02 if arm == "F" else -.02)
            self.assertEqual(run.states[:7], changed[arm].states[:7])
            self.assertNotEqual(run.states[7].expansion_plan, changed[arm].states[7].expansion_plan)
            for t, current in enumerate(run.states[1:], 1):
                old, row = run.rows[t-1:t+1]
                prior = run.states[t-1]
                self.assertEqual(sum(current.expansion)+sum(current.replacement), row.investment)
                self.assertEqual(row.capital, old.capital + row.investment - row.wear)
                self.assertEqual(old.book.loan + row.funding.draw - sum(current.losses)
                                 - sum(current.repaid), row.book.loan)
                self.assertEqual(row.book.reserves-row.book.advance, old.book.reserves-old.book.advance)
                pressure = old.book.loan / (4*old.book.reserves) - 1
                self.assertEqual(current.pressure, pressure)
                self.assertAlmostEqual(current.expected, beliefs.forecast(
                    prior.belief, pressure - prior.pressure, p.scarcity_response, 0))
                for i, live in enumerate(current.active):
                    need = prior.maintenance_gap[i] + current.wear[i] if live else 0
                    self.assertEqual(need, current.replacement[i]+current.maintenance_gap[i])

    def test_validation_detects_corrupt_ledgers(self):
        run = model.simulate("F", innovations(1, 12), *configuration())
        current = run.states[1]
        for bad in (replace(current, pressure=1+current.pressure),
                    replace(current, maintenance_gap=(1+current.maintenance_gap[0],)
                            + current.maintenance_gap[1:]),
                    replace(current, credit=replace(current.credit, requested_line=(-1,)*10))):
            with self.assertRaises(ArithmeticError):
                model.validate(run.rows[0], run.states[0], run.rows[1], bad, configuration()[2])

    def test_failed_estate_neither_repairs_nor_borrows(self):
        p, supply, policy, oil = configuration(3)
        weak = replace(policy, funds=(Balance(.001, 1.1, .001, 4.),) + policy.funds[1:])
        for run in model.compare(innovations(1, 3), p, supply, weak, oil).values():
            self.assertIsNone(run.failure)
            self.assertEqual(run.states[1].defaults[:2], (True, True))
            self.assertGreater(sum(run.states[1].losses), 0)
            for state in run.states[1:]:
                self.assertEqual(state.active[:2], (False, False))
                for amount in (state.maintenance_gap, state.replacement, state.expansion_plan,
                               state.credit.requested_line, state.produced):
                    self.assertEqual(amount[:2], (0, 0))
