"""Program responses, isolation, chronology and deliberate violations."""
from dataclasses import replace
from math import exp, log
import unittest

from studies.fit.fiscal import programs
from studies.fit.labour.supply import quarter
from studies.fit.public import services


class ProgramsTest(unittest.TestCase):
    def setUp(self):
        self.state = services.opening(gdp_lots=1000000, labour_hours=1000000,
                                     price=1000000, wage=650000)
        self.inputs = dict(total_labour_hours=1000000, market_labour_hours=820000,
                           population_bps=10, activity_bps=-1000, price=1020000,
                           wage=660000, business_payroll=520000000000,
                           available_goods_lots=100000, nonlabour_income_ticks=10000)
        self.response = programs.EIResponse(3., -4., -.05, .05, 63, '1998Q2', '2013Q4', .5, 'test')

    def plan(self, **kw):
        return programs.plan(self.state, response=self.response, ei_deterioration_bps=100,
                             **kw, **self.inputs)

    def test_response_switches_are_independent_and_preserve_others(self):
        original = services.plan(self.state, **self.inputs)
        both = self.plan()
        ei_off = self.plan(ei_response=False)
        tax_off = self.plan(tax_response=False)
        neither = self.plan(ei_response=False, tax_response=False)
        self.assertGreater(both.transfers.ei_ticks, ei_off.transfers.ei_ticks)
        self.assertEqual(both.transfers, tax_off.transfers)
        self.assertEqual(ei_off.transfers, neither.transfers)
        self.assertEqual(both.business_tax_ticks, ei_off.business_tax_ticks)
        self.assertEqual(tax_off.business_tax_ticks, neither.business_tax_ticks)
        self.assertLess(both.business_tax_ticks, tax_off.business_tax_ticks)
        for row in (both, ei_off, tax_off, neither):
            self.assertEqual(row.sectors, original.sectors)
            self.assertEqual(row.nonlabour_tax_ticks, original.nonlabour_tax_ticks)
            self.assertEqual(row.transfers.pension_ticks, original.transfers.pension_ticks)
            self.assertEqual(row.transfers.child_ticks, original.transfers.child_ticks)
            self.assertEqual(row.planned_goods_lots, original.planned_goods_lots)
            self.assertIs(row.prior, self.state)
        self.assertEqual(self.plan(ei_mode='slack'), original)
        expected_ei = services._divide(self.state.basis.transfers.ei_ticks * neither.population * 660000,
                                      services.POPULATION_UNIT * 650000)
        self.assertEqual(neither.transfers.ei_ticks, expected_ei)
        self.assertEqual(neither.business_tax_ticks, 520000000000*3200//10000)

    def test_neutral_zero_and_support(self):
        self.assertEqual(self.response.multiplier_bps(0), 10000)
        self.assertEqual(self.response.multiplier_bps(100000), round(10000*exp(.15)))
        self.assertEqual(self.response.multiplier_bps(-100000), round(10000*exp(-.15)))
        zero = dict(self.inputs, business_payroll=0, available_goods_lots=0)
        with self.assertRaises(ValueError):
            programs.plan(self.state, response=self.response, **zero)
        row = programs.plan(self.state, response=self.response, ei_deterioration_bps=0, **zero)
        self.assertEqual(row.business_tax_ticks, 0)
        self.assertGreater(row.transfers.ei_ticks, 0)
        self.assertEqual(programs.deterioration_bps(90, 100, 100, 100), 1054)
        with self.assertRaises(ValueError):
            programs.deterioration_bps(0, 100, 100, 100)
        with self.assertRaises(ValueError):
            self.plan(ei_mode='unknown')
        with self.assertRaises(ValueError):
            programs.plan(self.state, **self.inputs)
        with self.assertRaises(ValueError):
            replace(self.response, sensitivity=-1)

    def test_training_fit_and_future_poison(self):
        e = {quarter(t): 100*exp(.02*((t%7)-3)) for t in range(68)}
        p = {quarter(t): 200. for t in range(68)}
        gdp = {quarter(t): 1000. for t in range(68)}
        ei = {}
        for t in range(5, 68):
            x = log(e[quarter(t-5)]/e[quarter(t-1)])
            ei[quarter(t)] = 1000*exp(-4+2*x)
        fitted = programs.estimate(ei, gdp, e, p)
        self.assertAlmostEqual(fitted.sensitivity, 2.)
        self.assertAlmostEqual(fitted.intercept, -4.)
        self.assertAlmostEqual(fitted.r_squared, 1.)
        self.assertEqual(fitted.observations, 63)
        source_dates = {k.replace('Q', '-Q'): v for k, v in ei.items()}
        self.assertEqual(programs.estimate(source_dates, gdp, e, p), fitted)
        reversed_ei = {quarter(t): 1000*exp(-4-2*log(e[quarter(t-5)]/e[quarter(t-1)]))
                       for t in range(5, 68)}
        with self.assertRaisesRegex(ValueError, 'negative sign'):
            programs.estimate(reversed_ei, gdp, e, p)
        for series in (ei, gdp, e, p):
            series['2014Q1'] = float('nan')
            series['2019Q3'] = -1
        self.assertEqual(programs.estimate(ei, gdp, e, p), fitted)
        with self.assertRaises(KeyError):
            programs.estimate(ei, gdp, e | {}, {k: v for k, v in p.items() if k != '1997Q1'})
        ei['2009Q1'] = -1
        with self.assertRaises(ValueError):
            programs.estimate(ei, gdp, e, p)
