"""Independent checks of the development window, vintages and statistics."""
import csv
import io
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from studies.fit.canada.panel import DATES
from studies.fit.growing.development import development


def label(i):
    return f"{1997 + i // 4}-Q{1 + i % 4}"


def fixture():
    rows = []
    for series, sign in (("C", 1), ("Y", -1)):
        for i in range(72, 91):
            first = DATES[i - 70]
            value = sign * (i - 71)
            if first != "2019-11-29":
                rows.append((series, label(i), "2019-11-29", i - 71))
            rows.append((series, label(i), first, value))
    prices = {label(i): 100 * 2.0 ** (i - 68) for i in range(68, 91)}
    return rows, prices


def run(rows, prices, histories):
    source = io.StringIO()
    writer = csv.writer(source)
    writer.writerow(("series", "quarter", "released_on", "growth_pct"))
    writer.writerows(rows)
    source.seek(0)
    with patch.object(Path, "open", return_value=source):
        return development(Path("synthetic.csv"), prices, histories)


def history(factor):
    return [
        SimpleNamespace(consumption=1.0 if i < 72 else factor, output=1.0,
                        price=8.0 if i >= 72 else 1.0)
        for i in range(91)
    ]


class DevelopmentTest(unittest.TestCase):
    def test_vintages_and_paired_sample_statistics(self):
        rows, prices = fixture()
        result = run(rows, prices, iter([history(2), history(3)]))
        self.assertEqual(result["quarters"], 19)
        self.assertEqual(result["first_release_days"]["2015-Q1"], "2015-05-29")
        self.assertEqual(result["first_release_days"]["2019-Q3"], "2019-11-29")
        observed = result["observed"]
        self.assertEqual(observed["C_mean"], 10)
        self.assertEqual(observed["Y_mean"], -10)
        self.assertAlmostEqual(observed["C_sd"], (95 / 3) ** .5)
        self.assertAlmostEqual(observed["C_minus_Y_sd"], 2 * (95 / 3) ** .5)
        self.assertEqual(observed["opposite_sign_frequency"], 1)
        self.assertAlmostEqual(observed["C_Y_correlation"], -1)
        self.assertEqual(observed["inflation_4q_mean"], 1500)
        self.assertEqual(observed["inflation_4q_sd"], 0)
        snapshot = result["observed_november_2019"]
        self.assertAlmostEqual(snapshot["Y_mean"], 8)
        self.assertAlmostEqual(snapshot["opposite_sign_frequency"], 1 / 19)

    def test_simulated_lags_and_distribution_across_histories(self):
        rows, prices = fixture()
        result = run(rows, prices, [history(2), history(3)])
        simulated = result["simulated"]
        self.assertAlmostEqual(simulated["C_mean"]["mean"], 150 / 19)
        self.assertAlmostEqual(simulated["C_mean"]["p05"], 105 / 19)
        self.assertAlmostEqual(simulated["C_mean"]["p95"], 195 / 19)
        self.assertAlmostEqual(simulated["inflation_4q_mean"]["mean"], 2800 / 19)
        self.assertAlmostEqual(result["simulated_mean_minus_observed"]["C_mean"], 150 / 19 - 10)
        self.assertEqual(simulated["C_Y_correlation"]["count"], 0)
        self.assertIsNone(simulated["C_Y_correlation"]["mean"])
        json.dumps(result, allow_nan=False)

    def test_missing_first_release_cannot_be_replaced_with_revision(self):
        rows, prices = fixture()
        rows.remove(("C", "2015-Q1", "2015-05-29", 1))
        with self.assertRaisesRegex(ValueError, "missing.*2015-Q1"):
            run(rows, prices, [history(2)])

    def test_missing_price_lag_or_history_raises(self):
        rows, prices = fixture()
        with self.assertRaisesRegex(ValueError, "through 2019-Q3"):
            run(rows, prices, [history(2)[:-1]])
        del prices["2014-Q1"]
        with self.assertRaisesRegex(ValueError, "2014-Q1"):
            run(rows, prices, [history(2)])

    def test_duplicate_and_impossible_release_raise(self):
        rows, prices = fixture()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run(rows + [rows[0]], prices, [history(2)])
        impossible = "C", "2015-Q1", "2015-03-03", 1
        with self.assertRaisesRegex(ValueError, "chronology"):
            run(rows + [impossible], prices, [history(2)])
