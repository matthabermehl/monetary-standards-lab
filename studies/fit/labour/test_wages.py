from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.labour import wages


class RealWagesTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name)
        cubes, vectors, levels = [], [], []
        for spec, title, places, values in zip(
            wages.SERIES, wages.TITLES, (2, 1), ((12, 20, 32), (80, 100, 160)), strict=True
        ):
            _, pid, vector, ids, labels, frequency, scalar, unit, _ = spec
            coord = wages.coordinate(ids)
            cubes.append(dict(
                productId=str(pid), cubeTitleEn=title, frequencyCode=frequency,
                releaseTime="2025-01-24T08:30",
                dimension=[
                    dict(dimensionPositionId=i, member=[dict(memberId=member_id, memberNameEn=label)])
                    for i, (member_id, label) in enumerate(zip(ids, labels, strict=True), 1)
                ],
            ))
            vectors.append(dict(
                productId=pid, coordinate=coord, vectorId=vector, frequencyCode=frequency,
                scalarFactorCode=scalar, memberUomCode=unit, terminated=0,
                SeriesTitleEn=";".join(labels),
            ))
            levels.append(dict(
                productId=pid, coordinate=coord, vectorId=vector, vectorDataPoint=[
                    dict(refPer=period, refPerRaw=period, value=values[n % 3], decimals=places,
                         frequencyCode=frequency, scalarFactorCode=scalar, symbolCode=0,
                         statusCode=0, securityLevelCode=0, releaseTime="2025-01-24T08:30")
                    for n, period in enumerate(wages.MONTHS)
                ],
            ))
        self.manifest = {}
        self.save("cubes", cubes)
        self.save("vectors", vectors)
        self.save("levels", levels)
        self.levels = levels
        self.vectors = vectors

    def save(self, name, objects):
        entries = [dict(status="SUCCESS", object=obj | {"responseStatusCode": 0})
                   for obj in objects]
        raw = json.dumps(entries).encode()
        (self.cache / (name + ".json")).write_bytes(raw)
        url, body = wages.REQUESTS[name]
        self.manifest[name] = dict(url=url, body=body, sha256=sha256(raw).hexdigest(),
                                   retrieved_utc="2026-12-28T00:00:00+00:00")
        (self.cache / "capture.json").write_text(json.dumps(self.manifest))

    def test_deflates_before_averaging(self):
        panel = wages.load(self.cache)["real_wage"]
        self.assertEqual(len(panel), 91)
        self.assertEqual((min(panel), max(panel)), ("1997Q1", "2019Q3"))
        self.assertAlmostEqual(panel["1997Q1"], (15 + 20 + 20) / 3, places=13)

    def test_changed_input_fails_fingerprint(self):
        path = self.cache / "levels.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            wages.load(self.cache)

    def test_wrong_unit_fails_with_recomputed_fingerprint(self):
        self.vectors[0]["memberUomCode"] = 17
        self.save("vectors", self.vectors)
        with self.assertRaisesRegex(ValueError, "unit changed"):
            wages.load(self.cache)

    def test_future_duplicate_or_missing_month_fails(self):
        points = self.levels[0]["vectorDataPoint"]
        last = points[-1]
        for replacement in (last | {"refPer": "2019-10-01", "refPerRaw": "2019-10-01"}, points[0]):
            with self.subTest(period=replacement["refPer"]):
                points[-1] = replacement
                self.save("levels", self.levels)
                with self.assertRaisesRegex(ValueError, "reference period"):
                    wages.load(self.cache)
        points.pop()
        self.save("levels", self.levels)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            wages.load(self.cache)

    def test_suppressed_or_unusable_cpi_fails(self):
        points = self.levels[1]["vectorDataPoint"]
        first = points[0]
        for mutation in ({"statusCode": 1}, {"value": 0}, {"scalarFactorCode": 6}):
            with self.subTest(mutation=mutation):
                points[0] = first | mutation
                self.save("levels", self.levels)
                with self.assertRaisesRegex(ValueError, "unusable|invalid"):
                    wages.load(self.cache)
