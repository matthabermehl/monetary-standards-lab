"""Check demographic timing and bounded source validation."""
from datetime import date
from unittest import TestCase

from evidence.ingest.metadata import coordinate

from . import demography


class DemographyTest(TestCase):
    def test_reference_periods_and_completed_school_years(self):
        levels = {
            "total": {stamp: 30_000_000 + i for i, stamp in enumerate(demography.QUARTERS)},
            "immigrants": {stamp: 50_000 + i for i, stamp in enumerate(demography.QUARTERS)},
            "temporary_change": dict.fromkeys(demography.QUARTERS, -100),
            "births": dict.fromkeys(demography.QUARTERS, 80_000),
            "deaths": dict.fromkeys(demography.QUARTERS, 60_000),
        }
        students = {y: 30_000 + 3 * (y - 1995) for y in range(1995, 2019)}
        tuition = {y: 8_000 + y - 1995 for y in range(1995, 2019)}
        observations = demography._quarterly(levels, students, tuition)
        self.assertEqual(len(observations), 91)
        first, before, after = observations[:3]
        self.assertEqual((first.quarter, first.total, first.immigrants, first.temporary_change,
                          first.natural, first.students, first.tuition),
                         ("1997Q1", 30_000_000, 50_000, -100, 20_000, 30_000, 8_000))
        self.assertEqual((before.student_school_year, before.students, before.tuition),
                         ("1995/96", 30_000, 8_000))
        self.assertEqual((after.student_school_year, after.students, after.tuition),
                         ("1996/97", 30_003, 8_001))
        self.assertEqual((observations[-2].student_school_year, observations[-1].quarter,
                          observations[-1].student_school_year, observations[-1].students),
                         ("2017/18", "2019Q3", "2018/19", 30_069))
        self.assertEqual(len(set(observations)), 91)

    def test_signed_flows_and_reference_window(self):
        spec = demography.SERIES["temporary_change"]
        row = {"refPer": "1997-01-01", "refPerRaw": "1997-03-01", "frequencyCode": 9,
               "scalarFactorCode": 0, "decimals": 0, "statusCode": 0, "symbolCode": 0,
               "securityLevelCode": 0, "value": -123, "releaseTime": "1997-06-30T08:30"}
        series = {"productId": spec.table, "vectorId": spec.vector,
                  "coordinate": coordinate(spec.members), "vectorDataPoint": [row]}
        periods = ("1997-01-01",)
        self.assertEqual(demography._values(spec, series, periods, signed=True), {periods[0]: -123})
        with self.assertRaisesRegex(ValueError, "invalid count or tuition"):
            demography._values(spec, series, periods)
        for change, error in (
            ({"refPer": "2019-10-01", "refPerRaw": "2019-12-01"}, "reference period"),
            ({"refPerRaw": "1997-04-01"}, "reference period"),
            ({"statusCode": 1}, "status or precision"),
            ({"value": 0.2}, "invalid count or tuition"),
            ({"releaseTime": "1996-12-31T08:30"}, "release chronology"),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, error):
                demography._values(spec, series | {"vectorDataPoint": [row | change]}, periods,
                                    signed=True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            demography._values(spec, series | {"vectorDataPoint": [row, row]}, periods, signed=True)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            demography._values(spec, series | {"vectorDataPoint": []}, periods, signed=True)

    def test_request_cutoffs(self):
        quarterly_url, _ = demography.REQUESTS["quarters"]
        annual_url, _ = demography.REQUESTS["school_years"]
        self.assertTrue(quarterly_url.endswith("endReferencePeriod=2019-09-30"))
        self.assertTrue(annual_url.endswith("endReferencePeriod=2018-12-31"))
        self.assertEqual(date.fromisoformat(demography.QUARTERS[-1]), date(2019, 7, 1))
