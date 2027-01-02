"""Synthetic annual disclosure checks, including incorrect dates and benchmarks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.fit.disclosure import lead


class LeadTests(unittest.TestCase):
    def setUp(self):
        self.day = "2015-11-10"
        self.page = """Provincial and territorial economic accounts, 2014
            Released:&#160;2015-11-10
            Real GDP &#8211; Canada <b>2014</b> -1.3% (annual change)
            GDP Implicit Price Index – Canada 2014 7.1% (annual change)"""
        # Only calendar 2014 doubles, on a new price scale in the later edition.
        self.old = [{"Y": 10}] * 74
        self.new = [{"Y": 30}] * 68 + [{"Y": 60}] * 4 + [{"Y": 900}] * 3

    def test_edition_and_sign(self):
        self.assertEqual(lead.extract(self.page, self.day), -1.3)
        for bad in ("2015-11-09", "2016-11-10"):
            with self.assertRaises(ValueError):
                lead.extract(self.page, bad)
        for bad in (self.page * 2, self.page.replace("Canada", "Ontario"),
                    self.page.replace("2014</b>", "2013</b>")):
            with self.assertRaises(ValueError):
                lead.extract(bad, self.day)

    def test_price_scale_partial_year_and_calendar_averaging(self):
        row = lead.compare("2015-09-01", self.old, self.day, 100.0, "2015-12-01", self.new)
        self.assertEqual((row["calendar_year"], row["days"], row["before"], row["after"]),
                         (2014, 21, 0, 100))
        self.new[68] = {"Y": 30}
        self.new[64] = {"Y": 60}
        self.assertAlmostEqual(lead.annual(self.new, 2014), 40)  # 210 / 150

    def test_disclosure_strictly_between_adjacent_editions(self):
        for day, new in (("2015-09-01", self.new), ("2015-12-01", self.new),
                         (self.day, self.new[:-1]), (self.day, self.new + [{"Y": 1}])):
            with self.assertRaises(ValueError):
                lead.compare("2015-09-01", self.old, day, 0.0, "2015-12-01", new)

    def test_rounding_and_loss(self):
        same = lead.compare("2015-09-01", self.old, self.day, 0.0, "2015-12-01",
                            self.old + [{"Y": 10}])
        self.assertEqual(same["prior_error"], 0)
        bad = lead.compare("2015-09-01", self.old, self.day, -1.3, "2015-12-01", self.new)
        self.assertEqual((bad["prior_error"], bad["headline_error"]), (100, 101.3))
        self.assertEqual(lead.summary([same, bad])["losses"], 1)

    def test_shift_uses_only_disclosed_rates_and_preserves_eight_other_targets(self):
        old = [{"Y": 10000}] * 68 + [{"Y": 10124}] * 6
        new = [{"Y": 10000}] * 68 + [{"Y": 10154}] * 7
        result = lead.compare("2015-09-01", old, self.day, 1.5, "2015-12-01", new)
        self.assertEqual(result["shift"], 0.3)
        self.assertEqual([q["quarter"] for q in result["quarters"]],
                         ["2014Q1", "2014Q2", "2014Q3", "2014Q4"])
        self.assertAlmostEqual(result["window_prior"] - result["window_adjusted"], 0.1)
        for q in result["quarters"]:
            self.assertAlmostEqual(q["adjusted"], 1.54)
        changed = lead.compare("2015-09-01", old, self.day, 1.5, "2015-12-01", self.new)
        self.assertEqual([q["adjusted"] for q in result["quarters"]],
                         [q["adjusted"] for q in changed["quarters"]])

    def test_archive_round_trip_and_tamper(self):
        with TemporaryDirectory() as folder, patch.object(lead, "PAGES", ["151110a"]), \
                patch.object(lead.subprocess, "check_output", return_value=self.page.encode()):
            path = Path(folder) / "annual"
            self.assertEqual(lead.releases(path, capture=True), lead.releases(path))
            (path / "2015.htm").write_text(self.page.replace("-1.3", "1.3"))
            with self.assertRaisesRegex(ValueError, "changed source"):
                lead.releases(path)

    def test_historical_mean_excludes_current_revision(self):
        editions = {}
        records = []
        for year, change in [(2013, 1), (2014, 3), (2020, -4)]:
            end = (year-1997)*4
            editions[f"{year}-08-30"] = [{"Y": 100}] * (end+2)
            editions[f"{year}-11-30"] = [{"Y": 100}] * (end-4) + [{"Y": 100+change}] * 7
            records.append((f"{year}-11-08", 2.1, "synthetic"))
        report = lead.study(editions, records)
        self.assertAlmostEqual(report["events"][-1]["history_shift"], 2)
        self.assertAlmostEqual(report["summary"]["later"]["quarter_history_mae"], 6)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            lead.study(editions, records[::-1])
