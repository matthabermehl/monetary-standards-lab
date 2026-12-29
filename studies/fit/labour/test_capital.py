"""Offline checks for the annual Canadian capital capture."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from studies.fit.labour import capital


def success(**obj):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **obj}}


def fixture():
    """Prepare synthetic levels with publisher-shaped metadata and observations."""
    members = [
        [{"memberId": 1, "memberNameEn": "Canada"}],
        [{"memberId": 2, "memberNameEn": "2017 constant prices"}],
        [{"memberId": 1, "memberNameEn": "Total all industries"}],
        [{"memberId": 1, "memberNameEn": "Investment"},
         {"memberId": 8, "memberNameEn": "Geometric end-year net stock"}],
        [{"memberId": 1, "memberNameEn": "Total non-residential"}],
    ]
    cube = [success(productId="36100098", releaseTime="2026-11-17T08:30",
                    frequencyCode=12,
                    dimension=[{"dimensionPositionId": position, "member": group}
                               for position, group in enumerate(members, 1)])]
    vectors = []
    values = []
    for vector, member, name, base in ((91658457, 8, "Geometric end-year net stock", 700),
                                       (91658324, 1, "Investment", 80)):
        identity = dict(productId=36100098, vectorId=vector,
                        coordinate=f"1.2.1.{member}.1.0.0.0.0.0")
        vectors.append(success(
            **identity, frequencyCode=12, scalarFactorCode=6, memberUomCode=81, terminated=0,
            SeriesTitleEn=f"Canada;2017 constant prices;Total all industries;{name};Total non-residential",
        ))
        values.append(success(**identity, vectorDataPoint=[
            dict(refPer=f"{year}-01-01", refPerRaw=f"{year}-01-01", value=float(base + year - 1995),
                 frequencyCode=12, scalarFactorCode=6, symbolCode=0, securityLevelCode=0,
                 statusCode=0, decimals=0, releaseTime="2023-12-13T08:30")
            for year in range(1995, 2019)
        ]))
    return {"cube": cube, "vectors": vectors, "levels": values}


class CapitalTest(unittest.TestCase):
    def setUp(self):
        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        self.folder = Path(tempdir.name)
        self.responses = fixture()

    def write(self, responses):
        capture = {"requests": {}}
        for name, payload in responses.items():
            raw = json.dumps(payload).encode()
            (self.folder / f"{name}.json").write_bytes(raw)
            url, body = capital.REQUESTS[name]
            capture["requests"][name] = dict(
                url=url, body=body, sha256=sha256(raw).hexdigest(),
                retrieved_utc="2026-12-28T20:00:00+00:00",
            )
        (self.folder / "capture.json").write_text(json.dumps(capture))

    def test_history_preserves_stock_flow_and_millions(self):
        self.write(self.responses)
        data = capital.load(self.folder)
        self.assertEqual(data["stock"]["1995"], 700.0)
        self.assertEqual(data["investment"]["2018"], 103.0)
        self.assertEqual(len(data["stock"]), 24)

    def test_rejects_changed_bytes(self):
        self.write(self.responses)
        path = self.folder / "levels.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed .*levels"):
            capital.load(self.folder)

    def test_rejects_future_years_missing_rows_and_unit_changes(self):
        for field, change in (("refPer", "2019-01-01"), ("scalarFactorCode", 3),
                              ("statusCode", 1), ("value", 0), ("value", "NaN")):
            with self.subTest(field=field, change=change):
                payload = deepcopy(self.responses)
                payload["levels"][0]["object"]["vectorDataPoint"][-1][field] = change
                self.write(payload)
                with self.assertRaises(ValueError):
                    capital.load(self.folder)

        payload = deepcopy(self.responses)
        payload["levels"][1]["object"]["vectorDataPoint"].pop()
        self.write(payload)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            capital.load(self.folder)

    def test_rejects_changed_member_labels(self):
        self.responses["vectors"][0]["object"]["SeriesTitleEn"] = "Different series"
        self.write(self.responses)
        with self.assertRaisesRegex(ValueError, "labels changed"):
            capital.load(self.folder)


if __name__ == "__main__":
    unittest.main()
