"""Synthetic pipeline checks; no historical data or model implementation required."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch

from studies.fit.canada.panel import periods, quarter
from studies.fit.growing.fit import KEYS as MOMENTS
from studies.fit.network.allocation import KEYS
from . import fit, replay


def history(failure=None):
    rows = tuple(NS(consumption=100 * 1.003**i, output=100 * 1.004**i,
                    price=100 * 1.005**i, investment=10, book=NS(equity=20),
                    funding=NS(bank_shortfall=(0,)*5, collateral_shortfall=(0,)*5))
                 for i in range(91))
    fields = ("investment", "capital", "sales", "shipments", "proposed", "expired", "cancelled",
              "backlog", "receipts", "payroll", "defaults", "losses", "active", "denied", "unfilled",
              "deferred", "released", "limited")
    states = tuple(NS(**{k: tuple((j+1) if k != "defaults" else 0 for j in range(len(KEYS)))
                              for k in fields}, spread=.025) for _ in rows)
    return NS(rows=rows, states=states, failure=failure)


class FitTests(TestCase):
    def test_cutoff_and_disjoint_addressing(self):
        growth = {"C": list(range(70)), "Y": list(range(1, 71))}
        prices = {quarter(k): 100+i for i, k in enumerate(periods(count=71))}
        observed = fit.pre_event(growth, prices)
        growth["C"][67:] = [1e6]*3
        del prices[quarter(periods(count=71)[68])]
        self.assertEqual(fit.pre_event(growth, prices), observed)
        self.assertEqual(observed["C_mean"], 33.)
        self.assertEqual(fit.END, 67)
        self.assertEqual(fit.DRAWS.search, tuple(range(81001, 81033)))
        self.assertEqual(fit.DRAWS.replay, tuple(range(81033, 81065)))
        groups = [set(fit.DRAWS.search), set(fit.DRAWS.replay),
                  set(replay.TRAINING_WORLDS), set(replay.DEVELOPMENT_WORLDS)]
        for i, a in enumerate(groups):
            for b in groups[i+1:]:
                self.assertFalse(a & b)

    def test_input_basis_reuses_network_but_replaces_draws(self):
        original = dict(training={"C_mean": 1}, draws={"search": [1]})
        with patch.object(fit.network_fit, "inputs", return_value=(1, 2, 3, 4, original)):
            *data, basis = fit.inputs(None, None, None, None, None)
        self.assertEqual(data, [1, 2, 3, 4])
        self.assertEqual(basis["training"], original["training"])
        self.assertEqual(original["draws"], {"search": [1]})
        self.assertEqual(basis["draws"]["search"], fit.DRAWS.search)

    def test_search_uses_only_fiat_and_preserves_failure(self):
        import sys
        from studies.fit.labour.supply import quarter as supply_quarter
        result = history("invariant")
        simulator = NS(simulate=lambda *args: result)
        params = dict(drift=.001, technology_sd=.005, demand_sd=.002, cost_sd=.005)
        def calibration(structures, targets, candidate, draws, **kwargs):
            self.assertEqual(structures[0].parameters, fit.prior.BOUNDS)
            self.assertEqual(draws, fit.DRAWS)
            self.assertEqual(candidate("uniform", params, 81001), {})
            self.assertEqual(candidate("uniform", params, 81001), {})
            return "report"
        with patch.dict(sys.modules, {"studies.fit.firms.model": simulator}), \
             patch.object(fit.network_model, "prepare", return_value=()), \
             patch.object(fit.response, "adjust", return_value=()), \
             patch.object(fit, "calibrate", side_effect=calibration), \
             patch.object(fit.prior, "summarize", side_effect=lambda *a: a):
            report, slope, paths, failures = fit.search(("uniform", "firms", dict.fromkeys(MOMENTS, 0), (None,)*68,
                                                         {supply_quarter(66): 1}, NS(slope=.4), 0))
        self.assertEqual(paths, 1)
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["world"], 81001)
        self.assertEqual(failures[0]["reason"], "invariant")


class ReplayTests(TestCase):
    def test_failed_arm_blocks_inference_preserves_other_arm_records(self):
        good, bad = history(), history("cash invariant")
        case = NS(run=lambda tape: dict(F=good, B=bad, K=good), labour=(), engine="firms")
        cell, records, log = replay.evaluate(case, {83001: ()}, {}, True)
        self.assertIsNone(records)
        self.assertFalse(cell["inference_available"])
        self.assertNotIn("F", cell)
        self.assertEqual(cell["failures"][0]["failures"], {"B": "cash invariant"})
        self.assertEqual([r["arm"] for r in log if "arm" in r], ["F", "K"])

    def test_all_arms_training_residuals_and_empirical_uncertainty(self):
        good = history()
        good.rows = good.rows[:68]
        observed = fit.measures(good.rows, detail=False)
        case = NS(run=lambda tape: dict.fromkeys(replay.ARMS, good), labour=(), engine="firms")
        cell, records, log = replay.evaluate(case, {82001: (), 82002: ()}, observed, True)
        self.assertTrue(cell["fixed_twins_equal"])
        self.assertEqual(set(cell["residuals"]["F"]), set(MOMENTS))
        self.assertTrue(all(v == 0 for v in cell["residuals"]["F"].values()))
        self.assertEqual(cell["K"]["C_mean"]["n"], 2)
        self.assertEqual(cell["K_minus_F"]["C_mean"]["mean"], 0)
        self.assertIn("p05", cell["F"]["C_mean"])

    def test_changed_fixed_label_is_detected(self):
        good, other = history(), history()
        other.rows = other.rows[:-1]
        case = NS(run=lambda tape: dict(F=good, B=good, K=other), labour=(), engine="firms")
        with self.assertRaisesRegex(ArithmeticError, "label"):
            replay.evaluate(case, {83001: ()}, {}, True)

    def test_sector_flows_are_summed_not_averaged(self):
        good = history()
        data = replay.development(good, (NS(workers=2),)*91)
        self.assertEqual(data["payroll"], 8*sum(range(1, len(KEYS)+1)))
        self.assertEqual(data["extraction_receipts"], 8)
        self.assertEqual(data["spread_mean"], .025)
        self.assertEqual(data["I_2014_16"], 0)
        self.assertEqual(data["extraction_2014_16"], 0)
        good.states = good.states[:-1]
        with self.assertRaisesRegex(ValueError, "calendars"):
            replay.development(good, (NS(workers=2),)*91)

    def test_credit_denials_are_distinct_from_lack_of_cash(self):
        good = history()
        for state in good.states:
            state.limited = (10,)*5
            state.denied = (1,)*5
        data = replay.development(good, (NS(workers=2),)*91)
        self.assertEqual(data["denied"], 400)
        self.assertEqual(data["cash_shortfall"], 40)

    def test_zero_base_is_reason_coded_and_paired_counts_remain_visible(self):
        good = history()
        for row in good.rows[68:72]:
            row.investment = 0
        for state in good.states[68:72]:
            state.investment = (0,)*len(KEYS)
        data = replay.development(good, (NS(workers=2),)*91)
        self.assertIsNone(data["I_2014_16"])
        self.assertIsNone(data["extraction_2014_16"])
        a = {1: {"I": None}, 2: {"I": 2}}
        b = {1: {"I": 1}, 2: {"I": 1}}
        cell = replay.differences(a, b)["I"]
        self.assertEqual(cell["n"], 1)
        self.assertEqual(cell["mean"], 1)

    def test_structure_comparison_uses_intersection_and_same_worlds(self):
        a = {arm: {1: {"C_mean": 3, "payroll": 8}} for arm in replay.ARMS}
        b = {arm: {1: {"C_mean": 1, "other": 8}} for arm in replay.ARMS}
        self.assertEqual(replay.contrast(a, b)["F"]["C_mean"]["mean"], 2)
        self.assertIsNone(replay.contrast(a, None))
        b["F"] = {2: {"C_mean": 1}}
        with self.assertRaisesRegex(ValueError, "matched"):
            replay.contrast(a, b)
