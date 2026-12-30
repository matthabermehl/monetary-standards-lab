"""Synthetic checks for the investment breakdown."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from evidence.ingest.metadata import coordinate
from studies.fit.investment import composition


def success(**obj):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **obj}}


def fixture():
    compositions = {"alberta": (100, 80, 60), "ontario": (100, 102, 104), "canada": (200, 182, 164),
                    "engineering": (100, 80, 60), "nonresidential_buildings": (100, 102, 104)}
    members = [{} for _ in range(5)]
    vectors = []
    levels = []
    for key, spec in composition.SERIES.items():
        for dimension, member, label in zip(members, spec.members, spec.labels, strict=True):
            dimension[member] = {"memberId": member, "memberNameEn": label}
        identity = dict(productId=spec.table, coordinate=coordinate(spec.members), vectorId=spec.vector)
        vectors.append(success(**identity, frequencyCode=12, scalarFactorCode=6, memberUomCode=81,
                               terminated=0, SeriesTitleEn=";".join(spec.labels)))
        levels.append(success(**identity, vectorDataPoint=[
            dict(refPer=period, refPerRaw=period, frequencyCode=12, scalarFactorCode=6, symbolCode=0,
                 securityLevelCode=0, statusCode=0, decimals=0, value=value, releaseTime="2023-12-13T08:30")
            for period, value in zip(composition.PERIODS, compositions.get(key, (0, 0, 0)), strict=True)
        ]))
    cube = success(productId=str(composition.TABLE), releaseTime="2026-11-17T08:30", frequencyCode=12,
                   dimension=[dict(dimensionPositionId=i, member=list(group.values()))
                              for i, group in enumerate(members, 1)])
    return {"cube": [cube], "vectors": vectors, "levels": levels}


class CompositionTests(TestCase):
    def replay(self, payload):
        responses = [json.dumps(payload[key]).encode() for key in composition.REQUESTS]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "capture"
            with patch("studies.fit.labour.wds.subprocess.check_output", side_effect=responses) as curl:
                composition.capture(folder)
                self.assertEqual(curl.call_count, 3)
                window_url = composition.REQUESTS["levels"][0]
                self.assertIn("startRefPeriod=2014-01-01&endReferencePeriod=2016-01-01", window_url)
                self.assertIn(window_url, curl.call_args.args[0])
            return composition.load(folder)

    def test_contributions_separate_geography_and_assets(self):
        levels = self.replay(fixture())
        self.assertEqual(levels["canada"], {"2014": 200.0, "2015": 182.0, "2016": 164.0})
        changes = composition.contributions(levels, "2014", "2016")
        self.assertEqual(changes["total"], -36.0)
        self.assertEqual(changes["geographies"]["alberta"], -40.0)
        self.assertEqual(changes["assets"]["engineering"], -40.0)
        self.assertEqual(changes["geographies"]["ontario"], 4.0)
        self.assertEqual(changes["residuals"], {"geographies": 0.0, "assets": 0.0})

    def test_keeps_publisher_geography_residual_separate(self):
        payload = fixture()
        alberta = next(row for row in payload["levels"] if
                       row["object"]["vectorId"] == composition.SERIES["alberta"].vector)
        alberta["object"]["vectorDataPoint"][-1]["value"] = 48
        changes = composition.contributions(self.replay(payload), "2014", "2016")
        self.assertEqual(changes["residuals"], {"geographies": 12.0, "assets": 0.0})

    def test_rejects_out_of_window_rows_bad_units_and_large_asset_residual(self):
        for field, value in (("refPer", "2017-01-01"), ("scalarFactorCode", 3), ("value", 215)):
            with self.subTest(field=field):
                bad = deepcopy(fixture())
                bad["levels"][0]["object"]["vectorDataPoint"][0][field] = value
                with self.assertRaises(ValueError):
                    self.replay(bad)

    def test_rejects_changed_metadata_before_levels_request(self):
        payload = fixture()
        payload["vectors"][0]["object"]["SeriesTitleEn"] = "Different series"
        responses = [json.dumps(payload[key]).encode() for key in composition.REQUESTS]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "capture"
            with patch("studies.fit.labour.wds.subprocess.check_output", side_effect=responses) as curl:
                with self.assertRaisesRegex(ValueError, "labels changed"):
                    composition.capture(folder)
            self.assertEqual(curl.call_count, 2)
            self.assertFalse(folder.exists())
