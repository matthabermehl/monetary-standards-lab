"""Offline tests for the Canadian non-residential investment decomposition."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.fit.investment import sectors
from studies.fit.labour import wds


def success(**fields):
    return {"status": "SUCCESS", "object": {"responseStatusCode": 0, **fields}}


def responses():
    # Synthetic levels in CAD millions. A published parent can differ by one
    # million when the publisher rounds each child independently.
    bases = dict(total=160, mining_group=61, conventional=20,
                 nonconventional=25, mining=10, support=5)
    options = [[{"memberId": 1, "memberNameEn": "Canada"}],
               [{"memberId": 2, "memberNameEn": "2017 constant prices"}],
               [{"memberId": spec.members[2], "memberNameEn": spec.labels[2]}
                for spec in sectors.SERIES.values()],
               [{"memberId": 1, "memberNameEn": "Investment"}],
               [{"memberId": 1, "memberNameEn": "Total non-residential"}]]
    cube = [success(productId=str(sectors.TABLE), frequencyCode=12,
                    releaseTime="2026-11-17T08:30",
                    dimension=[dict(dimensionPositionId=i, member=members)
                               for i, members in enumerate(options, 1)])]
    vectors, levels = [], []
    for key, spec in sectors.SERIES.items():
        identity = dict(productId=sectors.TABLE, vectorId=spec.vector,
                        coordinate=sectors.coordinate(spec.members))
        vectors.append(success(**identity, frequencyCode=12, scalarFactorCode=6,
                               memberUomCode=81, terminated=0,
                               SeriesTitleEn=";".join(spec.labels)))
        levels.append(success(**identity, vectorDataPoint=[
            dict(refPer=period, refPerRaw=period, value=bases[key], frequencyCode=12,
                 scalarFactorCode=6, decimals=0, symbolCode=0, securityLevelCode=0,
                 statusCode=0, releaseTime="2023-12-13T08:30")
            for period in sectors.PERIODS
        ]))
    return dict(cube=cube, vectors=vectors, levels=levels)


class SectorTest(unittest.TestCase):
    def capture(self, folder, data):
        with patch.object(wds.subprocess, "check_output", side_effect=[
            json.dumps(data[key]).encode() for key in ("cube", "vectors", "levels")
        ]) as curl:
            sectors.capture(folder)
            return curl.call_count

    def test_extraction_excludes_support_and_mining(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "capture"
            self.assertEqual(self.capture(folder, responses()), 3)
            series = sectors.load(folder)
            self.assertEqual(len(series["total"]), 24)
            self.assertEqual(series["extraction"]["2018"], 45)
            self.assertEqual(series["other"]["2018"], 115)
            self.assertEqual(series["mining_group"]["2018"], 61)
            levels = folder / "levels.json"
            levels.write_bytes(levels.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                sectors.load(folder)

    def test_wrong_unit_stops_before_level_request(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "capture"
            data = responses()
            data["vectors"][0]["object"]["scalarFactorCode"] = 3
            with patch.object(wds.subprocess, "check_output", side_effect=[
                json.dumps(data[key]).encode() for key in ("cube", "vectors")
            ]) as curl:
                with self.assertRaisesRegex(ValueError, "unit|scalar"):
                    sectors.capture(folder)
                self.assertEqual(curl.call_count, 2)
            self.assertFalse(folder.exists())

    def test_out_of_window_and_inconsistent_parent_are_rejected(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "capture"
            for field, value, message in (
                ("refPer", "2019-01-01", "out-of-window"),
                ("value", 70, "reconcile"),
            ):
                with self.subTest(field=field):
                    data = responses()
                    data["levels"][1]["object"]["vectorDataPoint"][-1][field] = value
                    with self.assertRaisesRegex(ValueError, message):
                        self.capture(folder, data)
                    self.assertFalse(folder.exists())
