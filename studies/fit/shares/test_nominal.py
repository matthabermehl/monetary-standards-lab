"""Synthetic publisher responses for the private-cache replay."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.shares import nominal


class NominalSharesTest(unittest.TestCase):
    def setUp(self):
        self.cache = TemporaryDirectory()
        self.addCleanup(self.cache.cleanup)
        self.path = Path(self.cache.name)
        dimensions = [
            {1: "Canada"},
            {2: "Current prices"},
            {1: "Seasonally adjusted at annual rates"},
            {2: "Household final consumption expenditure", 10: "Gross fixed capital formation",
             9: "General governments final consumption expenditure",
             30: "Gross domestic product at market prices"},
            {9: "November 28, 2014"},
        ]
        self.cube = dict(productId="36100431", frequencyCode=9, releaseTime="2026-12-07T08:30", dimension=[
            dict(dimensionPositionId=position, member=[
                dict(memberId=number, memberNameEn=label) for number, label in members.items()
            ])
            for position, members in enumerate(dimensions, 1)
        ])
        self.vectors, self.data = [], []
        series = [
            (2, 98200706, 50, 120), (10, 98200794, 20, 50),
            (9, 98200783, 20, 40), (30, 98201014, 100, 200),
        ]
        for member, vector, opening, closing in series:
            coordinate = f"1.2.1.{member}.9.0.0.0.0.0"
            label = ";".join(members[number] for members, number in
                             zip(dimensions, (1, 2, 1, member, 9), strict=True))
            fields = dict(productId=36100431, coordinate=coordinate, vectorId=vector)
            self.vectors.append(dict(fields, frequencyCode=9, scalarFactorCode=6, memberUomCode=81,
                                     terminated=0, SeriesTitleEn=label, decimals=0))
            rows = []
            for year in range(1997, 2015):
                for month in (1, 4, 7, 10):
                    if (year, month) > (2014, 7):
                        break
                    stamp = date(year, month, 1).isoformat()
                    rows.append(dict(refPer=stamp, refPerRaw=stamp,
                                     value=closing if stamp == "2014-07-01" else opening,
                                     frequencyCode=9, scalarFactorCode=6, decimals=0,
                                     symbolCode=0, securityLevelCode=0, statusCode=0,
                                     releaseTime="2026-12-07T08:30"))
            self.data.append(dict(fields, vectorDataPoint=rows))

    def write_capture(self):
        manifest = {}
        objects = dict(cube=[self.cube], vectors=self.vectors, levels=self.data)
        for name, (method, body) in nominal.REQUESTS.items():
            raw = json.dumps([
                dict(status="SUCCESS", object=dict(obj, responseStatusCode=0))
                for obj in objects[name]
            ]).encode("utf-8")
            (self.path / f"{name}.json").write_bytes(raw)
            manifest[name] = dict(url=nominal.WDS + method, body=body,
                                  sha256=sha256(raw).hexdigest(),
                                  retrieved_utc="2026-12-08T00:00:00+00:00")
        (self.path / "capture.json").write_text(json.dumps(manifest))

    def test_replays_nominal_window_and_equal_weighted_shares(self):
        self.write_capture()
        result = nominal.summary(self.path)
        self.assertEqual((result["release"], result["first_quarter"], result["last_quarter"],
                          result["quarters"]), ("2014-11-28", "1997-Q1", "2014-Q3", 71))
        self.assertEqual(result["opening"], dict(household_consumption=0.5, fixed_investment=0.2,
                                                 government_consumption=0.2, residual=0.1))
        self.assertEqual(result["closing"], dict(household_consumption=0.6, fixed_investment=0.25,
                                                 government_consumption=0.2, residual=-0.05))
        self.assertAlmostEqual(result["mean"]["household_consumption"], (70 * 0.5 + 0.6) / 71)
        self.assertAlmostEqual(result["mean"]["residual"], (70 * 0.1 - 0.05) / 71)
        json.dumps(result, allow_nan=False)

    def test_declines_wrong_basis_and_release(self):
        for position, wrong_label in ((1, "Chained (2017) dollars"), (4, "March 03, 2015")):
            with self.subTest(position=position):
                member = self.cube["dimension"][position]["member"][0]
                original = member["memberNameEn"]
                member["memberNameEn"] = wrong_label
                self.write_capture()
                with self.assertRaisesRegex(ValueError, "cube member"):
                    nominal.summary(self.path)
                member["memberNameEn"] = original

    def test_declines_bad_unit(self):
        self.vectors[0]["memberUomCode"] = 270
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "series identity or unit"):
            nominal.summary(self.path)

    def test_declines_nonzero_status_and_out_of_window_rows(self):
        row = self.data[0]["vectorDataPoint"][-1]
        row["statusCode"] = 1
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "unusable status"):
            nominal.summary(self.path)
        row.update(statusCode=0, refPer="2014-10-01", refPerRaw="2014-10-01")
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            nominal.summary(self.path)

    def test_declines_modified_cache(self):
        self.write_capture()
        path = self.path / "levels.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed input or request"):
            nominal.summary(self.path)


if __name__ == "__main__":
    unittest.main()
