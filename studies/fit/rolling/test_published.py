from dataclasses import replace
from types import SimpleNamespace
import unittest

from studies.fit.fiscal import issuers
from . import published as study
from .test_engine import Detail


class VintageTest(unittest.TestCase):
    def test_nowcast_and_future_are_invisible(self):
        history = {study.quarter(t): dict(C=t+5., PCPI=t+20., USCANPFX=.8)
                   for t in range(63, 72)}
        expected = study.observations(history, 71)
        self.assertEqual(set(expected), set(range(67, 72)))
        self.assertEqual(expected[71].prices, (87., 88., 89., 90., 91.))
        self.assertEqual(expected[71].personal_ratio, 76/75)
        self.assertEqual(expected[71].cad_per_usd, 1.25)
        history["2015Q1"] = history["2015Q2"] = None
        self.assertEqual(study.observations(history, 71), expected)
        del history["2014Q4"]
        with self.assertRaises(KeyError):
            study.observations(history, 71)

    def test_only_previous_signal_and_relative_prices_change(self):
        old = Detail(issuers.State())
        after = study.update(old, study.News((60., 65., 70., 80., 100.), 1.25, 1.), 1.)
        self.assertEqual(after.consumer_prices, (48., 52., 56., 64., 80.))
        self.assertEqual(sum(after.previous_orders), 16)
        self.assertEqual(replace(after, consumer_prices=old.consumer_prices,
                                 previous_orders=old.previous_orders), old)

    def test_real_growth_already_includes_conversion(self):
        old = Detail(issuers.State(), orders=(5000, 5020))
        after = study.update(old, study.News((1.,)*5, 1.002, .8), 1.0031)
        self.assertEqual(sum(after.previous_orders), 10031)
        self.assertAlmostEqual(sum(old.orders)*1.0031/sum(after.previous_orders), 1.002)

    def test_reject_extended_training_file(self):
        with self.assertRaisesRegex(ValueError, "training-only"):
            study.prepare(SimpleNamespace(signals=(None,)*90), {}, 71)

    def test_incomplete_forecast_cannot_win_by_omitting_quarters(self):
        rows = [dict(origin="2014Q4", horizon=1, target="2015Q1", law="uniform",
                     case="published", world=1, value=dict(C=1., Y=.5, gap=.5, CPI=2.), failure=None)]
        rows.append(rows[0] | dict(world=2, value=None, failure=dict(reason="no funding")))
        record, = study.engine.summarize(rows, (1, 2))
        self.assertIsNone(record["means"])
        self.assertEqual(record["failures"], {"no funding": 1})
