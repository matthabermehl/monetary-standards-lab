"""Independent denominators for the opening, buyer and savings diagnostics."""
from dataclasses import replace
from statistics import median, stdev
from unittest import TestCase

from studies.fit.growing.model import innovations
from studies.fit.labour.metrics import DATES
from . import assets, diagnostics, model, replay
from .test_model import setup


class Accounting(TestCase):
    @classmethod
    def setUpClass(cls):
        p, labour, policy, oil = setup(90)
        cls.case = replay.Case(p, labour, policy, oil)
        cls.run_f = cls.case.run(innovations(1, 90))["F"]
        cls.values = diagnostics.extra(cls.run_f, cls.case)

    def test_historical_denominators_and_whole_deliveries(self):
        r, out = self.run_f, self.values
        for year in range(2014, 2017):
            first = 4 * (year-1997)
            delivered = sum(row.investment for row in r.rows[first:first+4])
            self.assertEqual(sum(out[f"asset_{key}_lots_{year}"] for key in assets.COMPONENTS),
                             delivered)
            self.assertEqual(sum(out[f"{group}_{kind}_{year}"]
                                 for group in ("extractors", "suppliers", "other_buyers")
                                 for kind in ("replacement", "expansion")), delivered)
        def per_worker(first):
            return sum(r.allocations[t][0] for t in range(first, first+4)) / sum(
                q.workers for q in self.case.labour[first:first+4])
        self.assertAlmostEqual(out["asset_residential_2014_16"],
                               100*(per_worker(76)/per_worker(68)-1))
        bad = replace(r.rows[68], investment=r.rows[68].investment+1)
        altered = replace(r, rows=r.rows[:68]+(bad,)+r.rows[69:])
        with self.assertRaisesRegex(ArithmeticError, "buyer groups"):
            diagnostics.extra(altered, self.case)

    def test_deposit_coverage_uses_purchases_and_distinct_windows(self):
        r = self.run_f
        for dates in (range(68), DATES):
            values = diagnostics.deposits(r, dates)
            ratios = [(r.rows[t].book.low + r.rows[t].book.high) /
                      (r.rows[t].quote * (r.rows[t].high + r.rows[t].low)) for t in dates]
            self.assertEqual(values["deposit_total_median"], median(ratios))
            self.assertEqual(values["term_positive_quarters"], sum(
                any((*r.states[t].high_savings.due, *r.states[t].low_savings.due)) for t in dates))
        bad = replace(r, rows=(replace(r.rows[0], high=0, low=0),)+r.rows[1:])
        self.assertIsNone(diagnostics.deposits(bad, range(68))["deposit_total_median"])

    def test_initial_shock_floor_counts_all_67_changes(self):
        rows = self.run_f.rows
        y = [100*(rows[t].output/rows[t-1].output-1) for t in range(1, 68)]
        self.assertAlmostEqual(self.values["first_three_sd_floor"],
                               stdev(y[:3] + [sum(y[:3])/3]*64))
        self.assertLessEqual(self.values["first_three_sd_floor"], stdev(y))
        self.assertEqual(self.values["opening_advance_repaid"], self.run_f.prefix.rows[-1].book.advance)

    def test_idle_share_keeps_failed_plants_in_capacity(self):
        p, labour, policy, oil = setup(90)
        distressed = replace(policy, activity=(replace(policy.activity[0], cash_to_revenue=.025),)
                             + policy.activity[1:])
        run = model.simulate("F", innovations(2, 90), p, labour, distressed, oil)
        self.assertIsNone(run.failure)
        self.assertLess(sum(run.states[0].active), 10)
        initial = run.prefix.states[0]
        loss = 0
        for t in DATES:
            k = run.states[t-1].capital
            capacity = sum(initial.sales[i] * (run.rows[t].efficiency*labour[t].hours / model.base.LOTS)**.75
                           * (k[i] / initial.capital[i])**.25 for i in range(10))
            loss += 1 - run.rows[t].potential / capacity
        self.assertAlmostEqual(diagnostics.extra(run, self.case)["idle_estate_share"], loss/len(DATES))
