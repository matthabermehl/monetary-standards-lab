"""Synthetic checks for release timing and training/development separation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from studies.fit.origins.score import load_vintages, replay


CALENDAR = {"train": [1997, 2014], "development": [2015, 2019]}
HEADER = "series,quarter,released_on,growth_pct\n"
TRAIN = "".join(
    f"C,{year}-Q{quarter},2015-02-27,{(year - 2009) * 4 + quarter}\n"
    for year in range(2009, 2015) for quarter in range(1, 5)
)
DEVELOPMENT = (
    "C,2015-Q1,2015-05-15,90\n"
    "C,2015-Q2,2015-08-31,27\n"
    "C,2015-Q2,2015-11-30,500\n"
    "C,2016-Q1,2016-05-31,33\n"
)


def run_fixture(csv):
    return replay(load_vintages(csv.encode(), CALENDAR), CALENDAR)


def find_row(result, origin, horizon, series="C"):
    return next(
        row for row in result["forecasts"]
        if (row["series"], row["origin"], row["horizon"]) == (series, origin, horizon)
    )


class OriginTests(unittest.TestCase):
    def test_public_entry_with_stale_state_first_release_and_training_intervals(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "synthetic.csv"
            fixture.write_text(HEADER + TRAIN + DEVELOPMENT, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "studies.fit.origins.score", str(fixture)],
                check=True, capture_output=True, text=True,
            )
        result = json.loads(proc.stdout)
        row = find_row(result, "2015-Q1", 1)
        self.assertEqual(row["origin_cutoff"], "2015-05-15T23:59:59+00:00")
        self.assertEqual(row["state_quarter"], "2014-Q4")
        self.assertEqual(row["steps_from_state"], 2)
        self.assertEqual(row["target_value"], 27)
        self.assertEqual(row["target_available_at"], "2015-09-01T03:59:59+00:00")
        self.assertEqual(row["models"]["ar1"], {
            "forecast": 26, "interval_80": [26, 26], "error": -1, "covered": False,
        })
        self.assertEqual(row["models"]["persistence"], {
            "forecast": 24, "interval_80": [26, 26], "error": -3, "covered": False,
        })
        self.assertEqual(row["models"]["zero_growth"], {
            "forecast": 0, "interval_80": [5.1, 21.9], "error": -27, "covered": False,
        })
        long = find_row(result, "2015-Q1", 4)
        self.assertEqual(long["steps_from_state"], 5)
        self.assertEqual(long["models"]["ar1"]["forecast"], 29)

    def test_future_vintage_cannot_change_frozen_fit_or_early_forecast(self):
        original = run_fixture(HEADER + TRAIN + DEVELOPMENT)
        after = run_fixture(
            HEADER + TRAIN + DEVELOPMENT + "C,2014-Q4,2015-05-29,99999999999\n"
        )
        self.assertEqual(original["training"], after["training"])
        self.assertEqual(find_row(original, "2015-Q1", 1), find_row(after, "2015-Q1", 1))

    def test_coverage_failures_remain_in_denominator(self):
        result = run_fixture(HEADER + TRAIN + DEVELOPMENT)
        self.assertEqual(len(result["forecasts"]), 80)
        self.assertEqual(find_row(result, "2019-Q3", 1)["score_status"], "target_unavailable")
        self.assertEqual(find_row(result, "2019-Q4", 1)["score_status"], "outside_development")
        self.assertEqual(
            find_row(result, "2015-Q1", 1, series="Y")["score_status"], "origin_state_unavailable"
        )
        score = next(s for s in result["scores"] if (s["series"], s["horizon"]) == ("C", 1))
        self.assertEqual(score["origin_count"], sum(score["statuses"].values()))
        self.assertEqual(score["paired_count"], 2)
        self.assertEqual(score["models"]["ar1"]["interval_80_count"], 2)
        self.assertEqual(score["models"]["ar1"]["interval_80_coverage"], 0)

    def test_schema_chronology_and_embargo_fail_closed(self):
        cases = (
            (DEVELOPMENT + DEVELOPMENT, "duplicate dated observation"),
            ("C,2015-Q1,2015-03-30,30\n", "invalid observation release chronology"),
            ("C,2019-Q4,2020-02-28,30\n", "release outside the development archive"),
            ("Y,2022-Q1,2022-05-31,30\n", "reference quarter outside"),
            ("Y,2019-Q1,2019-05-31,NaN\n", "growth is not a finite decimal"),
        )
        for csv, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                run_fixture(HEADER + csv)

    def test_sparse_training_and_missing_first_target_are_distinct(self):
        result = run_fixture(HEADER + "C,2014-Q4,2015-02-27,1\n" + DEVELOPMENT)
        self.assertEqual(result["training"]["C"]["fit"]["status"], "insufficient_training_pairs")
        self.assertEqual(find_row(result, "2015-Q1", 1)["score_status"], "ar1_unfitted")
        result = run_fixture(HEADER + TRAIN + "C,2015-Q2,2015-08-31,\nC,2015-Q2,2015-11-30,7\n")
        self.assertEqual(find_row(result, "2015-Q1", 1)["score_status"], "target_unavailable")
