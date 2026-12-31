"""Independent scale and date checks for the household tax proxy."""
from decimal import Decimal
from unittest import TestCase
from urllib.parse import parse_qs, urlparse

from . import payroll


class PayrollTest(TestCase):
    def test_queries_end_with_training(self):
        query = parse_qs(urlparse(payroll.requests()["observations"][0]).query)
        self.assertEqual(query["startRefPeriod"], ["1997-01-01"])
        self.assertEqual(query["endReferencePeriod"], ["2013-10-01"])
        self.assertEqual(query["vectorIds"], ["62425531,62425575,62425708,62425536"])

    def test_annual_ratios_use_matched_annual_and_quarterly_units(self):
        panel = {key: dict.fromkeys(payroll.PERIODS, Decimal(amount))
                 for key, amount in zip(payroll.SERIES, (15, 9, 6, 5), strict=True)}
        gov = dict(economy_compensation=dict.fromkeys(payroll.YEARS, 400),
                   business_compensation=dict.fromkeys(payroll.YEARS, 250),
                   gdp_real=dict.fromkeys(payroll.PERIODS, Decimal(250)))
        for period in ("1998-Q1", "1998-Q2", "1998-Q3", "1998-Q4"):
            gov["gdp_real"][period] = Decimal(255)
        cases = payroll.summary(panel, gov)
        self.assertEqual(cases["1997"], dict(
            household_income_tax_pct_compensation=15,
            social_pct_compensation=5, combined_pct_compensation=20,
            combined_pct_business_compensation_mismatched=32,
            federal_pct_federal_plus_provincial=60,
            real_gdp_growth_pct=None,
        ))
        self.assertEqual(cases["1998"]["real_gdp_growth_pct"], 2)
        panel["income_tax"]["2014-Q1"] = Decimal(100)
        with self.assertRaisesRegex(ValueError, "only 1997–2013"):
            payroll.summary(panel, gov)
