from dataclasses import dataclass
from math import exp, sin
from types import SimpleNamespace as NS
from unittest import TestCase

from studies.fit.adaptive.conditions import Signal as ProjectSignal
from studies.fit.public import trade
from studies.fit.public.trade import Signal as BorderSignal

from . import foreign, foreign_data, foreign_replay


@dataclass(frozen=True)
class Policy:
    signals: tuple


@dataclass(frozen=True)
class Case:
    policy: Policy
    signals: tuple


def panel():
    series = {
        key: {q: 100*exp(.005*i + .02*sin(i*speed)) for i, q in enumerate(foreign.DATES)}
        for key, speed in zip(("GDPC1", "IMPGSC1", "Y033RA3Q086SBEA", "cad_per_usd", "gdp_index", "terms"),
                              (.137, .271, .391, .527, .097, .373), strict=True)
    }
    series["imports_ca"] = dict.fromkeys(foreign.DATES, 200.)
    series["imports_nominal_ca"] = {q: 200*(1+i/100) for i, q in enumerate(foreign.DATES)}
    for key, features, weights in (
        ("exports_ca", foreign.demand_features("components"), (1.5, .4, .2, .1)),
        ("investment_ca", foreign.INVESTMENT_DEMAND, (1., .7)),
    ):
        levels = dict.fromkeys(foreign.DATES, 100.)
        for t in range(6, len(foreign.DATES)):
            predicted = .01 + sum(beta*foreign.growth(series, name, t-lag, horizon)
                                  for beta, (name, lag, horizon) in zip(weights, features, strict=True))
            levels[foreign.DATES[t]] = levels[foreign.DATES[t-4]]*exp(predicted)
        series[key] = levels
    return series


class ForeignTests(TestCase):
    def test_training_coefficients_recover_and_ignore_later_outcomes(self):
        series = panel()
        features = foreign.demand_features("components")
        fitted = foreign.estimate(series, "exports_ca", features)
        self.assertAlmostEqual(fitted.intercept, .01)
        for actual, expected in zip(fitted.coefficients, (1.5, .4, .2, .1), strict=True):
            self.assertAlmostEqual(actual, expected)
        self.assertLess(foreign.score(series, "exports_ca", features)["rmse"], 1.e-10)
        self.assertGreater(foreign.score(series, "exports_ca", foreign.demand_features("gdp"))["rmse"], 0.1)
        for key in ("exports_ca", "GDPC1"):
            series[key] |= dict.fromkeys(foreign.DATES[68:], 1.e9)
        self.assertEqual(foreign.estimate(series, "exports_ca", features), fitted)

    def test_all_amended_signals_use_only_origin_information(self):
        given = Case(Policy((BorderSignal(1.5, 1.2, .9, 1.3),)*90), (ProjectSignal(.9, .8, .7, .6),)*90)
        original = panel()
        options = dict(specification="components", available_through=72, border_prices=True, investment_income=True)
        first = foreign.prepare(given, original, **options)
        amended = {key: series.copy() for key, series in original.items()}
        for key in amended:
            amended[key] |= dict.fromkeys(foreign.DATES[73:], 1.e8)
        self.assertEqual(foreign.prepare(given, amended, **options), first)
        self.assertEqual(first.policy.signals[74:], (first.policy.signals[73],)*16)
        self.assertEqual(first.signals[74:], (first.signals[73],)*16)
        self.assertNotEqual(first.signals[70], given.signals[70])
        self.assertEqual(first.signals[70].collateral, given.signals[70].collateral)
        self.assertEqual(first.signals[70].equipment_change, given.signals[70].equipment_change)
        self.assertEqual(first.policy.signals[70].fx, given.policy.signals[70].fx)
        self.assertEqual(first.policy.signals[70].oil, given.policy.signals[70].oil)
        self.assertAlmostEqual(first.policy.signals[70].import_prices,
                               foreign.usd_import_price(original, 69)/foreign.usd_import_price(original, 0))
        with self.assertRaisesRegex(ValueError, "input ceiling"):
            foreign.prepare(given, original, **dict(options, available_through=91))
        with self.assertRaisesRegex(ValueError, "input ceiling"):
            foreign.prepare(given, original, **dict(options, available_through=66))
        self.assertIs(foreign.prepare(given, original, specification="legacy"), given)

    def test_funded_export_ceiling_can_hide_different_foreign_demand(self):
        basis = trade.Basis(.34, .25, .32, 1.)
        funding = trade.State(500, 1.)
        posted = dict(budgets=(1200, 1000), quote=10, scale=1000, students=12, fixed_fx=True)
        first, second = (trade.prepare(basis, funding, BorderSignal(foreign_demand=signal), **posted)
                         for signal in (.9, 1.1))
        self.assertEqual(sum(first.exports), sum(second.exports))
        self.assertNotEqual(first.exports, second.exports)
        maximum = (first.opening_cash+sum(first.import_cost))//10
        self.assertEqual(sum(first.exports), maximum)
        ample = trade.State(10_000, 1.)
        low, high = (trade.prepare(basis, ample, BorderSignal(foreign_demand=signal), **posted)
                     for signal in (.9, 1.1))
        self.assertGreater(sum(high.exports), sum(low.exports))

    def test_import_price_and_purchasing_power_are_separate_from_volume(self):
        # Same exports and imports at both dates, 10% higher import prices.
        trade = NS(exports=(20,), imports=(15,), import_quote=10)
        run = NS(details=(NS(trade=trade), NS(trade=NS(exports=(20,), imports=(15,), import_quote=11))),
                 rows=(NS(quote=10), NS(quote=10)))
        nominal = NS(exports=200, imports=-150, output=1000)
        more_expensive = NS(exports=200, imports=-165, output=1000)
        volumes = (NS(nominal=nominal, price=1.),
                   NS(nominal=more_expensive, price=1., contribution=NS(inventory=0.)))
        actual = foreign_replay.trade_growth(run, volumes, 1)
        self.assertEqual(actual["exports"], 0)
        self.assertEqual(actual["imports"], 0)
        self.assertAlmostEqual(actual["terms_of_trade"], -100/11)
        self.assertAlmostEqual(actual["income_gain_proxy"], -1.5011353329181177)

    def test_reject_out_of_window_missing_and_wrong_expenditure_series(self):
        symbol = "IMPGSC1"
        header = f"observation_date,{symbol}\n"
        rows = [f"{stamp},123.12\n" for stamp in foreign_data.PERIODS]
        good = (header+"".join(rows)).encode()
        self.assertEqual(foreign_data._read_us(symbol, good)["1997Q1"], 123.12)
        for raw in (good+rows[0].encode(), (header+"".join(rows[:-1])).encode(),
                    good+b"2019-10-01,200.22\n", good.replace(b"IMPGSC1", b"GDPC1"),
                    good.replace(b"123.12", b"NaN", 1)):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                foreign_data._read_us(symbol, raw)
