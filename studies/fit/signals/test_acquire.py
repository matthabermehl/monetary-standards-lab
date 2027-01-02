"""Synthetic WDS responses, including a later vintage and a historical repost."""
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from evidence.ingest.metadata import coordinate
from studies.fit.canada import panel
from studies.fit.rolling import targets
from studies.fit.yearahead import issue
from . import acquire


def responses():
    def dim(position, members):
        return dict(dimensionPositionId=position, member=[
            dict(memberId=k, memberNameEn=label) for k, label in members
        ])

    def cube(pid, freq, *dimensions):
        return dict(responseStatusCode=0, productId=str(pid), frequencyCode=freq,
                    dimension=list(dimensions), releaseTime="2026-12-07T08:30")

    vol = cube(panel.VINTAGE, 9, dim(1, [(1, "Canada")]), dim(2, [(1, "Chained (2017) dollars")]),
               dim(3, [(1, panel.ANNUAL)]), dim(4, targets.MEMBERS.values()),
               dim(5, [(40, "November 30, 2026"), (36, "August 28, 2026"),
                       (38, "August 01, 2026"), (32, "May 29, 2026")]))
    vol["dimension"][-1]["dimensionNameEn"] = "Release"
    vol["footnote"] = [dict(footnoteId=2, link=dict(dimensionPositionId=2, memberId=1),
                            footnotesEn=f"{panel.MARKER} {panel.NEXT_BASE} "
                            "All other vintages of release dates are in chained (2017) dollar.")]
    cpi = cube(18100004, 6, dim(1, [(2, "Canada")]), dim(2, [(2, "All-items")]))
    cpi["cubeTitleEn"] = "Consumer Price Index, monthly, not seasonally adjusted"
    series, volumes, prices = [], [], []
    for i, k in enumerate(issue.CORE):
        price = k == "CPI"
        if price:
            s = panel.SERIES["cpi"]
        else:
            mid, label = targets.MEMBERS[k]
            s = panel.Spec(panel.VINTAGE, (1, 1, 1, mid, 36),
                           ("Canada", "Chained (2017) dollars", panel.ANNUAL, label, "August 28, 2026"))
        row = dict(responseStatusCode=0, productId=s.table, vectorId=s.vector or 100 + i,
                   coordinate=coordinate(s.members))
        series.append(dict(row, frequencyCode=s.frequency, memberUomCode=s.uom,
                           scalarFactorCode=s.scale, terminated=0, SeriesTitleEn=";".join(s.labels)))
        points = [
            dict(refPer=ref, frequencyCode=s.frequency, scalarFactorCode=s.scale, symbolCode=0,
                 securityLevelCode=0, statusCode=0, decimals=int(price), value=100 + j,
                 releaseTime="2026-07-20T08:30" if price else "2026-12-07T08:30")
            for j, ref in enumerate(panel.periods(s.frequency, 118))
        ]
        (prices if price else volumes).append(dict(row, vectorDataPoint=points))
    return [[vol, cpi], series, volumes, prices]


def fake_calls(rows):
    return [json.dumps([dict(status="SUCCESS", object=row) for row in batch]).encode() for batch in rows]


class CaptureTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "test"
        now = patch.object(acquire, "_today", return_value=date(2027, 1, 1))
        now.start()
        self.addCleanup(now.stop)

    def test_full_capture(self):
        with patch("subprocess.check_output", side_effect=fake_calls(responses())) as calls:
            data = acquire.capture("2026Q3", self.folder)
        self.assertIn("endReferencePeriod=2026-04-01", calls.call_args_list[2].args[0][-1])
        self.assertIn("endReferencePeriod=2026-06-01", calls.call_args_list[3].args[0][-1])
        self.assertEqual(data["release"], "2026-08-28")
        self.assertEqual(len(data["history"]), 118)
        self.assertEqual(data["history"]["2026Q2"]["CPI"], 452)
        self.assertEqual(issue.forecast(data)["target"], "2027Q3")
        with patch("subprocess.check_output", side_effect=AssertionError):
            self.assertEqual(acquire.replay(self.folder), data)
            with self.assertRaises(ValueError):
                acquire.capture("2026Q3", self.folder)
            path = self.folder / "snapshot.json"
            path.write_text("{}")
            with self.assertRaises(ValueError):
                acquire.replay(self.folder)

    def test_reject_bad_data(self):
        for change in (
            lambda r: r[0][0]["dimension"][-1]["member"].__delitem__(slice(1, 3)),
            lambda r: r[0][0]["dimension"][-1]["member"].append(r[0][0]["dimension"][-1]["member"][1]),
            lambda r: r[1][0].update(memberUomCode=999),
            lambda r: r[2][0].update(vectorId=r[2][1]["vectorId"]),
            lambda r: r[2][0]["vectorDataPoint"][-1].update(refPer="2026-07-01"),
            lambda r: r[2][0]["vectorDataPoint"][-1].update(scalarFactorCode=0),
            lambda r: r[3][0]["vectorDataPoint"].pop(),
            lambda r: r[3][0]["vectorDataPoint"][-1].update(refPer="2026-05-01"),
            lambda r: r[3][0]["vectorDataPoint"][-1].update(releaseTime="2026-10-01T08:30"),
        ):
            with self.subTest(line=change.__code__.co_firstlineno):
                rows = responses()
                change(rows)
                with patch("subprocess.check_output", side_effect=fake_calls(rows)), self.assertRaises(ValueError):
                    acquire.capture("2026Q3", self.folder)
                self.assertFalse(self.folder.exists())

    def test_reject_future_before_network(self):
        with patch("subprocess.check_output", side_effect=AssertionError), self.assertRaises(ValueError):
            acquire.capture("2027Q1", self.folder)

    def test_volumes_only_and_raw_input_fingerprint(self):
        rows = responses()
        rows[0].pop()
        rows[1].pop()
        with patch("subprocess.check_output", side_effect=fake_calls(rows[:3])):
            record = acquire.capture_volumes("2026Q3", self.folder)
        self.assertNotIn("CPI", record["history"]["1997Q1"])
        self.assertEqual(acquire.replay_volumes(self.folder), record)
        with self.assertRaises(ValueError):
            acquire.replay(self.folder)
        raw = self.folder / "wds/volumes.json"
        raw.write_bytes(raw.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            acquire.replay_volumes(self.folder)

    def test_archive_required_for_later_cpi_repost(self):
        from studies.fit.cpi.archive import Month
        rows = responses()
        points = rows[3][0]["vectorDataPoint"]
        points[-1]["releaseTime"] = "2026-12-14T08:30"
        publication = date(2026, 7, 20)
        records = {p["refPer"][:7]: Month(10 * p["value"], publication) for p in points}
        with patch("subprocess.check_output", side_effect=fake_calls(rows)), patch(
                "studies.fit.signals.prices.months", return_value=records):
            data = acquire.capture("2026Q3", self.folder, prices=self.folder.parent)
        self.assertEqual(acquire.replay(self.folder), data)
        with patch("studies.fit.signals.prices.months", return_value=records):
            records["1997-01"] = Month(1100, publication)
            with self.assertRaisesRegex(ValueError, "disagree"):
                acquire.replay(self.folder, prices=self.folder.parent)
        path = self.folder / "monthly_dates.json"
        path.write_text(path.read_text().replace("2026-07-20", "2026-07-21"))
        with self.assertRaisesRegex(ValueError, "manifest"):
            acquire.replay(self.folder)

    def test_release_uses_toronto_day_for_aware_timestamps(self):
        rows = responses()
        last = rows[3][0]["vectorDataPoint"][-1]
        last["releaseTime"] = "2026-09-30T23:30-07:00"
        with patch("subprocess.check_output", side_effect=fake_calls(rows)), self.assertRaisesRegex(
                ValueError, "eligible release"):
            acquire.capture("2026Q3", self.folder)
        last["releaseTime"] = "2026-10-01T01:00Z"
        with patch("subprocess.check_output", side_effect=fake_calls(rows)):
            data = acquire.capture("2026Q3", self.folder)
        self.assertEqual(data["release"], "2026-09-30")
        self.assertEqual(acquire.replay(self.folder), data)
