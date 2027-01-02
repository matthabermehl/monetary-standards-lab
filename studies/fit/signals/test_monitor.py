import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studies.fit.yearahead import issue
from studies.fit.yearahead.test_issue import snapshot
from . import monitor


class MonitorTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.archive = Path(folder.name) / "archive"

    def at(self, timestamp):
        return patch.object(monitor, "_now", return_value=datetime.fromisoformat(timestamp))

    def test_pre_release_then_pending_then_issued(self):
        data = snapshot()
        with self.at("2015-03-03T01:00:00+00:00"):  # still March 2 in Ottawa
            with self.assertRaisesRegex(ValueError, "future release"):
                monitor.record(data, self.archive)
            self.assertEqual(monitor.status(self.archive)["status"], "empty")
        with self.at("2015-03-03T17:00:00+00:00"):
            early = monitor.record(data, self.archive)
            self.assertEqual(early["status"], "pending")
            self.assertIsNone(json.loads(Path(early["path"]).read_text())["forecast"])
            self.assertEqual(monitor.record(data, self.archive)["status"], "unchanged")
        with self.at("2015-03-31T19:00:00+00:00"):
            self.assertEqual(monitor.status(self.archive)["status"], "pending")
            call = monitor.record(data, self.archive)
            self.assertEqual((call["status"], call["timing"]), ("issued", "on_date"))
            self.assertNotEqual(call["path"], early["path"])
            self.assertEqual(call["records"], 2)
            self.assertEqual(call["checks"]["quarterly"]["review_by"], "2015-03-31")
        with self.at("2015-04-01T17:00:00+00:00"):
            current = monitor.status(self.archive)
            self.assertEqual(current["checks"]["monthly"]["review_by"], "2015-04-30")
            self.assertEqual(current["checks"]["quarterly"]["review_by"], "2015-06-30")
            self.assertEqual(current["checks"]["annual"]["review_by"], "2015-12-31")

    def test_revision_replay_stale_and_new_target(self):
        data = snapshot()
        original = monitor.record(data, self.archive)
        self.assertEqual(original["timing"], "after_as_of")
        path = Path(original["path"])
        raw = path.read_bytes()
        saved = json.loads(raw)
        self.assertEqual(saved["snapshot"], data)
        self.assertEqual(saved["forecast"], issue.forecast(data))
        self.assertGreater(saved["observed_at"][:10], data["as_of"])
        changed = snapshot()
        changed["history"]["2014Q4"]["Y"] += 10
        changed["release"] = "2015-03-12"
        revised = monitor.record(changed, self.archive)
        self.assertEqual(revised["status"], "revised")
        self.assertEqual(revised["changes"]["revised_levels"], {"Y": 1})
        self.assertAlmostEqual(revised["changes"]["point_delta_pp"]["Y"], 1000 / 167 / 68)
        self.assertEqual(monitor.record(data, self.archive)["status"], "unchanged")
        self.assertEqual(monitor.status(self.archive)["path"], revised["path"])
        with self.assertRaisesRegex(ValueError, "older"):
            monitor.record(dict(data, source="unseen"), self.archive)
        changed.update(issue="2015Q2", release="2015-06-01", as_of="2015-06-30")
        changed["history"]["2015Q1"] = changed["history"]["2014Q4"].copy()
        new = monitor.record(changed, self.archive)
        self.assertEqual(new["status"], "issued")
        self.assertEqual(new["changes"]["comparison"], "different_target")
        self.assertEqual(new["changes"]["added_quarters"], ["2015Q1"])
        with self.assertRaisesRegex(ValueError, "older"):
            monitor.record(dict(data, release="2015-03-14"), self.archive)
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(monitor.status(self.archive)["records"], 3)

    def test_incomplete_or_nonfinite_update_never_replaces_a_call(self):
        data = snapshot()
        first = monitor.record(data, self.archive)
        del data["history"]["2014Q4"]
        with self.assertRaisesRegex(ValueError, "contiguous"):
            monitor.record(data, self.archive)
        data = snapshot()
        data["history"]["2014Q4"]["B"] = float("nan")
        with self.assertRaises(ValueError):
            monitor.record(data, self.archive)
        current = monitor.status(self.archive)
        self.assertEqual((current["records"], current["path"]), (1, first["path"]))

    def test_staged_revision_and_clock_order(self):
        data = snapshot()
        updated = dict(data, release="2015-03-23")
        with self.at("2015-03-24T15:00:00+00:00"):
            original = monitor.record(data, self.archive)
            monitor.record(updated, self.archive)
        with self.at("2015-03-23T15:00:00+00:00"):
            with self.assertRaisesRegex(ValueError, "clock"):
                monitor.record(updated, self.archive)
        with self.at("2015-03-31T15:00:00+00:00"):
            stale = monitor.record(data, self.archive)
            self.assertEqual(stale["duplicate_of"], original["path"])
            self.assertTrue(stale["ready_to_issue"])
            self.assertIsNone(stale["latest_call"])
            latest = monitor.record(updated, self.archive)
            self.assertEqual(latest["release"], "2015-03-23")
            self.assertEqual((latest["records"], latest["status"]), (3, "issued"))

    def test_concurrent_check(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: monitor.record(snapshot(), self.archive), range(8)))
        self.assertCountEqual([r["status"] for r in responses], ["issued"] + ["unchanged"] * 7)
        self.assertEqual(monitor.status(self.archive)["records"], 1)
        revisions = [dict(snapshot(), source=f"revision {i}") for i in range(4)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda data: monitor.record(data, self.archive), revisions))
        self.assertEqual({r["status"] for r in responses}, {"revised"})
        saved = [json.loads(Path(r["path"]).read_text()) for r in responses]
        self.assertCountEqual([row["snapshot"] for row in saved], revisions)
        self.assertEqual(monitor.status(self.archive)["records"], 5)

    def test_failed_write_and_unreadable_record(self):
        with patch.object(monitor.os, "link", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                monitor.record(snapshot(), self.archive)
        self.assertEqual(monitor.status(self.archive)["records"], 0)
        broken = self.archive / "call-00000001.json"
        broken.write_text("{")
        with self.assertRaises(ValueError):
            monitor.record(snapshot(), self.archive)
        self.assertEqual(broken.read_text(), "{")

    def test_cli_and_duplicate_keys(self):
        path = self.archive.parent / "data.json"
        args = [sys.executable, "-B", "-m", "studies.fit.signals.monitor", str(self.archive)]
        path.write_text('{"issue":"2015Q1","issue":"2015Q2"}')
        result = subprocess.run([*args, str(path)], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate", result.stderr)
        path.write_text(json.dumps(snapshot()))
        result = json.loads(subprocess.check_output([*args, str(path)]))
        self.assertEqual(result["status"], "issued")
        self.assertEqual(json.loads(subprocess.check_output(args))["path"], result["path"])
