"""Synthetic data exercise the original release window without a network dependency."""
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studies.fit.vintages import daily
from . import crisis


def series():
    start = daily.quarter_index("2003Q1")
    return {
        daily.quarter_label(start + i): (daily.quarter_end(start + i + 1).isoformat(), i / 10)
        for i in range(32)
    }


class CrisisTest(unittest.TestCase):
    def test_same_release_year_ago_denominator(self):
        info = crisis.inventory()[0]
        t = info.quarter
        label = "gross domestic product at market prices"
        levels = {t - 5: Decimal(80), t - 4: Decimal(100), t - 1: Decimal(95), t: Decimal(97)}
        table = daily.Table("chained_1997", {label: levels}, {label: {}})
        with (
            patch.object(daily, "source_bytes", return_value=("source.pdf", b"", "")),
            patch.object(crisis.subprocess, "check_output", return_value=b""),
            patch.object(daily, "parse_pdf", return_value=table),
        ):
            self.assertEqual(crisis.annual(info, None, False), ("2003Q1", "2003-05-30", -3))

    def test_five_steps_and_expanding_history(self):
        data = series()
        rows = crisis.replay(data)
        self.assertEqual(len(rows), 12)
        first, last = rows[0], rows[-1]
        self.assertEqual((first["issue"], first["target"]), ("2007Q1", "2008Q1"))
        self.assertEqual((first["mean"], first["persist"], first["fixed"], first["actual"]),
                         (0.75, 1.5, 2, 2))
        self.assertEqual((last["target"], last["n"], last["actual"]), ("2010Q4", 27, 3.1))
        # Even a large miss enters the running average only after publication.
        data["2008Q1"] = (data["2008Q1"][0], -19.0)
        altered = crisis.replay(data)
        self.assertEqual(altered[0]["actual"], -19)
        for i in range(5):
            self.assertEqual(altered[i]["mean"], rows[i]["mean"])
        self.assertAlmostEqual(altered[5]["mean"], rows[5]["mean"] - 1)

    def test_late_missing_or_duplicate_issue(self):
        data = series()
        data["2006Q4"] = ("2007-04-01", 1)
        with self.assertRaisesRegex(ValueError, "date"):
            crisis.replay(data)
        del data["2006Q4"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            crisis.replay(data)
        with (
            TemporaryDirectory() as folder,
            patch.object(crisis, "inventory", return_value=[None, None]),
            patch.object(crisis, "annual", return_value=("2003Q1", "2003-05-30", 1.5)),
        ):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                crisis.load(Path(folder))

    def test_changed_pdf_fails_before_parsing(self):
        info = crisis.inventory()[0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / info.cache_name
            path.parent.mkdir()
            path.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                crisis.load(Path(folder))

    def test_scores_separate_decline_and_deceleration(self):
        rows = crisis.replay(series())
        rows[0]["actual"] = -3
        metrics = crisis.score(rows)
        self.assertEqual(metrics["persist"]["direction"]["ties"], 12)
        fixed = metrics["fixed"]
        self.assertEqual((fixed["declines"], fixed["caught"], fixed["right"]), (1, 0, 11))
        self.assertEqual(fixed["adjacent"]["all"]["flat"], 11)
        self.assertAlmostEqual(fixed["mae"], (5 + 6.6) / 12)
        self.assertAlmostEqual(fixed["bias"], (5 - 6.6) / 12)
