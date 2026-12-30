"""Independent calendar, scaling, lag and calibration boundary checks."""
from math import log
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.fit import KEYS as MOMENTS
from studies.fit.labour.supply import quarter
from studies.fit.network.allocation import KEYS
from studies.fit.network.model import Policy
from . import conditions, fit
from .test_model import fixture


class Inputs(TestCase):
    def test_annual_stocks_use_one_quarter_of_revenue(self):
        med = dict(cash_to_revenue=.05, borrowings_to_revenue=.25,
                   operating_margin=.07, interest_coverage=4.)
        row = dict(first="1999", last="2013", years=15, median=med)
        summary = dict.fromkeys(KEYS[:-1], row)
        summary["nonfinancial"] = dict(row, median=dict(med, cash_to_revenue=.08))
        result = conditions.profiles(dict(training_summary=summary))
        self.assertEqual(result[0], conditions.Balance(.2, 1., .07, 4.))
        self.assertEqual(result[-1].cash, .32)
        row["last"] = "2014"
        with self.assertRaises(ValueError):
            conditions.profiles(dict(training_summary=summary))

    def test_missing_ratios_raise_before_initialization_or_rescaling(self):
        med = dict(cash_to_revenue=.05, borrowings_to_revenue=.25,
                   operating_margin=.07, interest_coverage=4.)
        for field in med:
            with self.subTest(field=field):
                missing = {**med, field: None}
                row = dict(first="1999", last="2013", years=15, median=missing)
                with self.assertRaisesRegex(ValueError, f"training ratio {field} for extraction"):
                    conditions.profiles(dict(training_summary={"extraction": row}))
                with self.assertRaisesRegex(ValueError, "training ratio"):
                    conditions.Balance(*missing.values())

    def test_dated_external_conditions(self):
        policy = Policy((1,)*5, (1.,)*5, ((1,)*5,)*5, .5)
        prices = {quarter(i): 1. for i in range(-8, 90)}
        panel = {k: prices.copy() for k in ("cad_per_usd", "exports_real", "equipment_relative_price")}
        panel["export_share"] = dict.fromkeys(prices, .4)
        basis = conditions.external_basis(panel)
        self.assertEqual(basis, dict(export_growth=0., export_share=.4))

        def signals(**options):
            return conditions.signals(policy, prices, panel, basis, 90, **options)

        unchanged = signals()
        for values in panel.values():
            values[quarter(70)] = 2.
        self.assertEqual(conditions.external_basis(panel), basis)
        changed = signals()
        self.assertEqual(changed[:70], unchanged[:70])
        self.assertAlmostEqual(changed[70].impulse, 2**.125)
        self.assertAlmostEqual(changed[70].demand, 2**.1)
        self.assertAlmostEqual(changed[70].equipment_change, log(2.))
        self.assertEqual(signals(exports=False, fx=False, equipment=False), unchanged)

    def test_fiat_panels_do_not_prefetch_the_recheck(self):
        params = dict(drift=.001, technology_sd=.005, demand_sd=.002, cost_sd=.005)
        _, supply, policy, signals = fixture(67)
        self.assertEqual(fit.DRAWS.search, tuple(range(91001, 91033)))
        self.assertEqual(fit.DRAWS.replay, tuple(range(91033, 91065)))

        def calibration(structures, targets, candidate, draws, **kwargs):
            self.assertEqual(structures[0].parameters, fit.prior.BOUNDS)
            for seed in (*draws.search, draws.search[0]):
                self.assertEqual(candidate("uniform", params, seed), {})
            self.assertEqual(sim.call_count, 32)
            self.assertEqual(candidate("uniform", params, draws.replay[0]), {})
            return "report"

        pool = SimpleNamespace(map=map)
        with patch.object(fit.model, "simulate", return_value=SimpleNamespace(failure="loss")) as sim, \
             patch.object(fit, "calibrate", side_effect=calibration), \
             patch.object(fit.prior, "summarize", side_effect=lambda *a: a):
            _, _, paths, errors = fit.search("uniform", pool, dict.fromkeys(MOMENTS, 0),
                                             supply, policy, signals, .5)
        self.assertEqual(paths, 64)
        self.assertEqual([row["world"] for row in errors], list(range(91001, 91065)))
        self.assertTrue(all(c.args[0] == "F" for c in sim.call_args_list))
