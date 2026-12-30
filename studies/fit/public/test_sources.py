"""Regression checks for public inputs coverage, metadata and units."""

from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.fit.public import sources


GOVERNMENT_HOURS = next(spec for spec in sources.SERIES if spec.name == "government_hours")
CONSUMPTION = next(spec for spec in sources.SERIES if spec.name == "government_consumption_nominal")
DEBT = next(spec for spec in sources.SERIES if spec.name == "government_gross_debt")
CHILD_BENEFIT = next(spec for spec in sources.SERIES if spec.name == "government_child_benefit")


def envelope(obj):
    return {"status": "SUCCESS", "object": obj | {"responseStatusCode": 0}}


def data(spec, ref, raw_ref, value):
    row = {
        "refPer": ref, "refPer2": "", "refPerRaw": raw_ref, "refPerRaw2": "", "value": value,
        "releaseTime": "2026-12-01T08:30", "frequencyCode": spec.frequency,
        "scalarFactorCode": spec.scale, "securityLevelCode": 0, "statusCode": 0,
    }
    return [envelope({
        "productId": spec.pid, "coordinate": spec.coordinate, "vectorId": spec.vector,
        "vectorDataPoint": [row],
    })]


class GovernmentSourceTests(unittest.TestCase):
    def parse(self, spec, payload, first, last=None):
        with patch.object(sources, "SERIES", (spec,)):
            return sources.parse_observations(payload, frequency=spec.frequency,
                                              bounds=(first, last or first))[spec.name]

    def test_converts_units_at_source_boundaries(self):
        annual = data(GOVERNMENT_HOURS, "1997-01-01", "1997-01-01", Decimal("4393569.6"))
        consumption = data(CONSUMPTION, "1997-01-01", "1997-03-01", 179692)
        stock = data(DEBT, "1997-01-01", "1997-03-01", 1068452)
        self.assertEqual(self.parse(GOVERNMENT_HOURS, annual, "1997-01-01"), {"1997": 4_393_569_600})
        self.assertEqual(self.parse(CONSUMPTION, consumption, "1997-01-01"), {"1997-Q1": 44_923_000_000})
        self.assertEqual(self.parse(DEBT, stock, "1997-01-01"), {"1997-Q1": 1_068_452_000_000})

    def test_period_and_status_failures(self):
        payload = data(CONSUMPTION, "2019-07-01", "2019-09-01", 1)
        row = payload[0]["object"]["vectorDataPoint"][0]
        for change, error in (
            ({"refPer": "2019-10-01"}, "unexpected or duplicate"),
            ({"refPerRaw": "2019-12-01"}, "unexpected raw"),
            ({"statusCode": 1, "value": None}, "unusable observation"),
            ({"securityLevelCode": 1}, "units or security"),
            ({"scalarFactorCode": 3}, "units or security"),
            ({"value": Decimal("NaN")}, "nonfinite observation"),
        ):
            with self.subTest(change=change):
                broken = deepcopy(payload)
                broken[0]["object"]["vectorDataPoint"] = [row | change]
                with self.assertRaisesRegex(ValueError, error):
                    self.parse(CONSUMPTION, broken, "2019-07-01")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.parse(CONSUMPTION, payload, "2019-04-01", "2019-07-01")
        payload[0]["object"]["vectorDataPoint"].append(row)
        with self.assertRaisesRegex(ValueError, "unexpected or duplicate"):
            self.parse(CONSUMPTION, payload, "2019-07-01")

    def test_release_cannot_precede_end_of_quarter_or_year(self):
        for spec, raw, end in ((CONSUMPTION, "1997-03-01", "1997-03-31"),
                               (GOVERNMENT_HOURS, "1997-01-01", "1997-12-31")):
            with self.subTest(series=spec.name):
                payload = data(spec, "1997-01-01", raw, 1)
                row = payload[0]["object"]["vectorDataPoint"][0]
                row["releaseTime"] = "1997-02-01T08:30"
                with self.assertRaisesRegex(ValueError, "invalid release chronology"):
                    self.parse(spec, payload, "1997-01-01")
                row["releaseTime"] = end + "T08:30"
                self.parse(spec, payload, "1997-01-01")

    def test_child_benefit_preserves_unavailable_before_launch(self):
        payload = data(CHILD_BENEFIT, "2016-04-01", "2016-06-01", None)
        payload[0]["object"]["vectorDataPoint"][0]["statusCode"] = 1
        self.assertEqual(self.parse(CHILD_BENEFIT, payload, "2016-04-01"), {"2016-Q2": None})
        payload[0]["object"]["vectorDataPoint"][0].update(refPer="2016-07-01", refPerRaw="2016-09-01")
        with self.assertRaisesRegex(ValueError, "unusable observation"):
            self.parse(CHILD_BENEFIT, payload, "2016-07-01")

    def test_published_metadata_disagreement_fails(self):
        spec = GOVERNMENT_HOURS
        cube = [envelope({
            "productId": "36100480", "frequencyCode": 12,
            "dimension": [
                {"dimensionPositionId": index, "member": [{"memberId": mid, "memberNameEn": label}]}
                for index, mid, label in zip((1, 2, 3), spec.ids, spec.labels, strict=True)
            ],
        })]
        vector = [envelope({
            "productId": 36100480, "coordinate": "1.2.307.0.0.0.0.0.0.0", "vectorId": 111382808,
            "frequencyCode": 12, "scalarFactorCode": 0, "memberUomCode": 153,
            "SeriesTitleEn": "Canada;Hours worked for all jobs;Government sector", "terminated": 0,
        })]
        with patch.object(sources, "SERIES", (spec,)):
            sources.validate_metadata(cube, vector)
            vector[0]["object"]["memberUomCode"] = 190
            with self.assertRaisesRegex(ValueError, "identity or units"):
                sources.validate_metadata(cube, vector)

    def test_offline_load_rejects_payload_changed_after_capture(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            url, body = sources.metadata_requests()["cubes"]
            (target / "cubes.json").write_bytes(b"[]")
            (target / "capture.json").write_text(json.dumps({
                "data_class": "statcan_revised_reference_bounded",
                "requests": {"cubes": {
                    "url": url, "body": body, "body_sha256": sources.digest(b"[{}]"),
                    "retrieved_at": "2026-12-30T09:00:00+00:00",
                }},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid capture provenance for cubes"):
                sources.load_inputs(target)

    def test_requests_exclude_full_year_2019_and_use_separate_splits(self):
        expected_ends = {
            "training-annual": "2013-01-01", "training-quarterly": "2013-10-01",
            "retrospective-annual": "2018-01-01", "retrospective-quarterly": "2019-07-01",
        }
        for split in ("training", "retrospective"):
            for name, (url, body) in sources.observation_requests(split).items():
                self.assertIn(f"endReferencePeriod={expected_ends[name]}", url)
                self.assertIn(f"startRefPeriod={1997 if split == 'training' else 2014}-01-01", url)
                self.assertIsNone(body)


if __name__ == "__main__":
    unittest.main()
