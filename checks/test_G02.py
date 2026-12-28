"""G02 requires an actual isolated upstream solve and the local coupled settlement."""
from copy import deepcopy
from fractions import Fraction as F
import unittest

from benchmarks.independent.compare import compare, solve
from benchmarks.independent.fiat import FiatConfig, productivity_path, simulate
from benchmarks.independent.stockflow.adapter import production_replay
from benchmarks.independent.stockflow.model import compare as reconcile, replay, scenario


class IndependentResponses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = solve()
        cls.report = compare(cls.reference)

    def test_common_impact_and_sum(self):
        for mode, upstream, local in (
            ("sticky", (.0256813, .145301), (.01992207, .07433405)),
            ("flexible", (.0737684, .216985), (.03769892, .11510805)),
        ):
            for key in ("C", "Y"):
                report = self.report[mode][key]
                for name, expected in (("hank", upstream), ("fiat", local)):
                    response = report[name]
                    self.assertAlmostEqual(response["impact_pct"], expected[0], delta=1e-6)
                    self.assertAlmostEqual(response["sum_pct_quarters"], expected[1], delta=1e-6)
                    self.assertEqual(sum(response["quarterly_pct"]), response["sum_pct_quarters"])
                self.assertTrue(report["same_impact_sign"] and report["same_sum_sign"])
                self.assertEqual(report["opposite_quarters"], [4] if mode == "flexible" else [])
                self.assertLess(report["max_half_step_difference_pp"], .001)
        self.assertLess(self.report["flexible"]["Y"]["fiat"]["quarterly_pct"][-1], 0)
        self.assertGreater(self.report["flexible"]["Y"]["hank"]["quarterly_pct"][-1], 0)

    def test_reject_unmatched_reference(self):
        for block, field, value in (("shock", "impact_level", .01), ("shock", "persistence", .9),
                                     ("steady_state", "asset_supply", 5.7),
                                     ("steady_state", "borrowing_floor", -1)):
            altered = deepcopy(self.reference)
            altered[block][field] = value
            with self.assertRaises(ValueError):
                compare(altered)

    def test_sign_reversal_remains_in_report(self):
        altered = deepcopy(self.reference)
        response = altered["models"]["upstream_sticky"]["quarterly_percent"]
        response["C"] = [-x for x in response["C"]]
        report = compare(altered)["sticky"]["C"]
        self.assertFalse(report["same_impact_sign"] or report["same_sum_sign"])

    def test_closed_form_impact_and_public_budget(self):
        # The two spending slopes have a share-weighted mean of .42.
        for mode, speed in (("sticky", F(1, 4)), ("flexible", 1)):
            row, = simulate([F(1, 1000)], FiatConfig(price_mode=mode)).quarters
            wage = F(5, 6) * F(2501, 2500)
            price = 1 + speed * (F(5002, 5005) - 1)
            demand = 1 + F(42, 100) * (wage / price - F(5, 6)) + F(45, 1000) * (1 / price - 1)
            self.assertAlmostEqual(float(row.consumption), float(demand), delta=2e-11)
            self.assertAlmostEqual(float(row.tax), float((F(201, 200)-row.price) * F(28, 5)), delta=1e-12)
            self.assertEqual(row.tax, row.interest)

    def test_full_path_rate_ablation(self):
        result = simulate(productivity_path(4), FiatConfig(price_mode="flexible", rate_response=0))
        self.assertAlmostEqual(float(100 * (result.quarters[-1].output - 1)), -.00277995, delta=1e-7)

    def test_multibank_event_reconciliation(self):
        for default, external in ((True, True), (False, True), (True, False)):
            case = scenario(default=default, external_credit=external)
            rows = replay(case)
            self.assertEqual(len(rows), 10)
            reconcile(rows, production_replay(case))
