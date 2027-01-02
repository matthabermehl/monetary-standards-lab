"""Synthetic capital reports, dates and outturns."""
from datetime import date
from unittest import TestCase

from . import delivery as d


class DeliveryTest(TestCase):
    def test_only_same_stage_strictly_preclose_released_history(self):
        reports = [
            d.Report(date(y, 11, 30), date(y, 12, 31), 100, 40, 80)
            for y in (2015, 2016, 2017)
        ]
        results = {
            date(2015, 12, 31): (date(2016, 6, 1), 80),
            date(2016, 12, 31): (date(2017, 12, 1), 999),
            date(2017, 12, 31): (date(2018, 6, 1), 1000),
        }
        # The November estimate cannot use a December release.
        self.assertEqual(d.project(reports[-1], reports, results), 80)
        self.assertEqual(d.committed(reports[-1], reports, results), 80)
        with self.assertRaises(ValueError):
            d.carry(reports[-1], reports, results)
        results[date(2016, 12, 31)] = (date(2017, 11, 30), 110)
        self.assertEqual(d.carry(reports[-1], reports, results), 110)
        self.assertEqual(d.project(reports[-1], reports, results), 95)
        for day in (date(2015, 12, 31), date(2016, 1, 1)):
            with self.assertRaises(ValueError):
                d.Report(day, date(2015, 12, 31), 10)

    def test_scheduled_change_added_once(self):
        self.assertEqual(d.opening(80, 120, -30), 70)
        self.assertEqual(d.midyear(80, 120, 130, -30), 100)

    def test_expiry_supersession_and_local_weights(self):
        first = d.Call("Province", "health", date(2016, 2, 1), date(2017, 3, 31), 100, 120)
        second = d.Call("Province", "road", date(2016, 2, 1), date(2017, 3, 31), 300, 240)
        city = d.Call("City", "total", date(2016, 9, 1), date(2016, 12, 31), 10, 9)
        rows = [first, second, city]
        self.assertEqual(d.signal(rows, date(2016, 1, 31)), {})
        self.assertAlmostEqual(d.signal(rows, date(2016, 2, 1))["public_delivery"], 0)
        self.assertEqual(d.signal(rows, date(2016, 9, 30))["public_delivery_n"], 1)
        self.assertAlmostEqual(d.signal(rows, date(2016, 12, 31))["public_delivery"], -10)
        self.assertEqual(d.signal(rows, date(2017, 1, 1)), {})
        replacement = d.Call("Province", "health", date(2016, 9, 2), first.end, 100, 110)
        rows.append(replacement)
        self.assertAlmostEqual(d.signal(rows, date(2016, 9, 2))["public_delivery"], 0)
        with self.assertRaises(ValueError):
            d.signal(rows + [replacement], date(2016, 9, 30))

    def test_panel_does_not_resurrect_expired_or_future_calls(self):
        first = d.Call("City", "total", date(2015, 3, 31), date(2015, 12, 31), 100, 90)
        future = d.Call("City", "total", date(2019, 10, 1), date(2019, 12, 31), 100, 200)
        rows = d.replay(iter([first, future]))
        self.assertEqual(rows, d.replay([first]))
        self.assertEqual(len(rows), 19)
        self.assertEqual([k for k, row in rows.items() if row], ["2015Q1", "2015Q2", "2015Q3"])
        self.assertEqual(rows["2019Q3"], {})
        with self.assertRaises(ValueError):
            d.Call("City", "total", first.end, first.end, 100, 80)

    def test_published_panel_and_tampered_dates(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        rows = d.load()
        self.assertEqual(len(rows), 19)
        self.assertAlmostEqual(rows["2016Q1"]["public_delivery"], -17.740817568)
        self.assertEqual(rows["2017Q4"]["public_delivery_n"], 3)
        self.assertAlmostEqual(rows["2019Q3"]["public_delivery"], -18.294614567)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json"
            for change in ("late", "expired", "missing", "changed"):
                data = json.loads(d.SUMMARY.read_text())
                row = data["issues"]["2015Q1"]
                item = data["calls"][row["contributors"][0]]
                if change == "late":
                    item["issued"] = "2015-04-01"
                elif change == "expired":
                    item["end"] = "2015-03-01"
                elif change == "changed":
                    item["pct"] += 1
                else:
                    del data["issues"]["2019Q3"]
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    d.load(path)
