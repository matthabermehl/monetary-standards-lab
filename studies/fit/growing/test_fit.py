"""Regression checks for dated measurement and selection in the shared model."""
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.canada.panel import DATES, periods, quarter
from .fit import DRAWS, KEYS, choose, measures, observed
from .model import Parameters, innovations, simulate
from .replay import WORLDS, bridge, check, paired, summaries


class FitTests(TestCase):
    def test_quarterly_volumes_and_four_quarter_prices(self):
        dates = [quarter(day) for day in periods(count=71)]
        rows = [(key, label, DATES[0], growth)
                for key, growth in (("C", 1), ("Y", -1)) for label in dates[1:]]
        rows.append(("C", dates[1], DATES[1], -100))
        prices = {key: 2 ** (i / 4) for i, key in enumerate(dates)}
        data = observed(rows, prices)
        self.assertAlmostEqual(data["inflation_4q_mean"], 100.)
        self.assertEqual(data["C_minus_Y_mean"], 2)
        self.assertEqual(data["opposite_sign_frequency"], 1)
        self.assertIsNone(data["C_Y_correlation"])
        for label in ("1997-Q1", "2014-Q3"):
            with self.assertRaisesRegex(ValueError, "CPI"):
                observed(rows, {k: v for k, v in prices.items() if k != label})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            observed(rows + rows[:1], prices)

    def test_relative_prices_use_shares_and_real_growth(self):
        shares = {"opening": {"household_consumption": .6, "residual": .1},
                  "closing": {"household_consumption": .55}, "mean": {"household_consumption": .5}}
        values = bridge({"C": [10.], "Y": [0.]}, shares)
        self.assertAlmostEqual(values["deflator_ratio_growth"], -1 / 6)
        self.assertAlmostEqual(values["implied_conversion_growth"], .44)
        self.assertAlmostEqual(values["domestic_opening"]["household_consumption"], 2 / 3)

    def test_simulation_estimator_and_fixed_holdout(self):
        self.assertFalse(set(DRAWS.search + DRAWS.replay) & set(WORLDS))
        for law in ("uniform", "downturn"):
            rows = simulate("F", innovations(43900, 70, law=law)).rows
            full, reduced = measures(rows), measures(rows, False)
            self.assertEqual(set(reduced), set(KEYS))
            for k in KEYS:
                self.assertAlmostEqual(full[k], reduced[k])
            test = paired(law, Parameters(), full, range(43901, 43904))
            self.assertEqual(test["failures"], [])
            self.assertEqual(test["estimates"]["B"]["base_multiple"]["mean"], 1.)

    def test_selection_uses_search_loss_and_requires_both(self):
        def candidate(loss, replay, passes):
            return SimpleNamespace(search=SimpleNamespace(admissible=True, domain_equal=loss),
                                   replay=SimpleNamespace(admissible=passes, domain_equal=replay))

        best, other = candidate(.1, .3, True), candidate(.2, .1, True)
        self.assertIs(choose([other, best, candidate(.01, .01, False)]), best)
        self.assertIsNone(choose([candidate(0., 0., False)]))

    def test_replay_limits_apply_to_each_statistic(self):
        data = dict.fromkeys(KEYS, 0.)
        averages = summaries([data, data | {"Y_mean": .3, "C_mean": .5}])
        checks = check(data, averages, 2)
        self.assertFalse(checks["Y_mean"]["passes"])  # mean within tolerance, MC error too large
        self.assertFalse(checks["C_mean"]["passes"])
        self.assertTrue(checks["inflation_4q_sd"]["passes"])
        self.assertFalse(check(data, averages, 3)["Y_sd"]["passes"])

    def test_monetary_assumption_and_term_structure_are_separate(self):
        tape = innovations(43900, 70)
        baseline = Parameters()
        rival = replace(baseline, scarcity_response=0)
        for regime in ("F", "B"):
            high, low = [simulate(regime, tape, p) for p in (baseline, rival)]
            self.assertEqual(high.rows[0], low.rows[0])
            self.assertEqual(high.rows[1], low.rows[1])
            if regime == "B":
                self.assertNotEqual(high.rows[2].quote, low.rows[2].quote)
