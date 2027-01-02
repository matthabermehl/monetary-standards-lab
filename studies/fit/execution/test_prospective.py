import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import prospective as p


class Prospective(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.live = self.out / "source"

    def poll(self, when):
        with patch.object(p, "now", return_value=datetime.fromisoformat(when).astimezone(timezone.utc)):
            return p.poll(self.live, self.out)

    def test_no_backfill(self):
        with patch.object(p, "notice", side_effect=AssertionError):
            self.assertEqual(self.poll("2027-11-30T00:00:00-05:00")["status"], "missed")
            with self.assertRaisesRegex(ValueError, "clock precedes"):
                self.poll("2027-11-29T23:59:59-05:00")

    def test_pending(self):
        self.assertEqual(self.poll("2027-09-30T02:00:00+00:00")["status"], "pending")
        self.assertFalse((self.out / "forecast").exists())

    def test_missing_or_late_observation(self):
        self.poll("2027-01-02T13:00:00+00:00")
        self.assertEqual(self.poll("2027-10-01T14:00:00+00:00")["status"], "pending")
        self.assertTrue(self.poll("2027-11-09T14:00:00+00:00")["check_live_path"])
        self.assertFalse((self.out / "missed").exists())
        self.assertEqual(self.poll("2027-11-30T14:00:00+00:00")["status"], "missed")
        with patch.object(p.monitor, "_read", return_value=[(None, dict(
                forecast=True, snapshot=dict(issue="2027Q3"), observed_at="2027-11-09T05:00:00+00:00"))]):
            self.assertIsNone(p.september(self.live, self.out))

    def test_lock_and_changed_evidence(self):
        self.poll("2027-01-02T13:00:00+00:00")
        with patch.object(p, "CLOSE", date(2027, 12, 1)), self.assertRaisesRegex(ValueError, "rule changed"):
            self.poll("2027-10-01T14:00:00+00:00")
        (self.out / "protocol/record.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed receipt"):
            self.poll("2027-10-01T14:00:00+00:00")

    def test_calendar_and_early_release(self):
        page = b"<tr><td>2027-11-30</td><td>Gross domestic product, income and expenditure - third quarter 2027</td></tr>"
        with patch.object(p, "fetch", return_value=page), patch.object(
                p.wds, "capture", return_value={"cubeEndDate": "2027-07-01", "releaseTime": "2027-11-15"}
        ), patch.object(p, "check_times"):

            self.assertFalse(p.still_open(self.out))
        with patch.object(p, "fetch", return_value=page.replace(b"-30", b"-29")), self.assertRaisesRegex(
                ValueError, "schedule"):
            p.still_open(self.out)

    def test_one_entry_and_all_four_scores(self):
        snapshot = dict(issue="2027Q3", as_of="2027-09-30",
                        history={p.targets.quarter(i): {"Y": 100} for i in range(122)})
        page = ("Provincial and territorial economic accounts, 2026 Released: 2027-11-09 "
                "Real GDP – Canada 2026 -1.0%")
        self.poll("2027-10-01T14:00:00+00:00")
        self.assertEqual(self.poll("2027-11-09T13:00:00+00:00")["status"], "pending")
        with patch.object(p, "september", return_value={"timing": "after_as_of"}), patch.object(p, "notice", return_value=("url", page)), patch.object(
                p, "still_open", return_value=True), patch.object(p.acquire, "replay", return_value=snapshot):
            first = self.poll("2027-11-09T14:00:00+00:00")
        self.assertEqual(first["estimate"]["shift_pp"], -1)
        with self.assertRaisesRegex(ValueError, "clock precedes"):
            self.poll("2027-10-03T14:00:00+00:00")
        self.assertEqual(self.poll("2027-11-29T14:00:00+00:00"), first)
        levels = {f"2025Q{i}": 200 for i in range(1, 5)}
        levels.update({f"2026Q{i}": 200-2*i for i in range(1, 5)})
        with patch.object(p, "released", side_effect=[None, levels]) as get:
            self.assertTrue(self.poll("2027-11-30T14:00:00+00:00")["expired"])
            scored = self.poll("2027-12-01T14:00:00+00:00")
            self.assertEqual(self.poll("2027-12-02T14:00:00+00:00"), scored)
            self.assertEqual(get.call_count, 2)
        with self.assertRaisesRegex(ValueError, "clock precedes"):
            self.poll("2027-11-30T20:00:00+00:00")
        self.assertEqual(scored["forecast_sha256"], first["sha256"])
        self.assertEqual(len(scored["quarters"]), 4)
        self.assertAlmostEqual(scored["previous_mae_pp"], 2.5)
        self.assertAlmostEqual(scored["projected_mae_pp"], 1.5)

    def test_midnight(self):
        stage = self.out / "new"
        stage.mkdir()
        with patch.object(p, "now", side_effect=[datetime.fromisoformat(day) for day in
                  ("2027-11-29T23:59:59-05:00", "2027-11-30T00:00:00-05:00")]):
            with self.assertRaisesRegex(ValueError, "date changed"):
                p.publish(stage, self.out / "forecast", "issued", estimate={"as_of": "2027-11-29"})
        self.assertFalse((self.out / "forecast").exists())

    def test_later_daily_suffix(self):
        title = "Provincial and territorial economic accounts, 2026 Released: 2027-11-09 "
        page = (title + "Real GDP – Canada 2026 1.0%").encode()
        with patch.object(p, "fetch", side_effect=[b"other", b"other", page]):
            url, _ = p.notice(self.out)
        self.assertTrue(url.endswith("271109c-eng.htm"))
        with patch.object(p, "fetch", return_value=page.replace(b"2026", b"2025")):
            with self.assertRaisesRegex(ValueError, "wrong dated"):
                p.notice(self.out)

    def test_source_time(self):
        (self.out / "capture.json").write_text('{"current":{"retrieved_utc":"2027-11-09T13:00:00+00:00"}}')
        (self.out / "current.json").write_text(
            '[{"status":"SUCCESS","object":{"responseStatusCode":0,"releaseTime":"2027-11-09T08:30"}}]')
        with patch.object(p, "now", return_value=datetime.fromisoformat("2027-11-09T14:00:00+00:00")):
            with self.assertRaisesRegex(ValueError, "future publication"):
                p.check_times(self.out)
        with patch.object(p, "now", return_value=datetime.fromisoformat("2027-11-09T12:00:00+00:00")):
            with self.assertRaisesRegex(ValueError, "future retrieval"):
                p.check_times(self.out)
