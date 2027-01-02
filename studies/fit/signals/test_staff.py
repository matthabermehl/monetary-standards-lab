"""Synthetic tests for the crisis staff replay."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from studies.fit.rolling import bank
from studies.fit.signals import staff


def fixture():
    issue = "2007Q1"
    code = "SWP-GDP" + issue
    data = [{"d": bank.quarter_end(ref).isoformat(), code: {"v": str(100 + i)}}
            for i, ref in enumerate(bank.quarters("1997Q1", "2008Q1"))]
    data[-5][code]["v"] = "200"
    data[-1][code]["v"] = "190"
    return {"seriesDetail": {code: {"dateFormat": "quarterly",
                                    "label": "GDP - Staff Projection 2007Q1"}},
            "observations": data}


class StaffTest(unittest.TestCase):
    def test_two_forecast_legs_and_direct_regression(self):
        raw = json.dumps(fixture())
        result = staff.read(raw, "2007Q1")
        self.assertAlmostEqual(result["staff"], -5)
        self.assertEqual(max(result["history"]), "2006Q4")
        self.assertEqual(result["target"], "2008Q1")
        y = 400 / np.arange(100., 136.)
        self.assertAlmostEqual(result["mean"], y.mean())
        self.assertAlmostEqual(result["persist"], 400 / 135)
        slope, intercept = np.polyfit(y[:-5], y[5:], 1)
        self.assertAlmostEqual(result["ar"], intercept + slope * y[-1])
        self.assertAlmostEqual(result["own"], intercept + slope * (y[:-5].mean() + y[-1]) / 2)
        changed = fixture()
        changed["observations"][-1]["SWP-GDP2007Q1"]["v"] = "210"
        other = staff.read(json.dumps(changed), "2007Q1")
        self.assertAlmostEqual(other.pop("staff"), 5)
        result.pop("staff")
        self.assertEqual(result, other)

    def test_reject_wrong_vintage_missing_level_future_actual_or_forecast(self):
        with self.assertRaises(ValueError):
            staff.read(json.dumps(fixture()), "2007Q2")
        for index in (0, -6, -5, -1):
            data = fixture()
            del data["observations"][index]
            with self.assertRaises(ValueError):
                staff.read(json.dumps(data), "2007Q1")
        data = fixture()
        data["observations"][-1]["d"] = "2008-06-30"
        with self.assertRaises(ValueError):
            staff.read(json.dumps(data), "2007Q1")
        with self.assertRaises(ValueError):
            staff.request("2010Q1")
        self.assertTrue(staff.request("2009Q4").endswith("end_date=2010-12-31"))

    def test_replay_receipt_and_release_timing(self):
        with TemporaryDirectory() as tmp, patch.object(staff, "ISSUES", ("2007Q1",)), \
                patch.object(staff.subprocess, "check_output", return_value=json.dumps(fixture()).encode()):
            folder = Path(tmp) / "bank"
            staff.capture(folder)
            panel = staff.load(folder)
            with self.assertRaisesRegex(ValueError, "release"):
                staff.score(panel, {"2008Q1": ("2008-03-31", -5.)})
            with self.assertRaisesRegex(ValueError, "release"):
                staff.score(panel, {"2008Q1": ("2008-05-30", -5.), "2006Q4": ("2007-04-01", 2.)})
            rows, scores = staff.score(panel, {"2008Q1": ("2008-05-30", -4.)})
            self.assertEqual(rows[0]["issue_end"], "2007-03-31")
            self.assertEqual(scores["crisis"]["staff"]["caught"], 1)
            self.assertAlmostEqual(scores["crisis"]["staff"]["bias"], -1)
            self.assertEqual(scores["crisis"]["persist"]["direction"]["correct"], 0)
            self.assertEqual(scores["crisis"]["staff"]["adjacent"]["all"]["n"], 0)
            (folder / "2007Q1.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "identity"):
                staff.load(folder)


if __name__ == "__main__":
    unittest.main()
