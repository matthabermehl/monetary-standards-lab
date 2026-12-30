"""Independent scalar expectations and calendar boundary checks."""
from math import isfinite
from types import SimpleNamespace as N
from unittest import TestCase

from . import statistics, volume


def fixture(n=91):
    rows, details, series, staff = [], [], [], []
    for t in range(n):
        rows.append(N(produced=50., potential=100., wage=2., quote=2.))
        staff.append(N(market_hours=200., market_jobs=100.))
        sector = N(capital_requested_lots=9, capital_due_lots=7, deferred_capital_lots=2)
        services = N(hours=25, employment=10, wage_ticks=100, compensation_ticks=120, payroll_tax_ticks=10,
                     consumption_ticks=170, capital_lots=5, procurement_lots=20,
                     depreciation_ticks=10, spending_ticks=210, transfer_ticks=30,
                     unpaid_transfer_ticks=3, capital_stock_lots=1000, sectors=(sector,),
                     state=N(transfers=N(ei_ticks=10, pension_ticks=15, child_ticks=5)))
        auction = N(revenue=200, remittance=5, interest=20, issued=50, unfunded=4,
                    issued_domestic=30, issued_foreign=15, issued_central=5,
                    matured_domestic=10, matured_foreign=5, matured_central=0)
        treasury = N(principal=200, cash=17,
                     bonds=(N(holder="domestic", principal=100), N(holder="foreign", principal=60),
                            N(holder="central", principal=40)))
        trade = N(exports=(10, 20, 5), export_receipts=70, import_cost=(20, 10),
                  state=N(fx=1.4, cash=90))
        details.append(N(services=services, auction=auction, treasury=treasury, trade=trade))
        nominal = volume.Breakdown(300, 30, 100, 40, 120, 10, 300, 10, 70, -30, 50)
        series.append(N(business=100 * 1.01**t, price=1., nominal=nominal,
                        contribution=volume.Breakdown(*(.001 for _ in range(11)))))
    return N(rows=rows, details=details, failure=None), tuple(series), N(staff=staff)


class StatisticsTest(TestCase):
    def test_exact_sample_ratios_and_stocks(self):
        run, series, policy = fixture()
        result = statistics.sample(run, series, policy)
        self.assertTrue(all(type(x) is float and isfinite(x) for x in result.values()))
        self.assertEqual(result["gross_issuance_ticks"], 67 * 50.)
        self.assertEqual(result["government_spending_ticks"], 67 * 210.)
        self.assertAlmostEqual(result["government_spending_gdp_share"], 21.)
        self.assertAlmostEqual(result["government_balance_gdp_share"], -2.5)
        self.assertAlmostEqual(result["gross_receipts_gdp_share"], 21.5)
        self.assertAlmostEqual(result["new_capital_plans_gdp_share"], 1.8)
        self.assertEqual(result["debt_end_ticks"], 200.)
        self.assertAlmostEqual(result["debt_gdp_share"], 5.)
        self.assertEqual(result["debt_domestic_share"], 50.)
        self.assertEqual(result["public_hours_share"], 20.)
        self.assertEqual(result["deferred_capital_lots_end"], 2.)
        self.assertEqual(result["deferred_capital_lots_mean"], 2.)
        self.assertEqual(result["capital_requested_lots"], 67 * 9.)
        self.assertAlmostEqual(result["net_exports_gdp_share"], 4.)
        self.assertAlmostEqual(result["government_contribution_mean"], .3)
        self.assertAlmostEqual(result["productivity_mean"], 100 * (1.01**4 - 1))
        self.assertEqual(result["real_wage_mean"], 0.)
        self.assertEqual(statistics.labour(run, series, policy),
                         {k: result[k] for k in ("productivity_mean", "real_wage_mean")})

    def test_fiscal_balance_matches_cash_less_net_principal(self):
        from .test_model import example, synthetic
        case = synthetic(90, broad_levy=0)
        run = example(case)
        series = volume.measure(run.rows, run.details)
        for development, before, end in ((False, 0, 67), (True, 71, 90)):
            result = statistics.sample(run, series, case.policy, development=development)
            opening, closing = (run.details[i].treasury for i in (before, end))
            net = closing.cash-opening.cash - (closing.principal-opening.principal)
            output = sum(x.nominal.output for x in series[before+1:end+1])
            self.assertGreater(result["remittance_ticks"], 0)
            self.assertAlmostEqual(result["government_balance_gdp_share"], 100*net/output)

    def test_all_employee_wages_exclude_public_benefits_and_use_realized_hours(self):
        run, series, policy = fixture()
        # Opening real hourly wage is (2*100 + 100)/(100+25) = 2.4.
        # t>=4 has public wages 200, so all-employee wage becomes 3.2.
        for t in range(4, 91):
            run.details[t].services.wage_ticks = 200
            run.details[t].services.compensation_ticks = 999999
        measured = statistics.labour(run, series, policy)
        self.assertAlmostEqual(measured["real_wage_mean"], 4 * 100 * (3.2/2.4 - 1) / 64)

    def test_training_and_development_boundaries(self):
        run, series, policy = fixture()
        for t in (0, 68, 69, 70, 71):
            run.details[t].auction.issued = 999999
        self.assertEqual(statistics.sample(run, series, policy)["gross_issuance_ticks"], 67 * 50.)
        self.assertEqual(statistics.sample(run, series, policy, development=True)["gross_issuance_ticks"], 19 * 50.)
        short, values, design = fixture(68)
        statistics.sample(short, values, design)
        with self.assertRaisesRegex(ValueError, "calendar"):
            statistics.labour(short, values, design, development=True)

    def test_zero_debt_and_failed_run(self):
        run, series, policy = fixture()
        for detail in run.details:
            detail.treasury.principal = 0
            detail.treasury.bonds = ()
        result = statistics.sample(run, series, policy)
        self.assertEqual(result["debt_central_share"], 0.)
        run.failure = "interrupted"
        with self.assertRaisesRegex(ValueError, "failed"):
            statistics.sample(run, series, policy)
