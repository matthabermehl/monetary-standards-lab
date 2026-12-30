from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import innovations, Parameters
from studies.fit.labour.supply import path
from studies.fit.labour.test_supply import fixture
from . import model, replay
from .test_model import example


class ReplayTests(TestCase):
    def setUp(self):
        self.p = Parameters()
        self.supply = path(fixture(), self.p)
        self.policy, self.oil = example()
        self.case = replay.Case(self.p, self.supply, self.policy, self.oil)
        self.tape = innovations(73001, 90, study=2)

    def test_sector_growth_distinct_from_worker_ratio(self):
        run = model.simulate("F", self.tape, self.p, self.supply, self.policy, self.oil)
        labour = tuple(replace(t, workers=2.) if i >= 72 else t for i,t in enumerate(self.supply))
        stats = replay.development(run, labour)
        def flow(year, sector=None):
            a = 4 * (year-1997)
            if sector is None:
                return sum(row.investment for row in run.rows[a:a+4])
            return sum(s.investment[sector] for s in run.states[a:a+4])
        self.assertAlmostEqual(stats["I_2015"], 100*(flow(2015)/flow(2014)/2-1))
        self.assertAlmostEqual(stats["extraction_2015"], 100*(flow(2015,0)/flow(2014,0)-1))
        self.assertAlmostEqual(stats["extraction_share_2014"], 100*flow(2014,0)/flow(2014))
        self.assertAlmostEqual(stats["backlog_change"], stats["deferred"] - stats["released"])

    def test_failure_withholds_full_cell(self):
        good = self.case.run(self.tape)
        bad = {**good, "B": replace(good["B"], failure="test")}
        with patch.object(replay.Case, "run", side_effect=[good, bad]):
            summary, records, log = replay.evaluate(self.case, {1:self.tape, 2:self.tape}, {}, None)
        self.assertIsNone(records)
        self.assertNotIn("F", summary)
        self.assertEqual(log[-1]["failures"], {"B":"test"})
        self.assertIsNone(replay.contrast(None, {}))

    def test_same_macro_parameters_and_early_cutoff(self):
        values = {"drift":.002,"demand_sd":.0015,"cost_sd":.005,"technology_sd":.002}
        selected = {name:dict(parameters=values) for name in ("aggregate","network")}
        prices = {replay.quarter(i): 100 if i < 70 else 20 for i in range(-8,91)}
        configs = replay.cases(fixture(), prices, self.policy, selected, .1)
        self.assertEqual(configs["network"].p,configs["same_parameters"].p)
        self.assertEqual(configs["network"].oil[:70],configs["flat"].oil[:70])
        self.assertNotEqual(configs["network"].oil[70],configs["flat"].oil[70])
        self.assertEqual(configs["network"].run(self.tape)["F"],configs["common_prior"].run(self.tape)["F"])
        self.assertTrue(all(x.impulse == 1 and x.collateral == 1 for x in configs["no_oil"].oil))

    def test_temporary_changes_preserve_starting_state(self):
        base = self.case.run(self.tape)
        for experiment in ("pause_releases", "exclude_releases", "episode_credit_off"):
            test = replace(self.case, experiment=experiment).run(self.tape)
            for arm, run in test.items():
                self.assertEqual(run.rows[:72], base[arm].rows[:72])
                self.assertEqual(run.states[:72], base[arm].states[:72])
                if experiment == "pause_releases":
                    self.assertFalse(any(sum(s.released) for s in run.states[72:80]))
                if experiment == "episode_credit_off":
                    self.assertFalse(any(sum(s.denied) for s in run.states[72:80]))
                if experiment == "exclude_releases":
                    self.assertEqual(run.states[72], base[arm].states[72])
        with self.assertRaises(ValueError):
            replace(self.case, experiment="unknown").run(self.tape)

    def test_no_applications_and_zero_investment_have_distinct_meanings(self):
        run = self.case.run(self.tape)["F"]
        states, rows = list(run.states), list(run.rows)
        # A synthetic reporting fixture postpones all plans without releasing any.
        for i in range(72,80):
            queue = tuple(a+b for a,b in zip(states[i-1].backlog, states[i].proposed))
            states[i] = replace(states[i], backlog=queue, deferred=states[i].proposed,
                                denied=model.ZERO, released=model.ZERO, investment=model.ZERO)
            rows[i] = replace(rows[i], investment=0)
        stats = replay.development(replace(run, states=tuple(states), rows=tuple(rows)), self.supply)
        self.assertEqual(stats["I_2015"], -100.)
        self.assertIsNone(stats["I_2016"])
        self.assertIsNone(stats["extraction_2017"])
        self.assertEqual(stats["denial_frequency"], 0.)
        self.assertIsNone(stats["denial_pct"])
        # A single release is an application even with no new plans.
        self.assertEqual(replay.denial_rate(0, -1, 1), 100.)
        self.assertIsNone(replay.denial_rate(10, 10, 0))
        with self.assertRaises(ValueError):
            replay.denial_rate(10, 10, 1)
