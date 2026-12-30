"""Independent checks of scope, units, timing and the opening denominator."""
from pathlib import Path
from statistics import stdev
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import innovations
from studies.fit.labour.supply import quarter
from . import assets, diagnostics, model
from .test_model import setup


class Diagnostics(TestCase):
    def test_per_worker_scopes_and_calendar(self):
        employment = {quarter(t): 10 + t - 68 for t in range(67, 88)}
        broad = {quarter(t): 100 + (t >= 76)*20 for t in range(68, 88)}
        panel = dict(broad=broad, residential=dict.fromkeys(broad, 40))
        annual = {str(y): 20 if y == 2014 else 10 for y in range(2014, 2019)}
        with patch.object(assets, "load_development", return_value=panel):
            result = diagnostics.observed(dict(employment=employment, investment=annual), Path("."))
        self.assertAlmostEqual(result["I_2014_16"], 100*(1.2*11.5/19.5-1))
        self.assertAlmostEqual(result["lagged_broad_2014_16"], 100*(1.2*10.5/18.5-1))
        self.assertAlmostEqual(result["asset_residential_2014_16"], 100*(11.5/19.5-1))
        self.assertAlmostEqual(result["old_nonresidential_2014_16"], 100*(.5*11.5/19.5-1))

    def test_deviations_include_the_first_transition_and_stop_after_67(self):
        rates = [-10, 5, 0, -3] + [0, 1, 2]*21
        levels = [100.]
        for rate in rates + [500]*23:
            levels.append(levels[-1]*(1+rate/100))
        rows = [SimpleNamespace(output=v, short_production=24) for v in levels]
        stats = diagnostics.opening(rows)
        center = sum(rates)/67
        self.assertEqual(stats, diagnostics.opening(rows[:68]))
        self.assertAlmostEqual(stats["opening_growth"], -10)
        self.assertEqual(stats["opening_payroll_shortfall"], 24)
        self.assertAlmostEqual(stats["remaining_gdp_sd"], stdev(rates[4:]))
        self.assertAlmostEqual(stats["first_four_share"],
                               sum((x-center)**2 for x in rates[:4])/(66*stdev(rates)**2))

    def test_imputation_partitions_installed_capital_and_claims_reconcile(self):
        for n in (67, 90):
            args = setup(n)
            case = SimpleNamespace(engine="continuity", policy=args[2])
            run = model.simulate("F", innovations(2, n), *args)
            self.assertIsNone(run.failure)
            stats = diagnostics.extra(run, case)
            self.assertEqual(stats["trade_claims"], stats["trade_collections"] + stats["trade_writeoffs"])
            if n == 67:
                self.assertFalse(any(key.startswith("imputed_") for key in stats))
                continue
            for year, first in ((2014, 68), (2016, 76)):
                lots = sum(q.investment for q in run.rows[first:first+4])
                self.assertGreater(lots, 0)
                self.assertAlmostEqual(lots, sum(stats[f"imputed_{k}_lots_{year}"]
                                                  for k in assets.COMPONENTS))
