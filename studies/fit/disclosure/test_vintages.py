"""Synthetic checks for the archive comparison."""
import unittest

from studies.fit.disclosure import vintages


class RevisionTests(unittest.TestCase):
    def test_rebasing_changes_no_rates(self):
        old = [dict.fromkeys(vintages.REAL, 100 + i) for i in range(17)]
        new = [{k: value * 2 for k, value in row.items()} for row in old]
        new.append(dict.fromkeys(vintages.REAL, 600))
        rows = vintages.compare("2001-05-01", old, "2001-08-01", new)
        self.assertEqual(len(rows), 13 * 8)
        self.assertEqual(max(x["target"] for x in rows), "2001Q1")
        self.assertTrue(all(x["revision"] == 0 for x in rows))

    def test_updated_base_and_endpoint(self):
        old = [dict.fromkeys(vintages.REAL, 100) for _ in range(17)]
        new = [r.copy() for r in old] + [old[-1].copy()]
        old[16]["Y"] = 102
        new[12]["Y"] = 200
        new[16]["Y"] = 208
        rows = vintages.compare("2001-05-01", old, "2001-08-01", new)
        recent, = [r for r in rows if r["age"] == 1 and r["series"] == "Y"]
        self.assertEqual(recent["issue"], "2000Q1")
        self.assertAlmostEqual(recent["revision"], 2)
        self.assertEqual(len(vintages.events(rows)), 8)
        self.assertEqual(sum(r["major"] for r in vintages.events(rows)), 1)

    def test_wrong_or_skipped_edition(self):
        with self.assertRaisesRegex(ValueError, "publication quarter"):
            vintages.compare("2001-05-01", [{}]*17, "2001-11-01", [{}]*18)
        with self.assertRaisesRegex(ValueError, "consecutive"):
            vintages.compare("2001-05-01", [{}]*17, "2001-11-01", [{}]*19)

    def test_matched_window(self):
        rows = [dict(previous_release="2000-08-01", release="2000-12-01", series="Y",
                     target=vintages.targets.quarter(14-age), age=age, revision=0)
                for age in range(1, 14)]
        rows[0]["revision"] = 1.5
        rows[1]["revision"] = -1.5
        rows[-1]["revision"] = -5
        event, = vintages.events(rows)
        self.assertEqual((event["mean_revision"], event["mean_abs"], event["major"]), (0, 0.25, 1))
        self.assertEqual(event["cadence"], 1)  # Q3 accounts can appear in December
        self.assertEqual(event["changed"], 2)
        broad, = vintages.breadth(rows)
        self.assertEqual((broad["large"], broad["older_large"]), (3, 1))
        rows[0]["revision"] = 1.49
        self.assertEqual(vintages.events(rows)[0]["major"], 0)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            vintages.events(rows[1:])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            vintages.events(rows[1:] + [rows[1]])

    def test_predictions_only_use_previous_releases(self):
        rows = [dict(series="Y", previous_release=str(i-1), release=str(i),
                     latest_prior=vintages.targets.quarter(i+2), cadence=int(i%4 == 3),
                     mean_revision=1 if i%4 == 3 else 0, mean_abs=1 if i%4 == 3 else 0,
                     major=int(i%4 == 3)) for i in range(16)]
        pooled, calendar = vintages.predict(rows)[-2:]
        self.assertEqual(calendar["as_of"], "14")
        self.assertEqual(calendar["n"], 3)
        self.assertEqual(calendar["magnitude"], 1)
        self.assertEqual(calendar["probability"], 3.5/4)
        self.assertEqual(pooled["magnitude"], 3/15)
        rows[-1].update(mean_abs=999, mean_revision=-999, major=0, cadence=0)
        changed = vintages.predict(rows)[-1]
        for key in ("fall", "magnitude", "signed", "probability"):
            self.assertEqual(calendar[key], changed[key])
        with self.assertRaisesRegex(ValueError, "nonconsecutive"):
            vintages.predict(rows[:5] + rows[6:])

    def test_extension_only_counts_common_targets(self):
        rates = {"2015-09-01": {"1996Q3": 1, "1997Q1": 3},
                 "2015-12-01": {"1962Q1": 4, "1997Q1": 2}}
        row, = vintages.older_changes(rates)
        self.assertEqual((row["issue"], row["target"], row["revision"]), ("1996Q1", "1997Q1", -1))
        self.assertEqual(row["age"], 74)
        with self.assertRaisesRegex(ValueError, "base"):
            vintages.growth([{"Y": 10}]*10, 3, "Y")
