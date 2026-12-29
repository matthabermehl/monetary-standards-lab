"""Synthetic publisher capture for the annual business-sector indices."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.labour import mfp


class MultifactorProductivityTest(unittest.TestCase):
    def setUp(self):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.path = Path(cache.name)
        members = [((1, "Canada"),), ((1, "Multifactor productivity"),
                   (5, "Labour input"), (11, "Capital input")), ((1, "Business sector"),)]
        self.cube = dict(productId="36100208", frequencyCode=12, releaseTime="2025-04-07T08:30",
                         dimension=[dict(dimensionPositionId=i,
                                         member=[dict(memberId=member, memberNameEn=label)
                                                 for member, label in dimension])
                                    for i, dimension in enumerate(members, 1)])
        self.vectors = []
        self.levels = []
        for member, label, vector in ((1, "Multifactor productivity", 41712881),
                                      (5, "Labour input", 41712949),
                                      (11, "Capital input", 41713051)):
            identity = dict(productId=36100208, coordinate=f"1.{member}.1.0.0.0.0.0.0.0",
                            vectorId=vector)
            self.vectors.append(dict(identity, frequencyCode=12, scalarFactorCode=0,
                                     memberUomCode=373, terminated=0, decimals=3,
                                     SeriesTitleEn=f"Canada;{label};Business sector"))
            rows = [dict(refPer=f"{year}-01-01", refPerRaw=f"{year}-01-01",
                         refPer2="", refPerRaw2="", value=100 if year == 2017 else 88 + member,
                         frequencyCode=12, scalarFactorCode=0, decimals=3, statusCode=0,
                         symbolCode=0, securityLevelCode=0, releaseTime="2025-04-07T08:30")
                    for year in range(1994, 2019)]
            self.levels.append(dict(identity, vectorDataPoint=rows))

    def write_capture(self):
        manifest = {}
        objects = dict(cube=[self.cube], vectors=self.vectors, levels=self.levels)
        for name, (url, body) in mfp.REQUESTS.items():
            raw = json.dumps([dict(status="SUCCESS", object=dict(obj, responseStatusCode=0))
                              for obj in objects[name]]).encode()
            (self.path / f"{name}.json").write_bytes(raw)
            manifest[name] = dict(url=url, body=body, sha256=sha256(raw).hexdigest(),
                                  retrieved_utc="2026-12-28T00:00:00+00:00")
        (self.path / "capture.json").write_text(json.dumps(manifest))

    def test_maps_levels_to_years_and_exact_series(self):
        self.write_capture()
        values = mfp.load(self.path)
        self.assertEqual(values["mfp"]["1994"], 89)
        self.assertEqual(values["labour_input"]["1994"], 93)
        self.assertEqual(values["capital_services"]["1994"], 99)
        self.assertEqual(set(values), {"mfp", "labour_input", "capital_services"})
        for levels in values.values():
            self.assertEqual(list(levels), [str(yr) for yr in range(1994, 2019)])

    def test_rejects_out_of_window_or_missing_observations(self):
        points = self.levels[0]["vectorDataPoint"]
        points[-1].update(refPer="2019-01-01", refPerRaw="2019-01-01")
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            mfp.load(self.path)
        points.pop()
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            mfp.load(self.path)

    def test_rejects_duplicate_or_suppressed_value(self):
        points = self.levels[1]["vectorDataPoint"]
        points.append(points[-1].copy())
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            mfp.load(self.path)
        points.pop()
        points[-1]["statusCode"] = 2
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "status"):
            mfp.load(self.path)

    def test_rejects_mismatched_units_or_changed_archive(self):
        self.write_capture()
        path = self.path / "levels.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed input or request"):
            mfp.load(self.path)
        self.vectors[2]["memberUomCode"] = 81
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "series identity or unit"):
            mfp.load(self.path)

    def test_rejects_mislabeled_series_or_rebased_index(self):
        self.vectors[0]["SeriesTitleEn"] = "Canada;Labour productivity;Business sector"
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "series labels"):
            mfp.load(self.path)
        self.vectors[0]["SeriesTitleEn"] = "Canada;Multifactor productivity;Business sector"
        self.levels[0]["vectorDataPoint"][23]["value"] = 99.999
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "index base"):
            mfp.load(self.path)
