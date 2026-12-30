"""Tests for the bounded Canadian investment input to the industry model."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from studies.fit.investment.test_industries import responses
from studies.fit.investment.test_sectors import success
from studies.fit.labour import wds
from studies.fit.network import history


def sample():
    # Use the same publisher format as the earlier industry capture. Add the
    # two direct descendants of the mining group needed for this study.
    cube, vectors, levels = deepcopy(responses())
    industry = cube[0]["object"]["dimension"][2]["member"]
    for member, vector, label in (
        (9, 90970932, "Conventional oil and gas extraction"),
        (10, 90970972, "Non-conventional oil extraction"),
    ):
        industry.append(dict(memberId=member, memberNameEn=label, parentMemberId=8))
        identity = dict(productId=36100096, vectorId=vector, coordinate=f"1.2.{member}.1.1.0.0.0.0.0")
        vectors.append(success(**identity, frequencyCode=12, scalarFactorCode=6,
                               memberUomCode=81, terminated=0,
                               SeriesTitleEn=f"Canada;2017 constant prices;{label};Investment;Total non-residential"))
        levels.append(success(**identity, vectorDataPoint=levels[0]["object"]["vectorDataPoint"]))
    values = {
        90970612: 800, 90970892: 300, 90970932: 170, 90970972: 30,
        90971132: 80, 90971172: 100, 90972052: 120,
    }
    selected_vectors = [v for v in vectors if v["object"]["vectorId"] in values]
    selected_levels = [v for v in levels if v["object"]["vectorId"] in values]
    for entry in selected_levels:
        record = entry["object"]
        pattern = record["vectorDataPoint"][0]
        record["vectorDataPoint"] = [
            dict(pattern, refPer=f"{year}-01-01", refPerRaw=f"{year}-01-01",
                 value=values[record["vectorId"]] + year - 1995)
            for year in range(1995, 2019)
        ]
    return cube, selected_vectors, selected_levels


def download(data):
    return patch.object(wds.subprocess, "check_output",
                        side_effect=[json.dumps(rows).encode() for rows in data])


class HistoryTest(TestCase):
    def test_bounded_capture_and_verified_offline_partition(self):
        with TemporaryDirectory() as temp:
            archive = Path(temp) / "history"
            with download(sample()) as curl:
                history.capture(archive)
                self.assertEqual(curl.call_count, 3)
                levels_call = curl.call_args.args[0][-1]
                self.assertIn("startRefPeriod=1995-01-01&endReferencePeriod=2018-01-01", levels_call)
            with patch.object(wds.subprocess, "check_output") as curl:
                panel = history.load(archive)
                curl.assert_not_called()
            self.assertEqual(set(panel), {"extraction", "construction", "manufacturing",
                                          "transportation", "other"})
            for series in panel.values():
                self.assertEqual(set(series), {str(y) for y in range(1995, 2019)})
            self.assertEqual({key: v["1995"] for key, v in panel.items()},
                             {"extraction": 200.0, "construction": 80.0, "manufacturing": 100.0,
                              "transportation": 120.0, "other": 300.0})
            self.assertEqual(panel["extraction"]["2018"], 246.0)
            self.assertEqual(panel["other"]["2018"], 208.0)
            self.assertTrue(all(type(v) is float for series in panel.values() for v in series.values()))
            raw = archive / "levels.json"
            raw.write_bytes(raw.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "fingerprint for levels"):
                history.load(archive)

    def test_rejects_invalid_members_and_amounts(self):
        for index, field, invalid, message in (
            (0, "value", 500, "positive remainder"),
            (1, "value", 190, "mining group"),
            (2, "value", 0, "positive investment"),
            (0, "refPer", "2019-01-01", "out-of-window"),
            (0, "scalarFactorCode", 3, "scale"),
        ):
            with self.subTest(index=index, field=field), TemporaryDirectory() as temp:
                cube, vectors, levels = sample()
                levels[index]["object"]["vectorDataPoint"][0][field] = invalid
                archive = Path(temp) / "history"
                with download((cube, vectors, levels)), self.assertRaisesRegex(ValueError, message):
                    history.capture(archive)
                self.assertFalse(archive.exists())

    def test_missing_year_and_moved_extraction_member(self):
        for change_parent, message in ((False, "incomplete historical slice"),
                                       (True, "industry hierarchy")):
            with self.subTest(change_parent=change_parent), TemporaryDirectory() as temp:
                cube, vectors, levels = sample()
                if change_parent:
                    members = cube[0]["object"]["dimension"][2]["member"]
                    next(row for row in members if row["memberId"] == 9)["parentMemberId"] = 1
                else:
                    levels[0]["object"]["vectorDataPoint"].pop(9)
                archive = Path(temp) / "history"
                with download((cube, vectors, levels)) as curl:
                    with self.assertRaisesRegex(ValueError, message):
                        history.capture(archive)
                    self.assertEqual(curl.call_count, 1 if change_parent else 3)
                self.assertFalse(archive.exists())
