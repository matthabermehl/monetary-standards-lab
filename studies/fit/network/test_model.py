from dataclasses import replace
from unittest import TestCase

from studies.fit.growing.model import Parameters, Shock, innovations
from studies.fit.labour.supply import path, quarter
from studies.fit.labour.test_supply import fixture
from .allocation import KEYS, receipt_totals
from .model import Policy, compare, prepare, simulate, validate


def example(n=90, fall=True):
    prices = {quarter(i): (50 if i >= 4 and fall else 100) for i in range(-8, n)}
    s = Policy((2, 1, 1, 1, 5), (1.,)*5, ((0, 8, 1, 0, 1),)*5, .55)
    return s, prepare(s, prices, n)


class IndustryTests(TestCase):
    def test_no_anticipation_and_credit_denial(self):
        p = Parameters()
        supply = path(fixture(), p)
        s, falling = example()
        tape = (Shock(),)*90
        flat = simulate("F", tape, p, supply, s, example(fall=False)[1])
        run = simulate("F", tape, p, supply, s, falling)
        self.assertIsNone(run.failure)
        self.assertEqual(run.rows[:5], flat.rows[:5])
        self.assertEqual(run.states[:5], flat.states[:5])
        self.assertLess(run.states[5].proposed[0], flat.states[5].proposed[0])
        self.assertEqual(run.states[5].proposed[1:], flat.states[5].proposed[1:])
        self.assertLess(run.states[5].shipments[0][1], flat.states[5].shipments[0][1])
        self.assertLess(run.states[5].confidence[1], flat.states[5].confidence[1])
        self.assertGreater(run.states[6].deferred[1], 0)
        # A halving leaves enough headroom in this synthetic line. A 70%
        # drop makes the collateral ceiling bind, holding the rule fixed.
        self.assertEqual(sum(q.denied[0] for q in run.states), 0)
        falling = prepare(s, {quarter(i): (30 if i >= 4 else 100) for i in range(-8,90)}, 90)
        run = simulate("F", tape, p, supply, s, falling)
        self.assertGreater(sum(q.denied[0] for q in run.states), 0)
        self.assertTrue(any(sum(q.released) for q in run.states))
        for field, blocked in (("credit", "denied"), ("delay", "deferred")):
            control = simulate("F", tape, p, supply, replace(s, **{field: False}), falling)
            self.assertFalse(any(sum(getattr(q, blocked)) for q in control.states))
            self.assertNotEqual(run.rows, control.rows)

    def test_full_calendar_and_tampering(self):
        p = Parameters()
        supply = path(fixture(), p)
        s, prices = example()
        for law in ("uniform", "downturn"):
            runs = compare(innovations(73001, 90, study=2, law=law), p, supply, s, prices)
            self.assertEqual(runs["B"], runs["K"])
            self.assertNotEqual(runs["B"], runs["F"])
            for run in runs.values():
                self.assertIsNone(run.failure)
                self.assertEqual(len(run.states), 91)
                for i in range(1, 91):
                    state, row = run.states[i], run.rows[i]
                    validate(run.states[i-1], state, row, s)
                    self.assertEqual(sum(receipt_totals(state.shipments)), row.investment)
                    self.assertEqual(sum(state.capital), row.capital)
                    self.assertEqual(sum(state.sales), row.investment + row.purchases + row.public)
                with self.assertRaises(ArithmeticError):
                    validate(run.states[89], replace(state, backlog=(1,)*5), row, s)
        with self.assertRaises(ValueError):
            simulate("F", (Shock(),)*90, p, supply, s, prices[:-1])

    def test_fitting_boundary_and_signal(self):
        p = Parameters()
        data = fixture()
        self.assertEqual(path(data, p, horizon=67), path(data, p)[:68])
        s, dated = example(67)
        self.assertEqual(dated, example()[1][:67])
        self.assertEqual(KEYS[0], "extraction")
        self.assertAlmostEqual(dated[4].impulse, .5 ** (.55 / 4))
        self.assertAlmostEqual(dated[7].collateral, .5)
        self.assertAlmostEqual(dated[11].collateral, 1.)
        self.assertEqual(len(dated), 67)

    def test_aggregate_credit_and_production_have_distinct_limits(self):
        s, oil = example()
        def run(multiple):
            p = Parameters(credit_multiple=multiple)
            return simulate("F", (Shock(),)*90, p, path(fixture(), p), s, oil)
        failed = run(.5)
        self.assertEqual(len(failed.rows), len(failed.states))
        self.assertEqual(len(failed.states), 1)
        self.assertIn("unfunded production", failed.failure)
        low = run(.9)
        self.assertGreater(sum(low.states[1].unfilled), 0)
        self.assertFalse(low.rows[1].funding.rationed)
        high = run(4.)
        self.assertTrue(any(q.funding.rationed for q in high.rows[1:]))
        self.assertFalse(any(sum(t.unfilled) for t in high.states))

    def test_no_double_price_and_wrong_supplier_totals(self):
        s, oil = example()
        p = Parameters()
        labour = path(fixture(), p)
        with self.assertRaises(ValueError):
            simulate("F", (Shock(),)*90, p, (labour[0], replace(labour[1], investment_factor=.8),
                                          *labour[2:]), s, oil)
        result = simulate("F", (Shock(),)*90, p, labour, s, oil)
        before, current = result.states[:2]
        # Moving a paid lot between suppliers cannot change the national total.
        broken = list(current.sales)
        broken[1] += 1
        broken[2] -= 1
        with self.assertRaises(ArithmeticError):
            validate(before, replace(current, sales=tuple(broken)), result.rows[1], s)
