"""Offline checks using fabricated quarterly index observations."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from studies.fit.labour import productivity


def _object(obj):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **obj}}


def fixture():
    measures = ((1, 1409153, "Labour productivity"), (3, 1409155, "Hours worked"),
                (5, 1409157, "Total number of jobs"))
    dimensions = [
        {"dimensionPositionId": i, "member": [
            {"memberId": member, "memberNameEn": label} for member, label in members]}
        for i, members in ((1, [(1, "Canada")]), (2, [(1, "Business sector")]),
                           (3, [(i, label) for i, _, label in measures]))
    ]
    cube = [_object({
        "productId": "36100206", "frequencyCode": 9, "dimension": dimensions,
        "releaseTime": "2024-12-04T08:30",
        "cubeTitleEn": "Indexes of business sector labour productivity, unit labour cost and related measures, seasonally adjusted",
    })]
    vectors, levels = [], []
    quarters = [(year, month) for year in range(1994, 2020)
                for month in (1, 4, 7, 10) if (year, month) <= (2019, 7)]
    for member, vector, label in measures:
        identity = {"productId": 36100206, "coordinate": f"1.1.{member}.0.0.0.0.0.0.0",
                    "vectorId": vector}
        vectors.append(_object({
            **identity, "frequencyCode": 9, "memberUomCode": 373, "scalarFactorCode": 0,
            "terminated": 0, "decimals": 3, "SeriesTitleEn": f"Canada;Business sector;{label}",
        }))
        points = [{
            "refPer": f"{year}-{month:02d}-01", "refPerRaw": f"{year}-{month+2:02d}-01",
            "releaseTime": "2024-06-05T08:30", "value": member * 10 + idx / 1000,
            "frequencyCode": 9, "scalarFactorCode": 0, "symbolCode": 0,
            "securityLevelCode": 0, "statusCode": 0, "decimals": 3,
        } for idx, (year, month) in enumerate(quarters)]
        levels.append(_object({**identity, "vectorDataPoint": list(reversed(points))}))
    return {"cube": cube, "vectors": vectors, "levels": levels}


class TestProductivity(unittest.TestCase):
    def write_fixture(self, folder, payload):
        manifest = {}
        for name, data in payload.items():
            url, body = productivity.REQUESTS[name]
            encoded = json.dumps(data).encode()
            (folder / f"{name}.json").write_bytes(encoded)
            manifest[name] = {"url": url, "body": body, "sha256": sha256(encoded).hexdigest(),
                              "retrieved_utc": datetime.now(timezone.utc).isoformat()}
        (folder / "capture.json").write_text(json.dumps(manifest))

    def test_load_quarterly_business_indexes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_fixture(folder, fixture())
            result = productivity.load(folder)
        self.assertEqual(set(result), {"productivity", "hours", "jobs"})
        for values in result.values():
            self.assertEqual(len(values), 103)
            self.assertEqual(next(iter(values)), "1994Q1")
            self.assertEqual(list(values)[-1], "2019Q3")
        self.assertEqual(result["productivity"]["1994Q1"], 10)
        self.assertEqual(result["hours"]["1994Q2"], 30.001)
        self.assertEqual(result["jobs"]["2019Q3"], 50.102)

    def test_reject_changed_identity_or_measure(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for field, value in (("memberUomCode", 81), ("vectorId", 123), ("decimals", 1)):
                with self.subTest(field=field):
                    payload = fixture()
                    payload["vectors"][0]["object"][field] = value
                    self.write_fixture(folder, payload)
                    with self.assertRaises(ValueError):
                        productivity.load(folder)

    def test_reject_missing_duplicate_or_wrong_quarter(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for case in ("excess", "duplicate", "missing", "wrong raw period"):
                with self.subTest(case=case):
                    payload = fixture()
                    rows = payload["levels"][0]["object"]["vectorDataPoint"]
                    if case == "excess":
                        rows[0]["refPer"] = "2019-10-01"
                    elif case == "duplicate":
                        rows[0] = rows[1]
                    elif case == "missing":
                        rows.pop()
                    else:
                        rows[0]["refPerRaw"] = "2019-10-01"
                    self.write_fixture(folder, payload)
                    with self.assertRaises(ValueError):
                        productivity.load(folder)

    def test_reject_unusable_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for field, value in (("symbolCode", 1), ("statusCode", 2), ("value", 0),
                                 ("value", None), ("value", 10.0001), ("value", float("nan")),
                                 ("releaseTime", "2018-01-01T00:00")):
                with self.subTest(field=field, value=value):
                    payload = fixture()
                    payload["levels"][0]["object"]["vectorDataPoint"][0][field] = value
                    self.write_fixture(folder, payload)
                    with self.assertRaises(ValueError):
                        productivity.load(folder)

    def test_reject_hash_mismatch_even_if_json_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_fixture(folder, fixture())
            with (folder / "levels.json").open("ab") as file:
                file.write(b"\n")
            with self.assertRaisesRegex(ValueError, "changed input or request"):
                productivity.load(folder)
