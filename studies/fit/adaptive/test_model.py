from dataclasses import replace
from unittest import TestCase

from studies.fit.firms import bank
from studies.fit.growing.model import Parameters, Shock, innovations
from studies.fit.labour.supply import Labour
from studies.fit.network.model import Policy
from . import model
from .conditions import Balance, Signal, design


def fixture(n=12, **options):
    policy = Policy((2, 1, 1, 1, 5), (1.,)*5, ((0, 8, 1, 0, 1),)*5, .55)
    funds = (Balance(.3, 1.1, .08, 4.),)*5
    return (Parameters(), (Labour(1., 1., .003),)*(n+1), design(policy, funds, **options),
            (Signal(),)*n)


class Matched(TestCase):
    def test_books_and_learning(self):
        p, supply, policy, signals = fixture()
        tape = innovations(1, 12)
        runs = model.compare(tape, p, supply, policy, signals)
        self.assertEqual(runs['B'], runs['K'])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            self.assertEqual(len(run.rows), 13)
            self.assertEqual(run.states[0].belief.anchor, .02 if arm == 'F' else -.02)
            self.assertEqual(run.states[-1].belief.experience, 12)
            self.assertEqual(len(run.rows[0].book.debt), 10)
            self.assertNotEqual(run.states[1].belief.credibility, .8)
            for t in range(1, 13):
                old, row = run.rows[t-1:t+1]
                now = run.states[t]
                self.assertEqual(old.inventory + row.produced,
                                 row.investment + row.public + row.purchases + row.inventory)
                self.assertEqual(row.book.loan, old.book.loan + row.funding.draw
                                 - sum(now.repaid) - sum(now.losses))
                self.assertEqual(row.book.reserves-row.book.advance, old.book.reserves-old.book.advance)
                self.assertAlmostEqual(now.belief.error, (row.price/old.price)**4 - 1 - now.expected)
                self.assertEqual(now.spread, bank.spread(row.book))
        self.assertNotEqual(runs["B"], runs["F"])

    def test_sector_splits_and_heterogeneity(self):
        p, supply, policy, signals = fixture()
        row, state = model.opening(p, policy)
        self.assertEqual(row.book.loan, row.book.deposits)
        self.assertEqual(sum(state.capital), row.capital)
        self.assertGreater(row.book.cash[0]/row.book.debt[0], row.book.cash[1]/row.book.debt[1])
        plain, _ = model.opening(p, fixture(heterogeneous=False)[2])
        self.assertAlmostEqual(plain.book.cash[0]/plain.book.debt[0],
                               plain.book.cash[1]/plain.book.debt[1], places=8)
        self.assertEqual(row.book.loan, plain.book.loan)
        self.assertEqual(row.book.firm, plain.book.firm)

    def test_unseen_signal_and_tampering(self):
        p, supply, policy, signals = fixture()
        args = ("F", (Shock(),)*12, p, supply, policy)
        run = model.simulate(*args, signals)
        changed = model.simulate(*args, signals[:6] + (replace(signals[6], demand=.8),) + signals[7:])
        self.assertEqual(changed.states[:7], run.states[:7])
        self.assertLess(sum(changed.states[7].proposed), sum(run.states[7].proposed))
        prior, state = run.states[:2]
        bad = replace(state, repaid=(state.repaid[0]+1,)+state.repaid[1:])
        with self.assertRaises(ArithmeticError):
            model.validate(run.rows[0], prior, run.rows[1], bad)
        with self.assertRaises(ValueError):
            model.simulate(*args, signals[:-1])

    def test_credit_priority_and_estates(self):
        p, supply, policy, signals = fixture(3)
        weak = replace(policy, funds=(Balance(.001, 1.1, .001, 4.),) + policy.funds[1:])
        for run in model.compare((Shock(),)*3, p, supply, weak, signals).values():
            self.assertIsNone(run.failure)
            self.assertEqual(run.states[1].defaults[:2], (True, True))
            self.assertGreater(sum(run.states[1].losses), 0)
            for state in run.states[1:]:
                self.assertEqual(state.active[:2], (False, False))
                self.assertEqual(state.coverage_cut[:2], (0, 0))
                self.assertEqual(state.bridge[:2], (0, 0))
                self.assertEqual(state.produced[:2], (0, 0))

    def test_impossible_operating_line(self):
        run = model.simulate("F", (Shock(),)*3, *fixture(3))
        state = run.states[1]
        altered = replace(state, bridge=(10**15,) + state.bridge[1:])
        with self.assertRaises(ArithmeticError):
            model.validate(run.rows[0], run.states[0], run.rows[1], altered)

    def test_precision_of_operating_line(self):
        # This loan has a coupon one tick above a floating-point estimate.
        # Construct a cash-tight firm exactly at the external purchase boundary.
        p, _, policy, _ = fixture()
        row, state = model.opening(p, policy)
        principal = 188989692427
        rate = .032936336625
        spread = .01919601100060212
        coupon = 2416379866
        self.assertEqual(round(principal*((1+rate+spread)**.25-1)), coupon-1)
        amount = 19978 * 1070467
        book = replace(row.book, cash=(10_000_000_000,) + row.book.cash[1:],
                       debt=(principal,) + row.book.debt[1:])
        # Hold term borrowing to remaining principal. Coupon and principal
        # must leave exactly enough to pay the lagged external bill.
        weak = replace(policy, funds=(Balance(.2, .001, .08, 4.),) + policy.funds[1:])
        before = replace(state, spread=spread, investment=(19978,) + state.investment[1:])
        self.assertEqual(before.shipments[0][0], 0)
        funded, bridge, _, _ = model.finance("F", p, weak, replace(row, book=book, annual_rate=rate),
                                             before, model.ZERO, 1070467, 1., Signal())
        self.assertGreater(bridge[0], 0)
        self.assertEqual(funded.due[0], coupon)
        self.assertEqual(funded.book.cash[0], amount)
