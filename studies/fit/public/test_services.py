"""Workflow checks for public plans, appropriations, and production accounts."""
import unittest
from fractions import Fraction

from studies.fit.public import services


class PublicServicesTest(unittest.TestCase):
    def setUp(self):
        self.state = services.opening(
            gdp_lots=1_000_000, labour_hours=1_000_000, labour_jobs=1_000_000,
            price=1_000_000, wage=650_000,
        )

    def plan(self, state=None, **overrides):
        inputs = dict(total_labour_hours=1_000_000, market_labour_hours=820_000,
                      population_bps=0, activity_bps=0, price=1_000_000,
                      wage=650_000, business_payroll=520_000_000_000,
                      available_goods_lots=100_000)
        inputs.update(overrides)
        return services.plan(state or self.state, **inputs)

    def test_opening_replaces_public_component_of_gdp(self):
        row = services.snapshot(self.state)
        self.assertEqual(len(row.sectors), 4)
        self.assertTrue(160_000 <= row.hours <= 220_000)
        self.assertTrue(160_000 <= row.employment <= 220_000)
        self.assertTrue(100_000 <= row.service_lots <= 125_000)
        self.assertTrue(185_000 <= row.consumption_lots <= 215_000)
        self.assertTrue(25_000 <= row.capital_lots <= 40_000)
        self.assertGreater(row.capital_stock_lots, row.capital_lots)
        self.assertEqual(row.value_added_ticks, row.compensation_ticks + row.depreciation_ticks)
        self.assertEqual(row.consumption_ticks, row.value_added_ticks + row.procurement_lots * row.price)
        self.assertEqual(row.compensation_ticks, row.wage_ticks + row.benefit_ticks)

    def test_scheduled_contracts_can_share_a_binding_goods_budget(self):
        plan = self.plan()
        cash = plan.spending_ticks - plan.planned_goods_lots*plan.price + 20_000*plan.price
        def settle(shared):
            return services.close(self.state, plan, authorized_budget=cash, available_goods_lots=100_000,
                                  joint_appropriation=shared)
        residual, joint = settle(False), settle(True)
        self.assertEqual(residual.capital_lots, 0)
        self.assertEqual(joint.capital_lots, round(20_000 * 290 / (290+479)))
        self.assertEqual(joint.procurement_lots + joint.capital_lots, 20_000)
        self.assertEqual(joint.spending_ticks, residual.spending_ticks)
        self.assertEqual(joint.transfer_ticks, residual.transfer_ticks)
        self.assertEqual(joint.hours, residual.hours)

    def test_public_opening_can_transfer_an_exact_existing_stock(self):
        state = services.opening(gdp_lots=1_000_000, labour_hours=1_000_000,
                                 price=1_000_000, wage=650_000, capital_stock_lots=63_041)
        row = services.snapshot(state)
        self.assertEqual(row.capital_stock_lots, 63_041)
        planned = self.plan(state)
        next_row = services.close(state, planned, authorized_budget=0, available_goods_lots=0)
        self.assertEqual(next_row.capital_stock_lots, 63_041 - row.depreciation_lots)

    def test_fully_authorized_plan_settles_and_accounts_for_cash(self):
        planned = self.plan(nonlabour_income_ticks=200_000_000_000)
        row = services.close(self.state, planned, authorized_budget=planned.spending_ticks,
                             available_goods_lots=100_000)
        self.assertEqual(row.hours, sum(x.hours for x in planned.sectors))
        self.assertEqual(row.spending_ticks, planned.spending_ticks)
        self.assertEqual(row.gross_spending_ticks, row.spending_ticks + row.payroll_tax_ticks)
        self.assertEqual(row.cash_wage_ticks + row.payroll_tax_ticks, row.wage_ticks)
        self.assertEqual(row.spending_ticks, row.cash_wage_ticks + row.benefit_ticks
                         + row.transfer_ticks + (row.procurement_lots + row.capital_lots) * row.price)
        self.assertEqual(planned.tax_ticks, planned.business_tax_ticks + planned.nonlabour_tax_ticks)
        self.assertEqual(planned.nonlabour_tax_ticks, 50_000_000_000)

    def test_no_unfunded_payments_or_purchases(self):
        planned = self.plan()
        for allowance in (0, 123, 75_000_000_011, 220_000_000_000):
            with self.subTest(allowance=allowance, goods=13):
                row = services.close(self.state, planned, authorized_budget=allowance,
                                     available_goods_lots=13)
                self.assertLessEqual(row.spending_ticks, allowance)
                self.assertLessEqual(row.procurement_lots + row.capital_lots, 13)
                for previous, current in zip(self.state.sectors, row.sectors, strict=True):
                    self.assertEqual(current.capital_stock_lots, previous.capital_stock_lots
                                     - current.depreciation_lots + current.capital_lots)
                    self.assertEqual(current.deferred_capital_lots + current.capital_lots,
                                     current.capital_due_lots)
        row = services.close(self.state, planned, authorized_budget=0, available_goods_lots=100_000)
        self.assertEqual((row.hours, row.employment, row.service_lots, row.spending_ticks), (0, 0, 0, 0))
        self.assertGreater(row.service_price, 0)
        self.assertGreater(row.depreciation_lots, 0)
        self.assertGreater(row.unpaid_transfer_ticks, 0)

    def test_public_labour_resources_bind_and_nominal_wage_does_not_raise_real_service(self):
        planned = self.plan(total_labour_hours=990_000, market_labour_hours=920_000,
                            total_labour_jobs=950_000, market_labour_jobs=900_000)
        self.assertLessEqual(sum(x.hours for x in planned.sectors), 70_000)
        self.assertLessEqual(sum(x.employment for x in planned.sectors), 50_000)
        rows = []
        for wage in (650_000, 970_000):
            planned = self.plan(wage=wage)
            rows.append(services.close(self.state, planned, authorized_budget=planned.spending_ticks,
                                       available_goods_lots=100_000))
        self.assertEqual(rows[0].service_lots, rows[1].service_lots)
        self.assertGreater(rows[1].compensation_ticks, rows[0].compensation_ticks)

    def test_fixed_opening_service_weights_retain_fractional_lots(self):
        state = services.opening(gdp_lots=500_000, labour_hours=1_000_000, price=1_000_000,
                                 wage=650_000)
        planned = self.plan(state, total_labour_hours=820_001)
        row = services.close(state, planned, authorized_budget=planned.spending_ticks,
                             available_goods_lots=100_000)
        self.assertEqual(row.hours, 1)
        i = next(i for i, sector in enumerate(row.sectors) if sector.hours)
        base = state.basis.sectors[i]
        self.assertEqual(row.service_volume, Fraction(base.compensation_ticks,
                                                      base.hours * state.price))
        self.assertEqual(row.service_lots, 0)
        self.assertAlmostEqual(row.service_price * row.service_volume, row.compensation_ticks)

    def test_fiscal_stabilizers_and_capital_independence(self):
        normal = self.plan()
        downturn = self.plan(activity_bps=-500, business_payroll=410_000_000_000,
                             nonlabour_income_ticks=0)
        self.assertGreater(downturn.transfers.ei_ticks, normal.transfers.ei_ticks)
        self.assertEqual(downturn.transfers.pension_ticks, normal.transfers.pension_ticks)
        self.assertEqual(downturn.transfers.child_ticks, normal.transfers.child_ticks)
        self.assertLess(downturn.business_tax_ticks, normal.business_tax_ticks)
        self.assertEqual(tuple(s.capital_requested_lots for s in normal.sectors),
                         tuple(s.capital_requested_lots for s in downturn.sectors))

    def test_new_projects_cannot_execute_until_due_and_shortfalls_roll(self):
        normal = self.plan()
        growth = self.plan(population_bps=200)
        self.assertGreater(sum(s.capital_requested_lots for s in growth.sectors),
                           sum(s.capital_requested_lots for s in normal.sectors))
        self.assertEqual(tuple(s.capital_due_lots for s in growth.sectors),
                         tuple(s.capital_due_lots for s in normal.sectors))
        blocked = services.close(self.state, growth, authorized_budget=growth.spending_ticks,
                                 available_goods_lots=0)
        next_plan = self.plan(blocked.state)
        for x, y in zip(blocked.sectors, next_plan.sectors, strict=True):
            self.assertGreater(y.capital_due_lots, x.deferred_capital_lots)
        # The federal cohort has eight quarters from a new request to delivery.
        state = self.state
        for quarter in range(1, 10):
            request = growth if quarter == 1 else self.plan(state)
            result = services.close(state, request, authorized_budget=request.spending_ticks,
                                    available_goods_lots=100_000)
            if quarter < 9:
                self.assertEqual(result.sectors[0].capital_due_lots, normal.sectors[0].capital_due_lots)
            else:
                self.assertEqual(result.sectors[0].capital_lots, growth.sectors[0].capital_requested_lots)
            state = result.state


if __name__ == "__main__":
    unittest.main()
