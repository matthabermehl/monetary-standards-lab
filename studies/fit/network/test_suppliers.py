"""Tests for the pre-2014 purchaser-to-asset allocation proxy."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from evidence.ingest.metadata import coordinate
from studies.fit.network import suppliers


def success(**obj):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **obj}}


def fixture():
    level = {
        "canada": (1800, 200, 750, 600, 249),
        "conventional": (100, 10, 40, 30, 20),
        "nonconventional": (300, 10, 190, 70, 30),
        "construction": (100, 10, 0, 80, 10),
        "manufacturing": (100, 10, 10, 60, 20),
        "transportation": (200, 20, 80, 60, 40),
    }
    members = [{} for _ in range(5)]
    vectors = []
    values = []
    for (industry, asset), spec in suppliers.SERIES.items():
        for dim, member, label in zip(members, spec.members, spec.labels, strict=True):
            dim[member] = {"memberId": member, "memberNameEn": label}
        if asset > 1:
            members[-1][asset]["parentMemberId"] = 1
        identity = dict(productId=spec.table, coordinate=coordinate(spec.members), vectorId=spec.vector)
        vectors.append(success(**identity, frequencyCode=12, scalarFactorCode=6, memberUomCode=81,
                               terminated=0, SeriesTitleEn=";".join(spec.labels)))
        values.append(success(**identity, vectorDataPoint=[
            dict(refPer=period, refPerRaw=period, frequencyCode=12, scalarFactorCode=6,
                 symbolCode=0, securityLevelCode=0, statusCode=0, decimals=0,
                 value=level[industry][asset - 1], releaseTime="2023-12-13T08:30")
            for period in suppliers.PERIODS
        ]))
    cube = success(productId=str(suppliers.TABLE), releaseTime="2026-11-17T08:30", frequencyCode=12,
                   dimension=[dict(dimensionPositionId=i, member=list(group.values()))
                              for i, group in enumerate(members, 1)])
    return {"cube": [cube], "vectors": vectors, "levels": values}


class SupplierTests(TestCase):
    def replay(self, payload):
        responses = [json.dumps(payload[key]).encode() for key in suppliers.REQUESTS]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "capture"
            with patch("studies.fit.labour.wds.subprocess.check_output", side_effect=responses) as curl:
                suppliers.capture(folder)
                self.assertEqual(curl.call_count, 3)
                self.assertIn("startRefPeriod=1997-01-01&endReferencePeriod=2013-01-01",
                              curl.call_args.args[0][-1])
            return suppliers.purchases(folder), suppliers.load(folder)

    def test_pooling_maps_assets_and_retains_rounding(self):
        amounts, fractions = self.replay(fixture())
        self.assertEqual(amounts["extraction"], dict(extraction=0, construction=4250,
                                                    manufacturing=1700, transportation=0, other=850))
        self.assertEqual(fractions["extraction"], dict(extraction=0., construction=.625,
                                                      manufacturing=.25, transportation=0., other=.125))
        # Sum of the four observed purchaser totals is 800 per year.
        # The remaining 1,000 includes one million of national publisher rounding.
        self.assertEqual(sum(amounts["other"].values()), 17000)
        self.assertEqual(amounts["other"]["other"], 17 * (250 - 120))
        for purchaser, row in fractions.items():
            self.assertAlmostEqual(sum(row.values()), 1, msg=purchaser)
            self.assertEqual(row["transportation"], 0.)
            self.assertEqual(row["extraction"], 0.)

    def test_invalid_data_and_future_rows_are_rejected(self):
        for field, value in (("refPer", "2014-01-01"), ("value", 1900), ("scalarFactorCode", 3)):
            payload = fixture()
            payload["levels"][0]["object"]["vectorDataPoint"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.replay(payload)

    def test_changed_series_rejected_before_downloading_levels(self):
        payload = fixture()
        payload["vectors"][0]["object"]["SeriesTitleEn"] = "Different series"
        responses = [json.dumps(payload[key]).encode() for key in suppliers.REQUESTS]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "capture"
            with patch("studies.fit.labour.wds.subprocess.check_output", side_effect=responses) as curl:
                with self.assertRaisesRegex(ValueError, "labels changed"):
                    suppliers.capture(folder)
            self.assertEqual(curl.call_count, 2)
            self.assertFalse(folder.exists())

    def test_accepts_only_known_unpublished_buildings_with_rounding_sized_remainder(self):
        payload = fixture()
        vector = suppliers.SERIES["nonconventional", 2].vector
        missing = next(row["object"]["vectorDataPoint"][0] for row in payload["levels"]
                       if row["object"]["vectorId"] == vector)
        missing.update(value=None, statusCode=1)
        total = suppliers.SERIES["nonconventional", 1].vector
        published = next(row["object"]["vectorDataPoint"][0] for row in payload["levels"]
                         if row["object"]["vectorId"] == total)
        published["value"] = 290
        amounts, _ = self.replay(payload)
        self.assertEqual(amounts["extraction"]["construction"], 4240)
        self.assertEqual(sum(amounts["extraction"].values()), 6790)
        published["value"] = 300
        with self.assertRaisesRegex(ValueError, "asset investment fails to reconcile"):
            self.replay(payload)
