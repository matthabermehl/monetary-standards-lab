from dataclasses import replace
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.model import Parameters, innovations
from studies.fit.labour.model import compare
from studies.fit.labour.supply import path, quarter
from studies.fit.labour.test_supply import fixture
from .replay import annual_growth, decomposition, evaluate, differences, scenarios


class ReplayTests(TestCase):
    def test_denominator_identity_and_decline_shares(self):
        data = {"total": {"a": 100, "b": 90}, "extraction": {"a": 30, "b": 16},
                "other": {"a": 70, "b": 74}}
        result = decomposition(data, {"a": 10, "b": 12}, "a", "b")
        self.assertEqual(result["extraction_fraction"], 1.4)
        self.assertAlmostEqual(result["investment_per_worker_pct"], -25.)
        self.assertAlmostEqual(sum(result["per_worker_pp"].values()), -25.)
        self.assertAlmostEqual(result["per_worker_pp"]["employment"], -100/6)

    def test_previous_year_level_and_four_quarter_sums(self):
        data = fixture()
        p = Parameters()
        labour = path(data, p)
        history = list(compare(innovations(63001, 90, study=2), p, labour)["F"].rows)
        for i in range(68, 91):
            history[i] = replace(history[i], investment=200 if i == 75 else 100)
        annual = annual_growth(history, labour, 2014, 2018)
        self.assertEqual(len(annual), 4)
        self.assertAlmostEqual(annual["I_2015"], 25.)
        self.assertAlmostEqual(annual["I_2016"], -20.)
        self.assertEqual(annual["I_2018"], 0.)

    def test_flat_oil_after_june_preserves_training_inputs(self):
        prices = {quarter(i): (50 if i > 69 else 100) for i in range(-4, 91)}
        values = dict(drift=.0005, technology_sd=.004, cost_sd=.005, demand_sd=.002)
        fits = {k: dict(parameters=values) for k in ("without_oil", "with_oil")}
        response = dict(exposure=.1, share=.2, omit_year={"a": .3, "b": .6})
        cases = scenarios(fixture(), prices, "uniform", fits, response)
        base = cases["with_oil"][1]
        flat = cases["flat_after_2014q2"][1]
        self.assertEqual(flat[:71], base[:71])
        self.assertNotEqual(flat[71], base[71])
        self.assertEqual(cases["oil_off"][1], flat)
        self.assertEqual(cases["common_prior"][:2], cases["with_oil"][:2])

    def test_incomplete_history_withholds_estimates_and_pairwise_differences(self):
        p = Parameters()
        labour = path(fixture(), p)
        tape = innovations(63001, 90, study=2)
        ok = compare(tape, p, labour)
        bad = {**ok, "F": replace(ok["F"], failure="fixture")}
        archive = StringIO()
        with patch("studies.fit.investment.replay.compare", side_effect=[ok, bad]):
            result, records = evaluate((p, labour, False), {11: tape, 12: tape}, {}, False, archive)
        self.assertIsNone(records)
        self.assertNotIn("F", result)
        self.assertIsNone(differences(records, records))
        self.assertEqual(json.loads(archive.getvalue().splitlines()[-1])["failures"], {"F": "fixture"})

    def test_paired_differences_use_world_ids(self):
        a = {1: {"x": 3.}, 2: {"x": 1.}}
        b = {2: {"x": 2.}, 1: {"x": 4.}}
        result = differences(a, b)
        self.assertEqual(result["x"]["mean"], -1)
        self.assertEqual(result["x"]["mcse"], 0.)
        with self.assertRaises(ValueError):
            differences(a, {2: {"x": 2.}, 3: {"x": 4.}})


class AccountingTests(TestCase):
    def test_efficiency_and_investment_share_contributions(self):
        from .accounting import contributions
        from types import SimpleNamespace
        from studies.fit.labour.supply import Labour
        supply = [Labour(1., 1., 0.)] * 91
        rows = [SimpleNamespace(capital=100, potential=100., investment=20., efficiency=1.)] * 91
        # Raise potential 10%, then change the investment share from 20% to 18%.
        supply[72] = replace(supply[72], growth=1.1 ** (4/3) - 1)
        for index in range(72, 76):
            rows[index] = SimpleNamespace(capital=100, potential=110., investment=19.8,
                                          efficiency=1.1 ** (4/3))
        terms = contributions(rows, supply, 2015, 0.)
        self.assertAlmostEqual(terms["supply"], 10)
        self.assertAlmostEqual(terms["share"], -11)
        self.assertAlmostEqual(sum(terms.values()), -1)
        self.assertAlmostEqual(terms["residual"], 0)
        # Flat potential per worker may still have offsetting factor changes.
        for index in range(72, 76):
            supply[index] = replace(supply[index], hours=1 / rows[index].efficiency)
            rows[index].potential = 100.
        terms = contributions(rows, supply, 2015, 0.)
        self.assertAlmostEqual(terms["hours"], -terms["supply"])
        self.assertAlmostEqual(sum(terms.values()), -1)
        rows[74].potential = 123.
        with self.assertRaises(ArithmeticError):
            contributions(rows, supply, 2015, 0.)
