from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

from studies.fit.growing.model import Parameters
from studies.fit.labour import supply
from studies.fit.labour.test_supply import fixture
from studies.fit.renewal import measurement


class MeasurementTests(TestCase):
    def test_relative_price_uses_67_quarter_changes(self):
        stamps = measurement.PERIODS
        ones = dict.fromkeys(stamps, Decimal(100))
        nominal = {"gdp": ones, "household_consumption": dict.fromkeys(stamps, Decimal(50)),
                   "fixed_investment": dict.fromkeys(stamps, Decimal(20)),
                   "government_consumption": dict.fromkeys(stamps, Decimal(25))}
        real = {"C": ones | {stamps[67]: Decimal(121)}, "Y": ones}
        result = measurement._conversion(nominal, real)
        self.assertEqual(result["growth_quarters"], 67)
        self.assertAlmostEqual(result["deflator_ratio_growth"], 1 / 1.21 - 1)
        self.assertAlmostEqual(result["conversion_growth"], 1.21 ** (2 / 67) - 1)
        result_later = measurement._conversion(nominal, {
            "C": real["C"] | {"2014-01-01": Decimal(1000)}, "Y": ones,
        })
        self.assertEqual(result, result_later)

    def test_lagged_paths_move_only_efficiency_one_year_earlier(self):
        p = replace(Parameters(), conversion_growth=0)
        data = fixture()
        data["mfp"]["2013"] = 104
        data["mfp"]["2018"] = 109
        data["employment"]["2014Q1"] = 105
        lead = measurement.path(data, p, lag=1)
        legacy = measurement.path(data, p)
        self.assertEqual(legacy, supply.path(data, p))
        self.assertEqual(lead[:68], legacy[:68])
        self.assertAlmostEqual(lead[68].growth, 1.04 ** (1 / 3) - 1)
        self.assertAlmostEqual(legacy[72].growth, lead[68].growth)
        self.assertAlmostEqual(lead[90].growth, 1.09 ** (1 / 3) - 1)
        self.assertEqual(legacy[90].growth, 0)
        self.assertEqual([(row.workers, row.hours) for row in lead],
                         [(row.workers, row.hours) for row in legacy])
        self.assertEqual(lead[68].hours, 1)
        self.assertAlmostEqual(lead[69].hours, 1.05)
        self.assertEqual(measurement.path(data, p, lag=1, horizon=67), lead[:68])
        data["mfp"]["2019"] = 900
        data["hours"]["2019Q3"] = 900
        self.assertEqual(measurement.path(data, p, lag=1), lead)
        with self.assertRaises(ValueError):
            measurement.path(data, p, lag=0)
