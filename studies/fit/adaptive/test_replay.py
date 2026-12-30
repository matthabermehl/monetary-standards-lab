"""Exercise replay aggregation with complete synthetic worlds and a failed pair."""
from dataclasses import replace
from unittest import TestCase

from studies.fit.growing.model import Shock
from studies.fit.labour.metrics import trajectory
from studies.fit.network.allocation import KEYS
from studies.fit.firms.replay import uncertainty
from .replay import Case, base_effects, contrast, development, evaluate
from .test_model import fixture


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = Case(*fixture(90))
        cls.tape = (Shock(),) * 90
        cls.runs = cls.case.run(cls.tape)
        cls.actual = trajectory(cls.runs["F"].rows)

    def test_real_synthetic_accounting_and_pairs(self):
        cell, records, archive = evaluate(self.case, {93001: self.tape},
                                          self.actual, diagnostics=True)
        self.assertTrue(cell["inference_available"])
        self.assertTrue(cell["fixed_twins_equal"])
        self.assertEqual(cell["B_minus_K"]["I_2014_16"]["mean"], 0.)
        self.assertEqual(cell["dated_errors"]["F"]["Y"]["rmse"], 0.)
        run = self.runs["F"]
        rows = records["F"][93001]

        def extraction(start):
            return sum(run.states[i].investment[0] + run.states[i].investment[1]
                       for i in range(start, start + 4))

        self.assertAlmostEqual(rows["extraction_2014_16"],
                               (extraction(76) / extraction(68) - 1) * 100)
        self.assertAlmostEqual(rows["forecast_blend_log"] + rows["forecast_pressure_log"],
                               rows["CPI_log_expected"])
        self.assertLessEqual(rows["denied_prior_bill_pre2014"], rows["denied_pre2014"])
        self.assertEqual(rows["bridge_draws"], sum(sum(s.bridge) for s in run.states[72:]))
        cash_ratios = []
        for last in (75, 79, 83, 87):
            receipts = sum(sum(run.states[i].receipts) +
                           run.rows[i].quote * sum(run.states[i].final) for i in range(last-3, last+1))
            cash_ratios.append(run.rows[last].book.firm / receipts)
        self.assertAlmostEqual(rows["cash_to_annual_sales"], sum(cash_ratios) / 4)
        self.assertTrue(all(f"{k}_losses" in rows for k in KEYS))
        alternative = {**records, "F": {93001: {**rows, "I_2014_16": rows["I_2014_16"] - 2}}}
        self.assertAlmostEqual(contrast(alternative, records)["F"]["I_2014_16"]["mean"], -2.)
        self.assertEqual(len(archive), 3)

    def test_all_worlds_level_check_keeps_zero_base_paths(self):
        row = dict(Y_mean=1., inflation_4q_mean=2., large_construction_exit_2014=0,
                   investment_2014=10, lots_per_worker_2014=10., lots_per_worker_2016=8.,
                   denied_pre2014=4, denied_prior_bill_pre2014=2)
        zero = dict(row, investment_2014=0, lots_per_worker_2014=0., lots_per_worker_2016=6.,
                    Y_mean=3., denied_pre2014=2)
        result = base_effects({11: row, 12: zero})
        self.assertAlmostEqual(result["ratio_of_means_2014_16"], 40.)
        self.assertAlmostEqual(result["denied_prior_bill_share"], 4/6)
        self.assertEqual(result["groups"]["zero"]["Y_mean"], 3.)
        self.assertEqual(result["groups"]["positive"]["n"], 1)
        self.assertIsNone(base_effects({12: zero})["ratio_of_means_2014_16"])

    def test_one_failed_world_suppresses_case_and_contrast(self):
        runs = self.runs
        failed = {**runs, "F": replace(runs["F"], failure="synthetic funding failure")}
        tape = self.tape

        class Mixed:
            engine = "adaptive"
            labour = self.case.labour

            def run(self, shocks):
                return runs if shocks is tape else failed

        cell, records, archive = evaluate(Mixed(), {93001: tape, 93002: tuple(list(tape))},
                                          self.actual)
        self.assertFalse(cell["inference_available"])
        self.assertNotIn("F", cell)
        self.assertIsNone(records)
        self.assertIsNone(contrast(records, {}))
        self.assertEqual(cell["failures"], [
            dict(world=93002, failures={"F": "synthetic funding failure"}),
        ])
        self.assertEqual(archive[-3], cell["failures"][0])
        self.assertEqual([entry["arm"] for entry in archive[-2:]], ["B", "K"])

    def test_zero_sales_and_investment_leave_undefined_ratios(self):
        run = self.runs["F"]
        rows = tuple(replace(q, investment=0) for q in run.rows)
        states = tuple(replace(s, sales=(0,)*10, investment=(0,)*10,
                               shipments=((0,)*10,)*10) for s in run.states)
        values = development(replace(run, rows=rows, states=states),
                             self.case.labour, diagnostics=True)
        self.assertIsNone(values["I_2014_16"])
        self.assertIsNone(values["extraction_2014_16"])
        self.assertIsNone(values["cash_to_annual_sales"])
        self.assertIsNone(values["debt_to_annual_sales"])
        self.assertEqual(uncertainty([values])["I_2014_16"],
                         dict(mean=None, n=0, mcse=None, p05=None, p50=None,
                              p95=None, min=None, max=None))

    def test_twin_mismatch_fails_even_with_other_arm_failure(self):
        runs = {**self.runs, "F": replace(self.runs["F"], failure="test"),
                "B": replace(self.runs["B"], failure="test")}

        class Mismatch:
            def run(self, shocks):
                return runs

        with self.assertRaisesRegex(ArithmeticError, "fixed-base label changed outcomes"):
            evaluate(Mismatch(), {93001: self.tape}, self.actual)
