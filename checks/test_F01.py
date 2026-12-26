"""Replay actual BeforeIT production methods against an independent microtrace."""

from dataclasses import replace
from math import isnan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lab.production import (
    DEFAULT_FIXTURE, compare_traces, julia_trace, load_fixture, python_trace,
)


class ProductionBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = load_fixture(DEFAULT_FIXTURE)
        cls.python = python_trace(cls.fixture)
        cls.julia = julia_trace(DEFAULT_FIXTURE)

    def test_five_period_reference_matches_actual_beforeit(self):
        compare_traces(self.python, self.julia)
        self.assertEqual(len(self.julia), 10)
        firm_one = [row for row in self.julia if row.firm_id == 1]
        firm_two = [row for row in self.julia if row.firm_id == 2]
        self.assertEqual([row.quarter for row in firm_one], [1, 2, 3, 4, 5])
        self.assertEqual([row.employment for row in firm_one], [3, 3, 1, 2, 3])
        self.assertEqual([row.employment for row in firm_two], [2, 2, 4, 1, 2])
        self.assertEqual([row.hires for row in firm_one], [2, 0, 0, 1, 1])
        self.assertEqual([row.hires for row in firm_two], [0, 0, 2, 0, 1])
        self.assertEqual([row.separations for row in firm_one], [0, 0, 2, 0, 0])
        self.assertEqual([row.separations for row in firm_two], [0, 0, 0, 3, 0])
        self.assertEqual([row.unemployed for row in firm_one], [0, 0, 0, 2, 0])
        self.assertEqual([row.desired_workers for row in firm_one], [8, 4, 1, 2, 6])
        for row, output, binding in zip(
            firm_one, (9, 4, 0, 5, 9), ("labour", "materials", "demand", "demand", "labour"),
            strict=True,
        ):
            self.assertAlmostEqual(row.output, output)
            self.assertEqual(row.binding, binding)
        for row, output, binding in zip(
            firm_two, (5, 6, 6, 2, 6), ("demand", "capital", "capital", "demand", "demand+capital"),
            strict=True,
        ):
            self.assertAlmostEqual(row.output, output)
            self.assertEqual(row.binding, binding)
        self.assertEqual(firm_one[2].wage, 0)
        self.assertIsNone(firm_one[2].transaction_price)
        self.assertGreater(firm_one[2].posted_price, 0)

    def test_hand_calculated_prices_and_stock_timing(self):
        firm_one, firm_two = self.julia[:2]
        self.assertAlmostEqual(firm_one.posted_price, 2.40924)
        self.assertAlmostEqual(firm_two.posted_price, 2.42964)
        self.assertAlmostEqual(firm_two.desired_investment, .6)
        self.assertAlmostEqual(firm_two.desired_materials, 1.25)
        self.assertAlmostEqual(firm_one.wage, 1.8)
        self.assertAlmostEqual(firm_one.capital_close, 7.5)
        self.assertAlmostEqual(firm_one.materials_close, 2.0)
        self.assertAlmostEqual(firm_one.inventory_close, 2.0)
        self.assertAlmostEqual(self.julia[2].materials_open, 2.0)
        self.assertAlmostEqual(self.julia[2].inventory_close, 1.0)
        self.assertEqual(self.julia[2].sales, 5.0)
        self.assertAlmostEqual(self.julia[2].price_open, firm_one.posted_price)

    def test_first_real_divergence_reports_quarter_firm_and_field(self):
        damaged = list(self.julia)
        damaged[2] = replace(damaged[2], materials_open=20)
        damaged[9] = replace(damaged[9], posted_price=200)
        with self.assertRaisesRegex(ValueError, "quarter 2, firm 1, materials_open"):
            compare_traces(self.python, damaged)
        with self.assertRaisesRegex(ValueError, "quarter 5, firm 2"):
            compare_traces(self.python, self.julia[:-1])

    def test_impossible_sale_stops_without_inventing_inventory(self):
        quarters = self.fixture.quarters
        invalid = replace(quarters[0], sales=(10.0, 4.0))
        with self.assertRaisesRegex(ValueError, "quarter 1, firm 1.*sale"):
            python_trace(replace(self.fixture, quarters=(invalid, *quarters[1:])))

    def test_ambiguous_rng_sensitive_labour_allocation_is_outside_microcase(self):
        first, second = self.fixture.firms
        # Initial headcount 3, with one free worker and a vacancy at both firms.
        modified = replace(self.fixture, workers=4,
                           firms=(first, replace(second, base_productivity=2.0)))
        with self.assertRaisesRegex(ValueError, "quarter 1.*shuffle"):
            python_trace(modified)

    def test_real_planning_uses_vector_min_and_production_uses_firm_limits(self):
        row = self.julia[3]
        self.assertEqual((row.quarter, row.firm_id), (2, 2))
        self.assertEqual(row.desired_workers, 3)
        self.assertAlmostEqual(row.desired_investment, .8)
        self.assertAlmostEqual(row.desired_materials, 1.5)
        self.assertAlmostEqual(row.output, 6.0)
        # An elementwise planning cap would take min(8, 6) and hire toward 2.
        self.assertNotEqual(row.desired_workers, round(min(8, 6) / 2.5))

    def test_worker_id_shuffles_preserve_the_declared_aggregate_trace(self):
        with TemporaryDirectory() as temporary:
            fixture = Path(temporary) / "seed.toml"
            fixture.write_text(DEFAULT_FIXTURE.read_text().replace("seed = 1729", "seed = 2237"))
            compare_traces(self.julia, julia_trace(fixture))

    def test_zero_worker_and_zero_demand_is_an_upstream_singularity(self):
        header, quarter, *_ = DEFAULT_FIXTURE.read_text().split("[[quarters]]")
        header = header.replace("workers = 5", "workers = 0")
        header = header.replace("employment = 1", "employment = 0").replace("employment = 2", "employment = 0")
        quarter = quarter.replace("prior_demand = [16.0, 4.0]", "prior_demand = [0.0, 4.0]")
        quarter = quarter.replace("sales = [7.0, 4.0]", "sales = [0.0, 0.0]")
        with TemporaryDirectory() as temporary:
            fixture = Path(temporary) / "undefined.toml"
            fixture.write_text(header + "[[quarters]]" + quarter)
            with self.assertRaisesRegex(ValueError, "quarter 1, firm 1.*undefined upstream utilization"):
                python_trace(load_fixture(fixture))
            beforeit = julia_trace(fixture)
            self.assertEqual(beforeit[0].employment, 0)
            self.assertTrue(isnan(beforeit[0].wage))
            self.assertTrue(isnan(beforeit[0].output))
            self.assertEqual(beforeit[1].output, 0.0)
