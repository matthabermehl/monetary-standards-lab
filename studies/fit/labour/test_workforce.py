"""Offline checks for the Statistics Canada labour force capture."""
import copy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.labour import workforce


def response(value):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **value}}


class WorkforceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name)
        dimensions = {}
        series = []
        levels = []
        for key, spec in workforce.SERIES.items():
            for index, (member, label) in enumerate(zip(spec.members, spec.labels), 1):
                dimensions.setdefault(index, {})[member] = label
            series.append(response(dict(
                productId=spec.table, vectorId=spec.vector,
                coordinate=workforce.coordinate(spec.members), frequencyCode=6,
                scalarFactorCode=spec.scale, memberUomCode=spec.uom, terminated=0,
                SeriesTitleEn=";".join(spec.labels), decimals=1,
            )))
            values = {"population": (100, 140, 120), "participation": (60, 50, 55),
                      "employment": (30, 60, 45)}[key]
            levels.append(response(dict(
                productId=spec.table, vectorId=spec.vector,
                coordinate=workforce.coordinate(spec.members),
                vectorDataPoint=[
                    dict(refPer=stamp, refPerRaw=stamp, frequencyCode=6,
                         scalarFactorCode=spec.scale, symbolCode=0, statusCode=0,
                         securityLevelCode=0, decimals=1,
                         value=values[index % 3], releaseTime="2025-01-24T08:30")
                    for index, stamp in enumerate(workforce.PERIODS)
                ],
            )))
        cube = [response(dict(
            productId=workforce.TABLE, frequencyCode=6, releaseTime="2026-12-04T08:30",
            dimension=[
                dict(dimensionPositionId=index, member=[
                     dict(memberId=member, memberNameEn=label) for member, label in sorted(labels.items())
                ])
                for index, labels in dimensions.items()
            ],
        ))]
        self.responses = {"cube": cube, "vectors": series, "levels": levels}

    def write_capture(self):
        manifest = {}
        for name, (url, body) in workforce.REQUESTS.items():
            blob = json.dumps(self.responses[name]).encode()
            (self.cache / f"{name}.json").write_bytes(blob)
            manifest[name] = dict(url=url, body=body,
                                  sha256=sha256(blob).hexdigest(), retrieved_utc="2026-12-26T00:01:00+00:00")
        (self.cache / "capture.json").write_text(json.dumps(manifest))

    def test_quarterly_monthly_means_keep_source_units(self):
        self.write_capture()
        result = workforce.load(self.cache)
        keys = list(result["population"])
        self.assertEqual((keys[0], keys[-1], len(keys)), ("1996Q1", "2019Q3", 95))
        self.assertEqual({key: values["2019Q3"] for key, values in result.items()},
                         {"population": 120.0, "participation": 55.0, "employment": 45.0})

    def test_unusable_month_is_not_imputed(self):
        for field, value, expected in (
            ("refPer", "2019-10-01", "out-of-window"),
            ("statusCode", 1, "unusable status"),
            ("scalarFactorCode", 0, "unusable status or scale"),
            ("refPer", "1996-02-01", "duplicate"),
        ):
            with self.subTest(field=field, value=value):
                responses = copy.deepcopy(self.responses)
                point = self.responses["levels"][0]["object"]["vectorDataPoint"][0]
                point[field] = value
                self.write_capture()
                with self.assertRaisesRegex(ValueError, expected):
                    workforce.load(self.cache)
                self.responses = responses

    def test_missing_month_is_not_imputed(self):
        self.responses["levels"][0]["object"]["vectorDataPoint"].pop()
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "incomplete historical slice"):
            workforce.load(self.cache)

    def test_wrong_vector_unit_rejected(self):
        self.responses["vectors"][0]["object"]["memberUomCode"] = 239
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "identity or unit"):
            workforce.load(self.cache)

    def test_checksum_checks_original_bytes(self):
        self.write_capture()
        path = self.cache / "levels.json"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "changed input"):
            workforce.load(self.cache)


if __name__ == "__main__":
    unittest.main()
