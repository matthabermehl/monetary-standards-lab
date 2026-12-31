"""Check the integrated Canadian split and resource constraints on synthetic inputs."""
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.growing.model import innovations
from studies.fit.labour.supply import quarter
from studies.fit.public import model as public, volume
from studies.fit.public.test_model import synthetic, example
from . import budgets, fit, model, programs, replay


def experiment(n=24, **changes):
    previous = synthetic(n, broad_levy=1900, joint_appropriation=True)
    b = budgets.Basis(Fraction(3, 2), Fraction(6, 5), Fraction(7, 100), Fraction(6, 100),
                      Fraction(3, 100), 6200, 3800, 4900, 2000, 2700)
    response = programs.EIResponse(2., -4., -.02, .02, 63, "1998Q2", "2013Q4", .08, "synthetic")
    p = model.Design(**dict(public.items(previous.policy), rules=budgets.rules(previous.policy.rules, b)),
                     basis=b, response=response, deterioration=(100,)*n)
    return model.run(innovations(161001, n), previous.p, previous.labour, replace(p, **changes), previous.oil)


class FiscalTest(TestCase):
    def test_same_year_anchor_has_correct_stock_and_flow_units(self):
        values = dict(federal_bonds_book=300, provincial_bonds_book=200,
                      federal_interest=4, provincial_interest=2,
                      federal_total_liabilities_book=400, provincial_total_liabilities_book=250,
                      federal_provincial_grants_paid=3, federal_income_taxes=6, provincial_income_taxes=4,
                      federal_production_taxes=3, provincial_production_taxes=7, federal_fixed_capital=1)
        government = dict(gdp_nominal=100, government_oas=2, government_cpp=2,
                          government_qpp=1, government_investment_nominal=4)
        def panel(series):
            return {k: {"1997-Q1": v*1_000_000_000, "2015-Q1": 0} for k, v in series.items()}
        b = budgets.anchors(panel(values), panel(government))
        self.assertEqual((b.federal_ratio, b.provincial_ratio, b.grant_ratio), (3, 2, Fraction(3, 100)))
        self.assertEqual((b.federal_coupon, b.provincial_coupon), (Fraction(1, 25), Fraction(4, 125)))
        self.assertEqual((b.federal_income, b.federal_indirect, b.federal_capital), (6000, 3000, 2500))
        self.assertEqual(budgets.opening(b, 1000).principal, 5000)

    def test_two_treasuries_through_renewal_reporting_and_consolidation(self):
        r = experiment()
        self.assertIsNone(r.failure)
        nominal = volume.measure(r.rows, r.details)
        opening = r.details[0]
        self.assertEqual(opening.opening_gdp, nominal[0].nominal.output)
        self.assertEqual(opening.treasury.federal.principal, round(Fraction(3*opening.opening_gdp, 2)))
        self.assertEqual(opening.treasury.cash, 0)
        self.assertEqual(opening.treasury.provincial.central_principal, 0)
        for t, d in enumerate(r.details[1:], 1):
            before = r.details[t-1]
            a = d.auction
            self.assertEqual(d.foreign.cash, before.foreign.cash + a.foreign_delta
                             + sum(d.trade.import_cost)-d.trade.export_receipts)
            self.assertEqual(d.foreign.cash, d.trade.state.cash)
            self.assertEqual(a.revenue, r.rows[t].tax_low+r.rows[t].tax_high)
            self.assertEqual(d.services.spending_ticks, sum(x.spending_ticks for x in d.paid))
            self.assertEqual(a.grant, a.provincial.revenue-d.allocation.provincial.tax_ticks)
            self.assertEqual(a.revenue, a.federal.revenue+a.provincial.revenue-a.grant)
            self.assertEqual(a.provincial.issued_central, 0)
            old, now = r.rows[t-1].book, r.rows[t].book
            self.assertEqual(now.reserves-now.advance-old.reserves+old.advance,
                             d.treasury.reserve_counterpart-before.treasury.reserve_counterpart)
            for i, level in enumerate(("federal", "provincial")):
                start = getattr(before.treasury, level)
                end = getattr(d.treasury, level)
                issue = getattr(a, level)
                grant = a.grant if level == "federal" else 0
                self.assertEqual(end.cash, start.cash+issue.revenue+issue.remittance+issue.issued
                                 -issue.debt_service-grant-d.paid[i].spending_ticks)
                self.assertEqual(end.principal, start.principal+issue.issued-issue.matured)
                if t > 20:
                    self.assertEqual(issue.matured, getattr(r.details[t-20].auction, level).issued)
            self.assertLessEqual(d.protected+r.states[t].high_savings.locked, now.high)
            self.assertEqual(sum(r.allocations[t]), r.rows[t].investment+d.services.capital_lots)
            self.assertLessEqual(d.foreign.retention_bps, 250)

    def test_first_labour_signal_uses_prior_year_and_no_future_employment(self):
        census = (SimpleNamespace(total=100),)*6
        jobs = {quarter(t): 100 for t in range(4)}
        jobs["1998Q1"] = 90
        self.assertEqual(fit.signals(jobs, census), (0, 0, 0, 0, 1054))
        jobs["1998Q2"] = 10_000
        self.assertEqual(fit.signals(jobs, census)[4], 1054)

    def test_switches_reach_both_budget_and_bank(self):
        none = experiment(4, borrowing=False, inherited=False)
        self.assertIsNone(none.failure)
        self.assertTrue(all(d.treasury.principal == 0 for d in none.details))
        self.assertGreater(experiment(4).details[0].treasury.principal, 0)
        self.assertEqual(experiment(4, stabilizers=False).rows,
                         experiment(4, tax_response=False, ei_response=False).rows)
        self.assertNotEqual(experiment(4).rows, experiment(4, stabilizers=False).rows)
        with self.assertRaisesRegex(ValueError, "portfolio_mode"):
            experiment(3, cash_buffer_bps=400)

    def test_split_prior_switches_reproduce_saved_joint_control(self):
        base = synthetic(8)
        off = replay.PreviousDesign(**public.items(base.policy), ei_response=False, tax_response=False)
        self.assertEqual(example(replace(base, policy=off)).rows,
                         example(replace(base, policy=replace(base.policy, stabilizers=False))).rows)
        self.assertNotEqual(example(replace(base, policy=off)).rows, example(base).rows)
