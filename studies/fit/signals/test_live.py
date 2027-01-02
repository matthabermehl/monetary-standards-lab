"""Exercise the live operation with synthetic Canadian service responses only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import acquire, live, monitor
from .test_acquire import fake_calls, responses


class LiveTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "trial"
        for owner, name, value in (
            (acquire, "_today", date(2027, 1, 1)),
            (monitor, "_now", datetime.fromisoformat("2027-01-01T15:00:00+00:00")),
        ):
            clock = patch.object(owner, name, return_value=value)
            clock.start()
            self.addCleanup(clock.stop)

    def run_source(self, data):
        with patch("subprocess.check_output", side_effect=fake_calls(data)) as get:
            result = live.check(self.root, issue="2026Q3")
        self.assertEqual(get.call_count, 4)
        return result

    def test_issue_calendar(self):
        for day, expected in [
            ("2026-12-30", "2026Q3"), ("2026-12-31", "2026Q4"),
            ("2027-01-01", "2026Q4"), ("2027-03-30", "2026Q4"),
            ("2027-03-31", "2027Q1"), ("2027-06-30", "2027Q2"),
        ]:
            self.assertEqual(live.completed(date.fromisoformat(day)), expected)
        with patch("subprocess.check_output", side_effect=AssertionError), self.assertRaises(ValueError):
            live.check(self.root, issue="2027Q1")

    def test_new_bytes_new_values_and_reversion(self):
        data = responses()
        first = self.run_source(data)
        self.assertEqual((first["status"], first["issue"]), ("issued", "2026Q3"))
        original = Path(first["path"]).read_bytes()
        second = self.run_source(data)
        self.assertEqual(second["status"], "unchanged")
        self.assertEqual(second["capture"], first["capture"])
        self.assertNotEqual(second["retrieved_utc"], first["retrieved_utc"])
        data[0][0]["extra"] = "metadata update"
        metadata = self.run_source(data)
        self.assertEqual(metadata["status"], "unchanged")
        self.assertNotEqual(metadata["capture"], first["capture"])
        data[2][0]["vectorDataPoint"][-1]["value"] += 1
        revised = self.run_source(data)
        self.assertEqual((revised["status"], revised["records"]), ("revised", 2))
        self.assertEqual(len(list((self.root / "captures").iterdir())), 3)
        self.assertEqual(Path(first["path"]).read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.run_source(responses())
        self.assertEqual(monitor.status(self.root / "calls")["path"], revised["path"])

    def test_failure_never_reissues_last_forecast_and_retry_fetches(self):
        self.run_source(responses())
        incomplete = responses()
        incomplete[3][0]["vectorDataPoint"].pop()
        with self.assertRaises(ValueError):
            self.run_source(incomplete)
        failed = json.loads((self.root / "latest-check.json").read_text())
        self.assertEqual(failed["status"], "failed")
        self.assertNotIn("point", failed)
        self.assertEqual(self.run_source(responses())["status"], "unchanged")
        self.assertEqual(monitor.status(self.root / "calls")["records"], 1)

    def test_default_issue_and_late_release(self):
        data = responses()
        with patch.object(acquire, "_today", return_value=date(2026, 12, 30)):
            with patch("subprocess.check_output", side_effect=fake_calls(data)):
                first = live.check(self.root)
            self.assertEqual(first["issue"], "2026Q3")
            # A later vintage arrives with exactly the same published levels.
            data[0][0]["dimension"][-1]["member"][1]["memberNameEn"] = "September 01, 2026"
            for series in data[1]:
                series["SeriesTitleEn"] = series["SeriesTitleEn"].replace("August 28", "September 01")
            later = self.run_source(data)
            self.assertEqual((later["release"], later["status"]), ("2026-09-01", "revised"))
            self.assertEqual(later["changes"]["revised_levels"], {})
            self.assertNotEqual(first["capture"], later["capture"])

    def test_older_table_and_observation_updates_cannot_change_a_call(self):
        first = self.run_source(responses())
        for source in ("both", "cube", "one quarter", "one month"):
            with self.subTest(source=source):
                data = responses()
                older = "2026-11-02T08:30"
                data[2][0]["vectorDataPoint"][-1]["value"] += 1
                if source in {"both", "cube"}:
                    data[0][0]["releaseTime"] = older
                if source == "both":
                    for series in data[2]:
                        for point in series["vectorDataPoint"]:
                            point["releaseTime"] = older
                if source == "one quarter":
                    data[2][0]["vectorDataPoint"][-1]["releaseTime"] = older
                if source == "one month":
                    data[3][0]["vectorDataPoint"][-1]["releaseTime"] = "2026-07-19T08:30"
                with self.assertRaisesRegex(ValueError, "older source"):
                    self.run_source(data)
                self.assertEqual(monitor.status(self.root / "calls")["path"], first["path"])
                failed = json.loads((self.root / "latest-check.json").read_text())
                self.assertNotIn("point", failed)
                self.assertTrue(Path(failed["capture"]).exists())
        newer = responses()
        newer[0][0]["releaseTime"] = "2026-12-08T08:30"
        point = newer[2][0]["vectorDataPoint"][-1]
        point["releaseTime"] = "2026-12-08T08:30"
        self.assertEqual(self.run_source(newer)["status"], "unchanged")
        with self.assertRaisesRegex(ValueError, "older source"):
            self.run_source(responses())
        point["value"] += 1
        point["releaseTime"] = "2026-12-08T09:30"
        revised = self.run_source(newer)
        self.assertEqual((revised["status"], revised["records"]), ("revised", 2))

    def test_offset_changes_and_toronto_fall_back(self):
        data = responses()
        cpi = data[3][0]["vectorDataPoint"][0]
        cpi["releaseTime"] = "2019-09-08T08:30"
        self.run_source(data)
        cpi["releaseTime"] = "2019-09-09T12:30Z"
        data[0][0]["releaseTime"] = "2026-12-07T13:30Z"
        data[2][0]["vectorDataPoint"][-1]["releaseTime"] = "2026-12-07T08:30-05:00"
        self.assertEqual(self.run_source(data)["status"], "unchanged")
        cpi["releaseTime"] = "2019-09-09T08:29"
        with self.assertRaisesRegex(ValueError, "older source"):
            self.run_source(data)
        # An unqualified 01:50 denotes the first occurrence. The second 01:10
        # in Toronto is 20 minutes later and requires an explicit offset.
        cpi["releaseTime"] = "2019-11-03T01:50"
        self.assertEqual(self.run_source(data)["status"], "unchanged")
        cpi["releaseTime"] = "2019-11-03T01:10-05:00"
        self.assertEqual(self.run_source(data)["status"], "unchanged")
        cpi["releaseTime"] = "2019-11-03T01:59-04:00"
        with self.assertRaisesRegex(ValueError, "older source"):
            self.run_source(data)
        self.assertEqual(monitor.status(self.root / "calls")["records"], 1)

    def test_overlap_and_separate_evidence(self):
        source = self.run_source(responses())["capture"]
        trial = self.root.parent / "concurrent"
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: live.check(trial, issue="2026Q3", replay=source), range(5)))
        self.assertCountEqual([r["status"] for r in results], ["issued"] + ["unchanged"] * 4)
        self.assertEqual(len(list((trial / "checks").glob("*.json"))), 5)
        self.assertEqual(len(list((trial / "captures").iterdir())), 1)

    def test_replay_cli_and_tamper(self):
        first = self.run_source(responses())
        root = self.root.parent / "replay"

        def cli(quarter):
            args = ["live", str(root), "--replay", first["capture"], "--issue", quarter]
            with patch.object(sys, "argv", args), redirect_stdout(StringIO()) as output:
                live.main()
                return json.loads(output.getvalue())

        result = cli("2026Q3")
        self.assertEqual(result["point"], first["point"])
        self.assertEqual(result["mode"], "replay")
        self.assertEqual(result["retrieved_utc"], first["retrieved_utc"])
        self.assertEqual(cli("2026Q3")["status"], "unchanged")
        with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit):
            cli("2019Q3")
        self.assertIn("differs from requested issue", err.getvalue())
        (Path(first["capture"]) / "wds/cpi.json").write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_source(responses())
