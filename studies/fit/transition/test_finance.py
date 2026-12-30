"""Opening allocations and validation using independent synthetic balances."""
from dataclasses import replace
import json
import unittest

from studies.fit.network.allocation import KEYS
from studies.fit.transition import finance


def fixture():
    # Quarterly totals implicit in these annual flows are sales 240, revenue
    # 250 and 180 in operating costs excluding depreciation. Labour makes up
    # 1/3 of KLEMS operating inputs, so the bridged quarterly payroll is 60.
    corporate = finance.Enterprise(30, 100, 50, 120, 200, 70,
                                  960, 1000, 800, 720, 200, 40)
    production = finance.Production(10000, 2000, 4000)
    sectors = tuple(finance.Sector(key, corporate, production) for key in KEYS)
    total = finance.Enterprise(150, 500, 250, 600, 1000, 350,
                              4800, 5000, 4000, 3600, 1000, 200)
    return finance.FinanceBasis(sectors, total, corporate, (total, total), ())


class WorkingCapitalTest(unittest.TestCase):
    def test_payroll_and_sales_convert_to_ticks_at_different_bases(self):
        # The two firms in each sector have one quarter of payroll worth 120
        # and 60 ticks, and external sales of 200 and 100 ticks.
        basis = fixture()
        payroll = (120, 60) * 5
        sales = (200, 100) * 5
        self.assertEqual(finance.opening_cash(basis, payroll, sales, 800), (60, 30) * 5)
        self.assertEqual(finance.opening_cash(basis, payroll, sales, 800, method="revenue"), (25, 13) * 5)
        self.assertEqual(800-sum(finance.opening_cash(basis, payroll, sales, 800)), 350)

    def test_industry_coverages_and_rounding_respect_exposure(self):
        basis = fixture()
        first = basis.sectors[0]
        first = replace(first, production=finance.Production(10000, 4000, 4000))
        basis = replace(basis, sectors=(first, *basis.sectors[1:]))
        # In the first sector, cash covers 1/3 of payroll. The largest
        # remainder assigns 13 ticks to the first firm and 7 to the second.
        self.assertEqual(finance.opening_cash(basis, (40, 20) * 5, (50, 50) * 5, 200),
                         (13, 7, *([20, 10] * 4)))

    def test_reject_unfunded_household_residual_and_invalid_basis(self):
        basis = fixture()
        with self.assertRaisesRegex(ValueError, "household"):
            finance.opening_cash(basis, (120, 60) * 5, (200, 100) * 5, 450)
        with self.assertRaisesRegex(ValueError, "basis"):
            finance.opening_cash(basis, (120, 60) * 5, (200, 100) * 5, 800, method="assets")
        with self.assertRaisesRegex(ValueError, "ten firms"):
            finance.opening_cash(basis, (40, 20), (50, 50), 800)

    def test_serialized_inputs_reconstruct_the_same_basis(self):
        basis = fixture()
        encoded = json.loads(json.dumps(finance.basis_dict(basis)))
        self.assertEqual(finance.basis_from_dict(encoded), basis)
        report = finance.summary(basis)["sectors"][KEYS[0]]
        self.assertEqual(report["cash_to_imputed_quarterly_payroll"], .5)
        self.assertEqual(report["labour_share_gross_output"], .2)
        self.assertEqual(report["bank_loans_to_quarterly_sales"], 70/240)
        self.assertEqual(report["borrowings_to_quarterly_sales"], 200/240)
        self.assertEqual(report["payables_to_quarterly_revenue"], .48)
        self.assertEqual(report["cash_to_quarterly_nondepreciation_expenses"], 1/6)

    def test_reject_changed_industry_total_during_replay(self):
        basis = finance.basis_dict(fixture())
        basis["sectors"][0]["corporate"]["cash"] += 1
        with self.assertRaisesRegex(ValueError, "industry totals do not reconcile for cash"):
            finance.basis_from_dict(basis)
