from math import log
from statistics import fmean
from unittest import TestCase

from studies.fit.growing.model import innovations
from .attribution import contributions, explain
from .model import compare
from .test_model import fixture


class Accounting(TestCase):
    def test_investment_decomposition_with_zero_sector(self):
        terms = contributions((50, 0, 20, 10, 20), (30, 5, 20, 10, 15), .9)
        self.assertEqual(terms["I_contribution_construction"], 4.5)
        self.assertAlmostEqual(sum(terms.values()), -28.)
        self.assertIsNone(contributions((0,)*5, (1,)*5, .9)["I_contribution_workers"])

    def test_growth_and_rolling_price_totals(self):
        p, labour, design, signals = fixture(90)
        runs = compare(innovations(42, 90, study=2), p, labour, design, signals)
        for arm in ("F", "B"):
            run = runs[arm]
            terms = explain(run, p, labour)
            rows = run.rows

            def total(prefix):
                return sum(v for k, v in terms.items() if k.startswith(prefix))

            def mean_change(field, lag=1):
                return fmean(100*log(getattr(rows[t], field)/getattr(rows[t-lag], field))
                             for t in range(72, 91))

            self.assertAlmostEqual(total("Y_log_"), mean_change("output"))
            self.assertAlmostEqual(total("gap_log_"), mean_change("consumption") - mean_change("output"))
            self.assertAlmostEqual(total("CPI_log_"), mean_change("price", 4))
            self.assertLess(abs(terms["CPI_log_cost_shock_rounding"]), 2.)
            before = sum(q.investment for q in rows[68:72])
            after = sum(q.investment for q in rows[76:80])
            self.assertAlmostEqual(total("I_contribution_"), 100*(after/before-1))

    def test_legacy_fixed_stock_price_forecast_uses_its_own_prior(self):
        from studies.fit.firms.model import compare as previous
        from studies.fit.growing.model import Parameters, Shock
        from studies.fit.labour.supply import path
        from studies.fit.labour.test_supply import fixture as data
        from studies.fit.network.test_model import example

        p = Parameters()
        supply = path(data(), p)
        fixed = previous((Shock(),)*90, p, supply, *example())["B"]
        terms = explain(fixed, p, supply)
        # No cost innovations. Only the small wage and quote rounding remains.
        self.assertAlmostEqual(fixed.rows[0].inflation_signal, -.02)
        self.assertLess(abs(terms["CPI_log_cost_shock_rounding"]), .002)
