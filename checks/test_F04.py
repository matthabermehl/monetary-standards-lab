"""Synthetic country checks through the quarterly replay entry point."""
from dataclasses import replace
from fractions import Fraction
import unittest

from lab.country import Config, DEFAULT_SHOCKS, Shock, run
from lab.country.accounts import national_accounts


class CountryChecks(unittest.TestCase):
    def test_closed_country_and_label_control(self):
        bitcoin = run()
        conventional = run(Config(regime='K'))
        self.assertEqual(replace(bitcoin, regime='K'), conventional)
        self.assertEqual(len(bitcoin.quarters), 6)
        for quarter in bitcoin.quarters:
            with self.subTest(quarter=quarter.quarter):
                self.assertEqual(quarter.accounts.gap_ticks, 0)
                self.assertEqual(quarter.accounts.real_gap, 0)
                self.assertEqual(quarter.cash_gap_ticks, 0)
                self.assertEqual(quarter.hardship.person_quarters, 4)
                self.assertEqual(quarter.money.stock, 3340)
                purchased = sum(h.delivered[1].quantity for h in quarter.households)
                factory = quarter.factory
                self.assertEqual(factory.inventory_open + factory.output,
                                 factory.inventory_close + purchased + quarter.public_goods_delivered
                                 + quarter.housing_goods)
                self.assertEqual(factory.materials_open, factory.materials_close + factory.output)

        first, second, third, *_ = bitcoin.quarters
        self.assertEqual((first.factory.real_wage, first.factory.wage_ticks), (2.25, 224))
        self.assertEqual((first.payroll_ticks, first.labour_tax_ticks), (568, 142))
        self.assertEqual((first.accounts.household_goods_ticks, first.accounts.rental_services_ticks,
                          first.accounts.public_goods_ticks, first.accounts.inventory_investment_ticks,
                          first.accounts.construction_investment_ticks), (500, 100, 100, -80, 320))
        self.assertEqual((first.accounts.manufacturing_value_added_ticks, first.accounts.construction_value_added_ticks,
                          first.accounts.value_added_ticks), (720, 120, 940))
        self.assertEqual((first.housing_started, first.housing_delivered, first.work_in_progress_ticks), (1, 0, 320))
        self.assertEqual((second.housing_started, second.housing_delivered, second.work_in_progress_ticks,
                          second.housing_stock, second.structures_book_ticks), (0, 1, 0, 2, 320))
        self.assertEqual((first.fiscal.bond_principal_ticks, third.fiscal.bond_principal_ticks), (200, 0))
        self.assertEqual(dict(third.fiscal.expenditures)['principal'], 200)

    def test_homogeneous_nominal_scale(self):
        scale = 7
        baseline = run()
        scaled = run(Config(scale=scale))
        self.assertEqual(len(baseline.journal), len(scaled.journal))
        for left, right in zip(baseline.journal, scaled.journal, strict=True):
            self.assertEqual(left.event, right.event)
            self.assertEqual(right.stock_change, scale * left.stock_change)
            self.assertEqual([(p.account_id, scale * p.debit_ticks, scale * p.credit_ticks)
                              for p in left.postings],
                             [(p.account_id, p.debit_ticks, p.credit_ticks) for p in right.postings])
            self.assertEqual([(p.payment.payment_id, scale * p.paid_ticks, p.reason) for p in left.settlements],
                             [(p.payment.payment_id, p.paid_ticks, p.reason) for p in right.settlements])
        for left, right in zip(baseline.quarters, scaled.quarters, strict=True):
            self.assertEqual(tuple((key, value * scale) for key, value in left.close_cash), right.close_cash)
            self.assertEqual(replace(right.factory, wage_ticks=left.factory.wage_ticks), left.factory)
            self.assertEqual(right.factory.wage_ticks, scale * left.factory.wage_ticks)
            self.assertEqual(right.price_ticks, scale * left.price_ticks)
            self.assertEqual(right.accounts.value_added_ticks, scale * left.accounts.value_added_ticks)
            self.assertEqual(right.fiscal.public_arrears_ticks, scale * left.fiscal.public_arrears_ticks)
            self.assertEqual(right.credit.outstanding_ticks, scale * left.credit.outstanding_ticks)
            self.assertEqual(right.credit.incremental_baskets, left.credit.incremental_baskets)
            self.assertEqual(right.accounts.real_value_added, left.accounts.real_value_added)
            self.assertEqual(right.expected_inflation, left.expected_inflation)
            self.assertEqual(right.hardship, left.hardship)
            self.assertEqual(right.velocity, left.velocity)
            self.assertEqual([h.required_hours for h in right.households],
                             [h.required_hours for h in left.households])

    def test_credit_freeze_binds_and_keeps_prior_service(self):
        config = Config(factory_cash=0, treasury_cash=0, buyer_cash=0, initial_goods=0)
        baseline = run(config, (Shock(demand=20),) * 6)
        freeze = run(config, (Shock(demand=20),) + (Shock(demand=20, credit_open=False),) * 5)
        self.assertEqual(freeze.quarters[0], baseline.quarters[0])
        self.assertEqual(freeze.quarters[0].credit.draw_ticks, 900)
        self.assertEqual(dict(freeze.quarters[0].close_cash)['bank-reserve'], 1100)
        self.assertEqual(baseline.quarters[2].credit.draw_ticks, 180)
        denial = freeze.quarters[2].credit
        self.assertEqual((denial.requested_ticks, denial.draw_ticks, denial.reason), (180, 0, 'no_lenders'))
        self.assertLess(freeze.quarters[2].factory.output, baseline.quarters[2].factory.output)
        self.assertTrue(all(q.credit.draw_ticks == 0 for q in freeze.quarters[1:]))
        due = freeze.quarters[4].credit
        self.assertEqual((due.due_ticks, due.service_ticks, due.overdue_ticks), (945, 850, 95))
        self.assertEqual(freeze.quarters[5].credit.service_ticks, 95)
        self.assertEqual(freeze.quarters[5].credit.outstanding_ticks, 0)
        unfunded, = run(Config(bank_cash=20), DEFAULT_SHOCKS[:1]).quarters
        self.assertEqual((unfunded.credit.requested_ticks, unfunded.credit.draw_ticks, unfunded.credit.reason),
                         (340, 0, 'insufficient_capacity'))

    def test_productivity_in_a_labour_limited_quarter(self):
        case = Shock(workers=1, demand=30)
        opening, = run(shocks=(case,)).quarters
        better, = run(shocks=(replace(case, productivity=2),)).quarters
        self.assertEqual((opening.factory.binding, better.factory.binding), ('labour', 'labour'))
        self.assertEqual(opening.factory.employed, better.factory.employed)
        self.assertEqual((opening.factory.output, better.factory.output), (6, 12))
        self.assertEqual((opening.accounts.real_value_added, better.accounts.real_value_added), (580, 1060))

    def test_each_feedback_coefficient_has_its_own_dated_input(self):
        baseline = run().quarters
        no_price = run(Config(price_response=0)).quarters
        no_wage = run(Config(wage_response=0)).quarters
        flat_expectations = run(Config(expectation_response=0)).quarters
        self.assertEqual(baseline[0], no_price[0])
        self.assertEqual((baseline[1].price_ticks, no_price[1].price_ticks), (90, 100))
        self.assertEqual(baseline[1].wage_index_ticks, no_price[1].wage_index_ticks)
        self.assertEqual(baseline[0], no_wage[0])
        self.assertEqual((baseline[1].wage_factor, no_wage[1].wage_factor), (Fraction(16, 15), 1))
        self.assertNotEqual(baseline[1].factory.wage_ticks, no_wage[1].factory.wage_ticks)
        self.assertEqual(baseline[:2], flat_expectations[:2])
        self.assertEqual((baseline[2].expected_inflation, flat_expectations[2].expected_inflation),
                         (Fraction(-1, 40), 0))
        self.assertNotEqual(baseline[2].price_ticks, flat_expectations[2].price_ticks)
        self.assertIsNone(baseline[3].transaction_cpi_ticks)
        self.assertIsNone(baseline[3].cash_realized_gross_real)
        self.assertEqual(baseline[4].wage_index_ticks, 82)

    def test_fiscal_shortfall_without_a_funded_creditor(self):
        config = Config(treasury_cash=0, buyer_cash=0)
        shock = Shock(workers=0, demand=0, bond_target=200, bond_bid=200)
        row, = run(config, (shock,)).quarters
        self.assertEqual(row.bond_auction.unfunded_ticks, 200)
        self.assertEqual((row.public_goods_delivered, row.fiscal.closing_cash_ticks), (0, 0))
        self.assertEqual((row.fiscal.bond_principal_ticks, row.fiscal.public_arrears_ticks), (0, 300))
        self.assertEqual(sorted(bill.destination for bill in row.public_bills),
                         ['household-1', 'household-2', 'household-3'])
        self.assertFalse(row.bonds)
        self.assertEqual(row.benefit_ticks, 0)

    def test_idle_factory_carries_stocks_and_households_can_reenter(self):
        idle, reopened = run(Config(initial_goods=20), (Shock(demand=0, workers=0), Shock(demand=9))).quarters
        self.assertEqual((idle.factory.output, idle.factory.employed, idle.factory.inventory_close), (0, (), 15))
        self.assertEqual(idle.factory.materials_close, idle.factory.materials_open)
        self.assertEqual(idle.factory.capital_close, idle.factory.capital_open)
        self.assertEqual(reopened.factory.inventory_open, 15)
        self.assertEqual(reopened.factory.hired, (1, 2))
        self.assertEqual([h.state.household_id for h in idle.households], [1, 2, 3])
        self.assertEqual([h.state.household_id for h in reopened.households], [1, 2, 3])

    def test_assembly_funding_requires_a_worker_and_physical_goods(self):
        empty = Config(factory_cash=0, initial_goods=0, initial_materials=0)
        idle, = run(empty, (Shock(),)).quarters
        self.assertEqual((idle.credit.requested_ticks, idle.housing_started), (0, 0))
        assembly, = run(replace(empty, initial_goods=2), (Shock(workers=1),)).quarters
        self.assertEqual((assembly.factory.output, assembly.credit.draw_ticks, assembly.housing_started), (0, 120, 1))
        no_pay, = run(replace(empty, initial_materials=100), (Shock(productivity=80, demand=3),)).quarters
        self.assertEqual((no_pay.credit.requested_ticks, no_pay.factory.output, no_pay.housing_started), (0, 0, 0))

    def test_reject_unaccounted_inventory_or_construction(self):
        country = run()
        row = country.quarters[0]
        inputs = dict(entries=tuple(entry for entry in country.journal if entry.event.when.period.quarter == 1),
                      public_ticks=100, factory=row.factory, price=100, input_price=20, housing_goods=2,
                      housing_started=1, investment_ticks=320, public_goods=1, households=row.households)
        self.assertEqual(national_accounts(**inputs), row.accounts)
        with self.assertRaisesRegex(ValueError, 'GDP gap: 100 ticks, 100 base-price units'):
            national_accounts(**(inputs | {'factory': replace(row.factory, inventory_close=6)}))
        with self.assertRaisesRegex(ValueError, 'GDP gap: 1 ticks, 0 base-price units'):
            national_accounts(**(inputs | {'investment_ticks': 321}))

    def test_stronger_feedback_sensitivity_preserves_closure(self):
        path = run(Config(price_response=Fraction(1, 4), expectation_response=Fraction(1, 2))).quarters
        self.assertEqual((path[-1].price_ticks, path[-1].accounts.value_added_ticks), (8, 58))
        self.assertTrue(all(q.accounts.gap_ticks == q.accounts.real_gap == q.cash_gap_ticks == 0 for q in path))


if __name__ == '__main__':
    unittest.main()
