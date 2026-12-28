"""End-to-end checks for coupled fiat operations and comparison intake."""
from dataclasses import replace
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from benchmarks.independent.fiat import FiatConfig, productivity_path, simulate


class FiatTest(unittest.TestCase):
    def test_stationary_with_paid_production_and_funded_interest(self):
        for mode in ('sticky', 'flexible'):
            with self.subTest(mode=mode):
                run = simulate((0,) * 100, FiatConfig(price_mode=mode))
                self.assertTrue(run.survived)
                self.assertEqual(run.steady.output, 1)
                for row in run.quarters:
                    self.assertEqual(row.output, 1)
                    self.assertEqual(row.consumption, 1)
                    self.assertEqual(row.debt, F(28, 5))
                    self.assertEqual(row.nominal_debt, F(28, 5))
                    self.assertEqual(row.real_rate, F(1, 200))
                    self.assertEqual(row.tax, F(7, 250))
                    self.assertEqual(row.interest, row.tax)
                    self.assertEqual(tuple(x.wages for x in row.households), (F(333_333_333_333, 10**12), F(1, 2)))
                    self.assertEqual(tuple(x.consumption for x in row.households), (F(2, 5), F(3, 5)))
                    self.assertEqual(row.effort, 1)
                    self.assertEqual(row.opening_cash_ticks, row.closing_cash_ticks)
                    self.assertFalse(any(row.residuals.values()))

    def test_shock_timing_and_independent_flexible_price_condition(self):
        path = productivity_path(80)
        self.assertEqual(path[:3], (F(1, 1000), F(1, 1250), F(2, 3125)))
        sticky = simulate(path)
        flexible = simulate(path, FiatConfig(price_mode='flexible'))
        self.assertTrue(sticky.survived and flexible.survived)
        impact = flexible.quarters[0]
        ideal = F(5002, 5000) / F(1001, 1000)
        self.assertLess(abs(impact.price - ideal), F(1, 10**10))
        self.assertLess(impact.price, sticky.quarters[0].price)
        self.assertEqual(sticky.quarters[0].nominal_rate, F(1, 200))
        self.assertEqual(flexible.quarters[1].nominal_rate, F(1, 200) + F(3, 2) * impact.inflation)
        self.assertLess(flexible.quarters[3].output, 1)
        for run in (sticky, flexible):
            self.assertGreater(run.quarters[0].output, 1)
            self.assertGreater(run.quarters[0].consumption, 1)
            self.assertTrue(all(not any(row.residuals.values()) for row in run.quarters))
            self.assertEqual(run.quarters, simulate(productivity_path(160), run.config).quarters[:80])
            self.assertEqual(run.quarters, simulate((*path, F(-1, 5)), run.config).quarters[:80])
            self.assertLess(abs(run.quarters[-1].output - 1), F(1, 10**8))

    def test_household_financing_wedge_and_failed_fiscal_settlement(self):
        config = replace(FiatConfig(), firm_cash=F(0), household_cash=F(0))
        run = simulate((0, 0, 0), config)
        self.assertFalse(run.survived)
        self.assertEqual(len(run.quarters), 1)
        row = run.quarters[0]
        self.assertEqual(row.status, 'fiscal_shortfall')
        self.assertEqual(row.output, 0)
        self.assertEqual(row.tax, 0)
        self.assertEqual(row.interest, 0)
        self.assertEqual(row.unpaid_interest_ticks, 28_000_000_000)
        self.assertEqual(row.unpaid_tax_ticks, row.unpaid_interest_ticks)
        self.assertFalse(any(row.residuals.values()))

    def test_indexed_note_loss_and_rebate_postings(self):
        run = simulate((F(-1, 4),), FiatConfig(price_mode='flexible'))
        row, = run.quarters
        self.assertTrue(run.survived)
        self.assertEqual(row.price, F(6, 5))
        self.assertEqual(row.real_rate, F(-13, 80))
        self.assertEqual(row.nominal_debt, F(168, 25))
        self.assertEqual(row.interest, F(-273, 250))
        self.assertEqual(row.tax, F(-273, 250))
        self.assertEqual(row.nominal_debt - run.steady.nominal_debt + row.interest, F(7, 250))
        by_kind = {entry.event.kind: entry for entry in run.journal}
        payments = by_kind['negative_coupon'].settlements
        self.assertEqual({p.payment.source: p.paid_ticks for p in payments},
                         {'low': 436_800_000_000, 'high': 655_200_000_000})
        rebates = by_kind['tax_rebate'].settlements
        self.assertEqual({p.payment.destination: p.paid_ticks for p in rebates},
                         {'low': 436_800_000_000, 'high': 655_200_000_000})
        for household in row.households:
            wallet_change = 0
            for entry in run.journal[1:]:
                for posting in entry.postings:
                    if posting.account_id == household.name:
                        wallet_change += posting.debit_ticks - posting.credit_ticks
            self.assertEqual(wallet_change, household.closing_cash_ticks - household.opening_cash_ticks)
            self.assertLessEqual(household.consumption, household.offered)
            self.assertLessEqual(household.offered, household.demand)

    def test_accounting_rejects_wrong_cash_postings(self):
        from benchmarks.independent.fiat import _FiatEconomy

        original = _FiatEconomy.clear

        def wrong_goods_destination(economy, kind, instructions):
            if kind == 'goods':
                return original(economy, kind, tuple((source, 'treasury', ticks)
                                                      for source, _, ticks in instructions))
            return original(economy, kind, instructions)

        with patch.object(_FiatEconomy, 'clear', wrong_goods_destination):
            with self.assertRaisesRegex(ValueError, 'accounting residual'):
                simulate((0,))

    def test_redistributed_cash_and_perishable_goods(self):
        perturbed = simulate((0,) * 200, FiatConfig(cash_shift=F(1, 25)))
        first, last = perturbed.quarters[0], perturbed.quarters[-1]
        self.assertGreater(first.households[0].consumption, F(2, 5))
        self.assertLess(first.households[1].consumption, F(3, 5))
        self.assertLessEqual(abs(last.closing_cash_ticks[0] - perturbed.steady.closing_cash_ticks[0]), 5)
        constrained = simulate((0,), FiatConfig(household_cash=0))
        row, = constrained.quarters
        self.assertTrue(constrained.survived)
        self.assertEqual(row.output, 1)
        self.assertEqual(row.output, row.consumption + row.scrappage)
        self.assertGreater(row.scrappage, 0)
        self.assertEqual(row.closing_cash_ticks[2], row.opening_cash_ticks[2])
        self.assertFalse(any(row.residuals.values()))

    def test_invalid_inputs_fail_before_result(self):
        for path in ((-1,), (float('nan'),), (True,)):
            with self.subTest(path=path), self.assertRaises(ValueError):
                simulate(path)
        with self.assertRaises(ValueError):
            FiatConfig(price_adjustment=1.1)
        with self.assertRaisesRegex(ValueError, 'price below minimum quote unit'):
            simulate((10**12,), FiatConfig(price_mode='flexible', wage_response=0))


if __name__ == '__main__':
    unittest.main()
