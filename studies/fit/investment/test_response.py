from dataclasses import replace
from math import exp, prod
from unittest import TestCase

from studies.fit.growing.model import Parameters, Shock, innovations
from studies.fit.labour.model import compare
from studies.fit.labour.supply import Labour, path, quarter
from studies.fit.labour.test_supply import fixture
from .response import estimate, adjust, signal


class ResponseTests(TestCase):
    def test_quarterly_price_step_has_four_delayed_impulses(self):
        prices = {quarter(i): (100 if i < 3 else 50) for i in range(-4, 10)}
        base = (Labour(1., 1., 0.),) * 11
        rows = adjust(base, prices, .2, .001)
        for i, row in enumerate(rows):
            self.assertAlmostEqual(row.growth, .001 if i else 0.)
            self.assertAlmostEqual(row.investment_factor, .5 ** .05 if 4 <= i <= 7 else 1.)
        self.assertAlmostEqual(prod(row.investment_factor for row in rows), .5 ** .2)
        self.assertEqual(adjust(base, prices, 0, 0), base)
        with self.assertRaises(ValueError):
            replace(rows[-1], investment_factor=-1.)

    def test_recover_training_response_and_exclude_later_inputs(self):
        prices = {quarter(i): exp(.0001*i*i) for i in range(-4, 68)}
        x = {str(y): 50 * exp(.75 * sum(signal(prices, (y-1997)*4+q) for q in range(4))/4
                               + .01*(y-1997)) for y in range(1997, 2014)}
        sector = {"extraction": x, "other": dict.fromkeys(x, 100.),
                  "total": {k: v+100 for k, v in x.items()}}
        fit = estimate(sector, prices)
        self.assertAlmostEqual(fit["slope"], .75)
        self.assertAlmostEqual(fit["intercept"], .01)
        self.assertAlmostEqual(fit["exposure"], .75 * sum(v/(v+100) for v in x.values())/17)
        self.assertEqual(len(fit["omit_year"]), 16)
        x["2014"] = 9e6
        prices["2014Q1"] = 1e6
        self.assertEqual(fit, estimate(sector, prices))
        with self.assertRaises(ValueError):
            estimate(sector, dict.fromkeys(prices, 1.))

    def test_training_path_before_later_data_and_shared_funding(self):
        data = fixture()
        p = Parameters()
        full = path(data, p)
        for s in data.values():
            for k in list(s):
                if k > "2014Q3":
                    del s[k]
        self.assertEqual(full[:71], path(data, p, horizon=70))
        cut = (full[0], replace(full[1], investment_factor=.80))
        reference = compare([Shock()], p, full[:2])
        changed = compare([Shock()], p, cut)
        for arm, run in changed.items():
            a, b = run.rows
            self.assertAlmostEqual(b.investment / reference[arm].rows[1].investment, .8, places=5)
            self.assertEqual(a.capital + b.investment, b.capital + b.wear)
            self.assertEqual(a.inventory + b.produced, b.public + b.purchases + b.investment + b.inventory)
            self.assertEqual(b.book.deposits - a.book.deposits, b.funding.draw - b.funding.retained)
        self.assertEqual(changed["B"], changed["K"])

    def test_identity_and_no_anticipation(self):
        p = Parameters()
        labour = path(fixture(), p)
        shocks = innovations(61005, 90)
        prices = {quarter(i): (1 if i < 50 else .56) for i in range(-4, 90)}
        base = compare(shocks, p, labour)
        self.assertEqual(base, compare(shocks, p, adjust(labour, prices, 0., 0.)))
        shifted = compare(shocks, p, adjust(labour, prices, .1, 0.))
        for arm in base:
            self.assertEqual(shifted[arm].rows[:51], base[arm].rows[:51])
            self.assertLess(shifted[arm].rows[51].investment, base[arm].rows[51].investment)
