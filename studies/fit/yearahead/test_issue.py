import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from . import issue
from .model import ALL, KEYS
from studies.fit.rolling.targets import quarter


def snapshot():
    history = {quarter(t): {k: 100 + (i + 1) * t for i, k in enumerate(KEYS)} for t in range(72)}
    return dict(
        issue="2015Q1",
        as_of="2015-03-31",
        source="synthetic",
        release="2015-03-03",
        history=history,
    )


class IssueTest(unittest.TestCase):
    def test_single_snapshot_cli(self):
        data = snapshot()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(json.dumps(data))
            run = subprocess.run(
                [sys.executable, "-B", "-m", "studies.fit.yearahead.issue", str(path)],
                capture_output=True,
                text=True,
                check=True,
            )
        row = json.loads(run.stdout)
        self.assertEqual(row["target"], "2016Q1")
        self.assertEqual(row["target_end"], "2016-03-31")
        for k in ("issue", "source", "as_of", "release"):
            self.assertEqual(row[k], data[k])
        self.assertEqual(row["watch"]["reference"], "2014Q4")
        self.assertTrue(row["watch"]["checks"])
        point = row["point"]
        self.assertEqual(set(point), set(ALL))
        self.assertAlmostEqual(point["Y"], sum(400 / (100 + t) for t in range(68)) / 68)
        self.assertAlmostEqual(point["GI"], sum(2400 / (100 + 6 * t) for t in range(48, 68)) / 20)
        self.assertEqual(point["CPI"], 2)
        self.assertEqual(point["gap"], point["C"] - point["Y"])
        self.assertEqual(row["specification"]["M"], "linked")
        for k in ALL:
            band = row["proxy_ranges"][k]
            self.assertEqual((band["seed_n"], band["resolved_n"]), (44, 0))
            self.assertLessEqual(band["lo95"], band["lo80"])
            self.assertLessEqual(band["lo80"], point[k])
            self.assertLessEqual(point[k], band["hi80"])
            self.assertLessEqual(band["hi80"], band["hi95"])

    def test_prospective_issue_synthetic_only(self):
        data = snapshot()
        training = issue.forecast(data)
        data.update(issue="2025Q1", as_of="2025-03-31", release="2025-02-28")
        for t in range(72, 112):
            data["history"][quarter(t)] = {k: 100 + t for k in KEYS}
        row = issue.forecast(data)
        self.assertIn("unvalidated", row["scope"])
        self.assertEqual(row["target"], "2026Q1")
        self.assertEqual(row["watch"]["reference"], "2024Q4")
        for k, band in row["proxy_ranges"].items():
            self.assertEqual(band["resolved_n"], 0)
            self.assertEqual(band["pooled95"], training["proxy_ranges"][k]["pooled95"])

    def test_dated_snapshot(self):
        data = snapshot()
        for field, bad in (
            ("issue", "2015Q0"),
            ("issue", "2015Q2"),
            ("issue", "2014Q4"),
            ("issue", None),
            ("as_of", "2015-03-30"),
            ("source", " "),
            ("release", "2014-12-31"),
            ("release", "2015-04-01"),
            ("release", "2015-02-29"),
            ("release", None),
            ("actual", {}),
            ("staff", {}),
            ("past_errors", []),
        ):
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                issue.forecast({**data, field: bad})

    def test_exact_public_history(self):
        data = snapshot()
        history = data["history"]
        for q in ("2015Q1", "2015Q2", "2001Q5"):
            with self.assertRaises(ValueError):
                issue.forecast(dict(data, history={**history, q: history["1997Q1"]}))
        for bad in (0, -1, True, "100", None, float("nan"), float("inf")):
            history["1997Q1"]["Y"] = bad
            with self.assertRaises(ValueError):
                issue.forecast(data)
        history["1997Q1"] = dict(history["1997Q2"], FX=1)
        with self.assertRaises(ValueError):
            issue.forecast(data)
        del history["1997Q1"]
        with self.assertRaises(ValueError):
            issue.forecast(data)

    def test_duplicate_json_keys(self):
        for raw in ('{"issue":1,"issue":2}', '{"history":{"1997Q1":{"C":1,"C":2}}}'):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                issue.parse(raw)
