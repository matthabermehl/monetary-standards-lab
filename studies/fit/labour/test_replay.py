from dataclasses import replace
from io import StringIO
import json
from math import sqrt
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import Parameters, Shock, innovations
from .metrics import benchmarks, errors, matched_capital, series
from .model import compare
from .replay import FROZEN, evaluate, same_moments, settings, verify_control
from .supply import path, quarter
from .test_supply import fixture


class ReplayTests(TestCase):
    def test_same_period_or_smoothed_hours_are_diagnostics(self):
        data = fixture()
        data["employment"]["2015Q1"] *= 1.1
        p = Parameters()
        lag, now, smooth = (settings(case, p, data)[1]
                            for case in ("mfp", "current_hours", "smooth_hours"))
        self.assertEqual(lag[72].hours, 1.)
        self.assertAlmostEqual(now[72].hours, 1.1)
        self.assertEqual(now[73].hours, 1.)
        self.assertEqual(smooth[72].hours, 1.)
        self.assertAlmostEqual(smooth[73].hours, 1.1 ** .25)
        self.assertAlmostEqual(smooth[76].hours, 1.1 ** .25)
        self.assertEqual(smooth[77].hours, 1.)
        self.assertEqual(now[72].growth, lag[72].growth)

    def test_anchor_and_release_calendar(self):
        p = Parameters()
        labour = path(fixture(), p)[:6]
        shocks = (Shock(),) * 5
        group = compare(shocks, p, labour)
        common = compare(shocks, p, labour, common=True)
        self.assertEqual(common["F"], group["F"])
        self.assertNotEqual(common["B"], group["B"])
        for arm, run in group.items():
            prior = .02 if arm == "F" else -.02
            q = run.rows
            self.assertEqual(q[0].inflation_signal, prior)
            self.assertAlmostEqual(q[1].inflation_signal, prior)
            self.assertAlmostEqual(q[2].inflation_signal, q[1].price / q[0].price * (1+prior)**.75 - 1)
            self.assertAlmostEqual(q[5].inflation_signal, q[4].price / q[0].price - 1)

    def test_stock_flow_and_employment_denominators(self):
        data = fixture()
        data["employment"]["2018Q4"] = 120.
        data["investment"]["2018"] = 110.
        data["real_wage"]["2019Q3"] *= 1.07
        actual = benchmarks(*(data[k] for k in
                              ("real_wage", "productivity", "employment", "stock", "investment")))
        self.assertAlmostEqual(actual["real_hourly_pay"], 7/19)
        self.assertAlmostEqual(actual["stock_per_worker"], 25*(100/105-1))
        self.assertAlmostEqual(actual["investment_per_worker"], 25*(110/105-1))
        lagged = matched_capital(data)
        self.assertAlmostEqual(lagged["investment_per_worker"], 2.5)
        self.assertAlmostEqual(lagged["stock_per_worker"], 0)

    def test_error_of_mean_path_uses_dates(self):
        actual = series([0.]*19, [0.]*19, [0.]*19)
        p = series([-2., 2.]+[0.]*17, [0.]*19, [0.]*19)
        result = errors([p, actual], actual)
        self.assertEqual(result["C"]["bias"], 0)
        self.assertAlmostEqual(result["C_minus_Y"]["rmse"], sqrt(2/19))
        with self.assertRaises(ValueError):
            series([0.]*18, [0.]*19, [0.]*19)

    def test_withhold_entire_cell_if_a_path_fails(self):
        p = Parameters()
        labour = path(fixture(), p)
        tape = innovations(46001, 70)
        good = compare(tape, p, labour[:71])
        bad = {**good, "F": replace(good["F"], failure="synthetic failure")}
        archive = StringIO()
        with patch("studies.fit.labour.replay.compare", side_effect=[good, bad]):
            cell = evaluate("mfp", p, labour, {1: tape, 2: tape}, {}, True, archive)
        last = json.loads(archive.getvalue().splitlines()[-1])
        self.assertEqual(last, dict(scenario='mfp', world=2, failures={'F': 'synthetic failure'}))
        self.assertEqual(cell["failures"], [{"world": 2, "failures": {"F": "synthetic failure"}}])
        self.assertNotIn("F", cell)
        self.assertNotIn("B_minus_F", cell)
        self.assertIsNone(cell["fixed_twins_equal"])

    def test_failed_window_cannot_hide_control_regression_in_other_window(self):
        prior = json.loads(FROZEN.read_text())["specifications"]["uniform"]
        for window, other in (("training", "development"), ("development", "training")):
            values = (prior["replication"]["estimates"]["F"] if window == "training"
                      else prior["development"]["simulated"])
            control = {window: dict(F=values, failures=[]), other: dict(failures=["unfunded"])}
            verify_control(control, prior)
            control[window]["F"] = values | {"C_mean": {"mean": 99}}
            with self.assertRaisesRegex(ArithmeticError, window):
                verify_control(control, prior)

    def test_vintage_reconciliation(self):
        self.assertTrue(same_moments({"x": .1 + .2}, {"x": .3}))
        self.assertFalse(same_moments({"x": .300001}, {"x": .3}))
        self.assertFalse(same_moments({"z": .3}, {"x": .3}))

    def test_small_offline_replay(self):
        p = Parameters()
        labour = path(fixture(), p)
        tapes = {w: innovations(w, 90, study=2) for w in (47001, 47002)}
        actual = series([0.]*19, [0.]*19, [0.]*19)
        result = evaluate("mfp", p, labour, tapes, actual, False, None)
        self.assertFalse(result["failures"])
        self.assertAlmostEqual(result["F"]["Y_mean"]["mean"], result["dated_errors"]["Y"]["bias"])
        self.assertAlmostEqual(result["B_minus_F"]["C_mean"]["mean"],
                               result["B"]["C_mean"]["mean"] - result["F"]["C_mean"]["mean"])
