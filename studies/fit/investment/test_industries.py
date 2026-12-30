"""Offline tests for the Canadian investment industry partition."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.fit.investment import industries
from studies.fit.investment.test_sectors import success
from studies.fit.labour import wds


def responses():
    industry = [{"memberId": spec.members[2], "memberNameEn": spec.labels[2],
                 "parentMemberId": None if key == "total" else 1}
                for key, spec in industries.SERIES.items()]
    groups = [[{"memberId": 1, "memberNameEn": "Canada"}],
              [{"memberId": 2, "memberNameEn": "2017 constant prices"}],
              industry,
              [{"memberId": 1, "memberNameEn": "Investment"}],
              [{"memberId": 1, "memberNameEn": "Total non-residential"}]]
    cube = [success(productId=str(industries.TABLE), frequencyCode=12,
                    releaseTime="2026-11-17T08:30",
                    dimension=[dict(dimensionPositionId=i, member=members)
                               for i, members in enumerate(groups, 1)])]
    vectors, levels = [], []
    for key, spec in industries.SERIES.items():
        identity = dict(productId=industries.TABLE, vectorId=spec.vector,
                        coordinate=industries.coordinate(spec.members))
        value = 3 + (len(industries.SERIES) - 1) * 20 if key == "total" else 20
        vectors.append(success(**identity, frequencyCode=12, scalarFactorCode=6,
                               memberUomCode=81, terminated=0,
                               SeriesTitleEn=";".join(spec.labels)))
        levels.append(success(**identity, vectorDataPoint=[
            dict(refPer=period, refPerRaw=period, value=value, frequencyCode=12,
                 scalarFactorCode=6, decimals=0, symbolCode=0, securityLevelCode=0,
                 statusCode=0, releaseTime="2023-12-13T08:30")
            for period in industries.PERIODS
        ]))
    return cube, vectors, levels


class IndustryTest(unittest.TestCase):
    def test_reconciles_industry_levels_with_explicit_rounding_residual(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "capture"
            with patch.object(wds.subprocess, "check_output", side_effect=[
                json.dumps(payload).encode() for payload in responses()
            ]):
                industries.capture(folder)
            series = industries.load(folder)
            self.assertEqual(series["rounding_residual"], dict.fromkeys(("2014", "2015", "2016"), 3))
            self.assertEqual(series["mining_group"]["2015"], 20)

    def test_changed_partition_stops_before_observations(self):
        cube, vectors, _ = responses()
        cube[0]["object"]["dimension"][2]["member"][1]["parentMemberId"] = 8
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "capture"
            with patch.object(wds.subprocess, "check_output", side_effect=[
                json.dumps(payload).encode() for payload in (cube, vectors)
            ]) as curl:
                with self.assertRaisesRegex(ValueError, "industry partition"):
                    industries.capture(folder)
                self.assertEqual(curl.call_count, 1)
            self.assertFalse(folder.exists())

    def test_unexplained_residual_and_later_year_are_rejected(self):
        for field, changed, message in (("value", 600, "reconcile"),
                                        ("refPer", "2017-01-01", "out-of-window")):
            with self.subTest(field=field), TemporaryDirectory() as temp:
                cube, vectors, levels = responses()
                levels[0]["object"]["vectorDataPoint"][-1][field] = changed
                folder = Path(temp) / "capture"
                with patch.object(wds.subprocess, "check_output", side_effect=[
                    json.dumps(payload).encode() for payload in (cube, vectors, levels)
                ]):
                    with self.assertRaisesRegex(ValueError, message):
                        industries.capture(folder)
                self.assertFalse(folder.exists())
