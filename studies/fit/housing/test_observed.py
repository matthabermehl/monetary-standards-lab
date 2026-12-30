"""Verify split boundaries and the observation calculations without network access."""
from decimal import Decimal
import unittest

from studies.fit.housing import observed


class HousingObservationsTest(unittest.TestCase):
    def test_growth_uses_the_deflator_for_each_geography(self):
        first = {"home_price": 100, "rent_cpi": 125, "home_cpi": 80, "rent_deflator": 100}
        last = {"home_price": 120, "rent_cpi": 150, "home_cpi": 90, "rent_deflator": 150}
        comparison = observed._changes(first, last)
        self.assertAlmostEqual(comparison["nominal_home_price_growth"], 0.20)
        self.assertAlmostEqual(comparison["real_home_price_growth"], 1.2 / 1.125 - 1)
        self.assertAlmostEqual(comparison["nominal_rent_growth"], 0.20)
        self.assertAlmostEqual(comparison["real_rent_growth"], -0.20)

    def test_annual_normalized_date_cannot_admit_october_2019(self):
        september_cutoff = ("2018-01-01",)
        row = {"refPer": "2018-01-01", "refPerRaw": "2019-10-01", "value": Decimal("1.0"),
               "frequencyCode": 12, "scalarFactorCode": 0, "symbolCode": 0, "statusCode": 0,
               "securityLevelCode": 0, "releaseTime": "2019-12-01T08:30"}
        with self.assertRaisesRegex(ValueError, "reference period"):
            observed._points([row], september_cutoff, 12)

    def test_rejects_missing_duplicate_and_out_of_range_months(self):
        dates = ("2019-07-01", "2019-08-01", "2019-09-01")
        rows = [{"refPer": date, "refPerRaw": date, "value": value, "frequencyCode": 6,
                 "scalarFactorCode": 0, "symbolCode": 0, "statusCode": 0, "securityLevelCode": 0,
                 "releaseTime": "2019-11-14T08:30"}
                for date, value in zip(dates, (110, 130, 150))]
        self.assertEqual(observed._points(rows, dates, 6)[0], dict(zip(dates, (110, 130, 150))))
        for invalid in (rows[:-1], rows + [rows[0]],
                        rows + [rows[-1] | {"refPer": "2019-10-01", "refPerRaw": "2019-10-01"}]):
            with self.assertRaisesRegex(ValueError, "reference period"):
                observed._points(invalid, dates, 6)


if __name__ == "__main__":
    unittest.main()
