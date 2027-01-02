"""Synthetic tests of the supplementary 2014 issue panel."""
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from studies.fit.cpi.archive import Quarter
from studies.fit.rolling.targets import MEMBERS, quarter
from . import accounts, early


def example():
    volumes = {q: [{k: Decimal(q) for k in accounts.REAL} for _ in range(q)]
               for q in range(68, 72)}
    cpi = {q: {quarter(i): Quarter(Fraction(q), date(2014, 2, 21)) for i in range(q)}
           for q in range(68, 72)}
    return volumes, cpi


class EarlyTest(TestCase):
    def test_first_release_and_issue_information_are_disjoint(self):
        volumes, cpi = example()
        outcomes = {v: [{k: Decimal(100) for k in MEMBERS} for _ in range(v + 1)]
                    for v in range(72, 76)}
        outcomes[72][68]["Y"] = Decimal(80)
        outcomes[72][72]["Y"] = Decimal(78)
        outcomes[72][72]["C"] = Decimal(104)
        outcomes[75][72]["Y"] = Decimal(85)
        prices = {quarter(i): Quarter(Fraction(101 if i == 72 else 100), date(2015, 5, 1))
                  for i in range(68, 76)}
        with patch.object(early, "_volumes", return_value=volumes), \
                patch.object(early, "_prices", return_value=cpi), \
                patch.object(accounts, "_volumes", return_value=outcomes), \
                patch.object(accounts, "_prices", return_value=prices):
            histories, actuals = early.load(Path(__file__).resolve().parents[4] / "unused", None, None)
        self.assertEqual(list(histories), ["2014Q1", "2014Q2", "2014Q3", "2014Q4"])
        self.assertEqual(actuals.keys(), histories.keys())
        for q in range(68, 72):
            history = histories[quarter(q)]
            self.assertEqual(list(history), [quarter(i) for i in range(q)])
            self.assertEqual(history["1997Q1"], dict.fromkeys((*accounts.REAL, "CPI"), q))
        first = actuals["2014Q1"]
        self.assertEqual([first[k] for k in ("Y", "C", "gap", "CPI")], [-2.5, 4, 6.5, 1])
        self.assertEqual(actuals["2014Q4"]["Y"], 0)

    def test_late_cpi_is_rejected(self):
        volumes, cpi = example()
        cpi[68]["2013Q4"] = Quarter(Fraction(100), date(2014, 4, 1))
        with self.assertRaisesRegex(ValueError, "CPI"):
            early._history(68, volumes[68], cpi[68])

    def test_archive_members_and_cutoffs(self):
        self.assertEqual(early._spec(68, "Y").members, (1, 1, 1, 30, 6))
        self.assertEqual(early._spec(71, "B").labels[-1], "November 28, 2014")
        ids = {(q, k): i for i, (q, k) in enumerate(
            (q, k) for q in range(68, 72) for k in accounts.REAL)}
        for (url, _), last in zip(early._requests(ids).values(),
                                  ("2013-10-01", "2014-01-01", "2014-04-01", "2014-07-01"),
                                  strict=True):
            self.assertTrue(url.endswith("startRefPeriod=1997-01-01&endReferencePeriod=" + last))

    def test_cpi_release_identity_and_partial_quarter(self):
        table = """The Consumer Price Index – January 2014
Table 5
The Consumer Price Index for Canada, all-items CPI, not seasonally adjusted, historical data
Jan. Feb. Mar. Apr. May June July Aug. Sept. Oct. Nov. Dec. Annual
2002=100
Indexes (v41690973)
"""
        table += "".join(f"{year}" + " 97.1" * 13 + "\n" for year in range(1995, 2014))
        table += "2014 120.0" + " .." * 12 + "\nPercentage change from the corresponding month"
        day = date(2014, 2, 21)
        prices = early._table(table, 1, day)
        self.assertEqual(len(prices), 68)
        self.assertEqual(prices["2013Q4"], Quarter(Fraction(971, 10), day))
        self.assertNotIn("2014Q1", prices)
        for defect in (table.replace("January", "June"), table.replace("2002=100", "2012=100"),
                       table.replace("120.0 ..", "120.0 121.0")):
            with self.assertRaisesRegex(ValueError, "2014 CPI"):
                early._table(defect, 1, day)
