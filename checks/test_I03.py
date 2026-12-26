"""Synthetic life-cycle and resource accounting acceptance checks."""

from dataclasses import replace
from fractions import Fraction
import unittest

from lab.footprint import (FACTORY, GRID, HOME, RECIPES, TABLE, account, compare, example, payment_example,
                           product_account, replay)
from lab.footprint.accounts import Activity, FinalUse, Impact, input_output
from lab.footprint.physical import Move, Stock, balance
from lab.products import example as product_example, run as run_products


def from_market(case):
    products = product_account(run_products(case), RECIPES, producer=FACTORY, households=HOME)
    return account(products, payment_example(False), TABLE, (), GRID)


class FootprintChecks(unittest.TestCase):
    def test_actual_rebound_and_full_monetary_break_even(self):
        run = example()
        self.assertEqual(run.engineering_grams_co2e, 100_000)
        self.assertEqual(run.rebound_60.rebound, Fraction(3, 5))
        self.assertEqual(run.rebound_120.rebound, Fraction(6, 5))
        self.assertEqual(dict(run.rebound_60.whole_system_rebound)['co2e_grams'], 1)
        self.assertEqual(dict(run.rebound_120.whole_system_rebound)['co2e_grams'], Fraction(8, 5))
        self.assertEqual(run.rebound_60.break_even_grams_co2e, 40_000)
        self.assertEqual(run.rebound_60.extra_infrastructure.co2e_grams, 40_000)
        self.assertEqual(run.rebound_60.net_grams_co2e, 0)
        self.assertEqual(run.rebound_120.net_grams_co2e, -60_000)
        self.assertIsNone(run.rebound_120.break_even_grams_co2e)
        for case in (run.baseline, run.engineering, run.realized_60, run.realized_120):
            self.assertEqual((case.product.requested_kg, case.product.delivered_kg, case.product.unmet_kg), (40, 40, 0))
            self.assertEqual(case.per_delivered_kg.co2e_grams, case.whole.co2e_grams / 40)
            self.assertEqual(sum(dict(case.by_region).values(), Impact()), case.whole)
        self.assertFalse(run.rebound_60.net_saving_claimable)
        self.assertFalse(run.rebound_120.net_saving_claimable)

    def test_payment_only_switch_retains_common_services_and_opportunity_cost(self):
        fiat = replay(modular=True, bitcoin=False)
        bitcoin = replay(modular=True, bitcoin=True)
        self.assertEqual(fiat.product, bitcoin.product)
        self.assertEqual(fiat.other_consumption, bitcoin.other_consumption)
        self.assertEqual(fiat.physical, bitcoin.physical)
        self.assertEqual(fiat.common_payment_impact, bitcoin.common_payment_impact)
        self.assertEqual((fiat.common_payment_impact.electricity_kwh, bitcoin.common_payment_impact.electricity_kwh),
                         (10, 10))
        self.assertEqual((fiat.incremental_payment.electricity_kwh, bitcoin.incremental_payment.electricity_kwh),
                         (8, 48))
        self.assertEqual((fiat.payment_impact.co2e_kg, bitcoin.payment_impact.co2e_kg), (18, 58))
        difference = compare(fiat, fiat, bitcoin)
        self.assertEqual(difference.realized_nonfinancial_saving, Impact())
        self.assertEqual(difference.net_grams_co2e, -40_000)
        self.assertIsNone(difference.rebound)
        self.assertEqual(difference.whole_system_rebound, ())

    def test_material_stocks_trade_waste_and_reshipments(self):
        case = replay(modular=True, bitcoin=True)
        ledger = case.physical
        self.assertEqual(sum(row.grams for row in ledger.opening), sum(row.grams for row in ledger.closing))
        stocks = {row.key: row.grams for row in ledger.closing}
        self.assertEqual(stocks[HOME, 'installed', 'steel'], 60_000)
        self.assertEqual(stocks[HOME, 'installed', 'copper'], 2000)
        home_steel = next(row for row in ledger.balances if (row.region, row.material) == (HOME, 'steel'))
        self.assertEqual((home_steel.opening_grams, home_steel.imported_grams, home_steel.exported_grams,
                          home_steel.closing_grams, home_steel.gap), (4000, 60_500, 4500, 60_000, 0))
        self.assertEqual((ledger.waste_generated_grams, ledger.landfill_grams, ledger.recovered_grams),
                         (6500, 3000, 3500))

        reship = Move('secondary resale', 2, FACTORY, HOME, 'secondary', 'secondary', 'steel', 3500)
        reallocated = balance((HOME, FACTORY), ledger.opening, ledger.moves + (reship,))
        self.assertEqual((reallocated.recovered_grams, reallocated.landfill_grams), (3500, 3000))
        with self.assertRaisesRegex(ValueError, 'external destination'):
            balance((HOME, FACTORY), ledger.opening, ledger.moves + (replace(reship, destination='outside'),))
        with self.assertRaisesRegex(ValueError, 'closing stock mismatch'):
            balance((HOME, FACTORY), ledger.opening, ledger.moves,
                    expected=(Stock(HOME, 'installed', 'steel', 60_001),))
        with self.assertRaisesRegex(ValueError, 'insufficient physical stock'):
            balance((HOME, FACTORY), ledger.opening, ledger.moves + (replace(reship, grams=3501),))

    def test_input_output_asymmetric_imports_and_exclusions(self):
        grids = {row.region: row for row in GRID}
        uses = (FinalUse('import services', FACTORY, 'home services', 10),
                FinalUse('import goods', HOME, 'factory goods', 2),
                FinalUse('metered unit', HOME, 'factory goods', 1, 'metered unit'))
        metered = Activity('metered unit', FACTORY, 'manufacture', 1000)
        result = input_output(TABLE, uses, (metered,), grids, 'average')
        self.assertEqual(dict(result.gross_output), {'home services': 12, 'factory goods': 8})
        self.assertEqual(tuple(row.key for row in result.imported_final_use), ('import services', 'import goods'))
        self.assertEqual(result.imported_intermediates, (('home services', 'factory goods', 2),
                                                         ('factory goods', 'home services', 6)))
        self.assertEqual(result.excluded_keys, ('metered unit',))
        self.assertEqual(result.footprint, Impact(10_000, 7000, 160, 28, 0))
        self.assertEqual(replay(modular=True, bitcoin=False).other_consumption.excluded_keys,
                         ('payment-hardware', 'washer:1', 'washer:2'))

    def test_reject_overlapping_electricity_or_missing_replaced_activity(self):
        grids = {row.region: row for row in GRID}
        power = Activity('metered unit', FACTORY, 'manufacture', 1000)
        use = FinalUse('metered unit', HOME, 'factory goods', 1)
        for active, demand, message in (
            ((power, power), (), 'duplicate energy'),
            ((power,), (use,), 'counted twice'),
            ((power,), (replace(use, bottom_up_key='missing'),), 'missing or duplicate'),
            ((replace(power, key='io:factory'),), (), 'overlaps'),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                input_output(TABLE, demand, active, grids, 'average')
        with self.assertRaisesRegex(ValueError, 'duplicate electricity'):
            replace(power, nonpower=Impact(electricity_wh=1000))

    def test_stage_specific_energy_and_grid_basis(self):
        base = replay(modular=False, bitcoin=False, factor='marginal')
        fixed = replay(modular=True, bitcoin=False, factor='marginal')
        comparison = compare(base, fixed, fixed)
        self.assertEqual(comparison.engineering_saving.co2e_grams, 150_020)
        self.assertEqual(dict(fixed.by_stage)['use'].electricity_wh, 4400)
        self.assertEqual(dict(fixed.by_stage)['use'].co2e_grams, 220)
        self.assertTrue(comparison.net_saving_claimable)
        mixed = compare(base, fixed, replay(modular=True, bitcoin=False, factor='average'))
        self.assertIn('unmatched_grid_basis', mixed.limits)
        mining = payment_example(True).mining
        self.assertEqual((mining.real_revenue, mining.budget_wh, mining.equipment_wh), (40, 40_000, 40_000))
        with self.assertRaisesRegex(ValueError, 'power budget'):
            replace(mining, hours=41).activity()
        with self.assertRaisesRegex(ValueError, 'hardware turnover'):
            replace(payment_example(True).hardware[0], closing=0)

    def test_unprocessed_waste_and_unmet_laundry_block_the_claim(self):
        run = example()
        lost = replay(modular=True, bitcoin=True, parts=0)
        self.assertEqual((lost.product.requested_kg, lost.product.delivered_kg, lost.product.unmet_kg), (40, 30, 10))
        self.assertEqual(lost.per_delivered_kg.co2e_grams, lost.whole.co2e_grams / 30)
        self.assertGreater(run.supply_shortfall.net_grams_co2e, 0)
        self.assertFalse(run.supply_shortfall.net_saving_claimable)
        self.assertIn('realized_service_loss_or_changed_cohort', run.supply_shortfall.limits)
        shipped = replay(modular=True, bitcoin=True, recover_waste=False)
        self.assertEqual(shipped.physical.pending_waste_grams, 4500)
        self.assertGreater(run.waste_shortfall.net_grams_co2e, 0)
        self.assertFalse(run.waste_shortfall.net_saving_claimable)
        self.assertIn('unprocessed_waste', run.waste_shortfall.limits)

    def test_same_total_service_cannot_hide_a_households_loss(self):
        fixture = replace(product_example(), faults=())
        first, second = fixture.buyers
        baseline = from_market(replace(fixture, buyers=(first, replace(second, cash_ticks=0))))
        switched = from_market(replace(fixture, buyers=(replace(first, cash_ticks=0), second)))
        self.assertEqual(baseline.product.delivered_kg, switched.product.delivered_kg)
        self.assertEqual(baseline.product.unmet_kg, switched.product.unmet_kg)
        self.assertEqual(baseline.product.delivered_kg, 20)
        comparison = compare(baseline, baseline, switched)
        self.assertEqual(comparison.limits, ('realized_service_loss_or_changed_cohort',))
        zero = from_market(replace(fixture, buyers=tuple(replace(buyer, cycles=0) for buyer in fixture.buyers)))
        self.assertEqual(zero.product.delivered_kg, 0)
        self.assertIsNone(zero.per_delivered_kg)
        self.assertIsNone(compare(zero, zero, zero).rebound)

    def test_reject_missing_i02_household_and_unmeasured_energy(self):
        result = run_products(product_example())
        truncated = replace(result, sales_service=replace(result.sales_service, outcomes=result.sales_service.outcomes[:1]),
                            outcomes=result.outcomes[:1])
        with self.assertRaisesRegex(ValueError, 'service denominator'):
            product_account(truncated, RECIPES, producer=FACTORY, households=HOME)
        first, *rest = result.outcomes
        bad = replace(result, outcomes=(replace(first, energy_wh=0), *rest))
        with self.assertRaisesRegex(ValueError, 'use energy'):
            product_account(bad, RECIPES, producer=FACTORY, households=HOME)

    def test_unmatched_infrastructure_services_block_comparison(self):
        baseline = replay(modular=False, bitcoin=False)
        engineering = replay(modular=True, bitcoin=False)
        bitcoin = replay(modular=True, bitcoin=True)
        window = replace(bitcoin.payments.window, completed_payments=19)
        shifted = replace(bitcoin, payments=replace(bitcoin.payments, window=window))
        result = compare(baseline, engineering, shifted)
        self.assertIn('unmatched_monetary_service', result.limits)
        self.assertFalse(result.net_saving_claimable)
        self.assertIsNone(result.break_even_grams_co2e)


if __name__ == '__main__':
    unittest.main()
