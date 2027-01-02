from datetime import date
import unittest

from . import watch


class Watch(unittest.TestCase):
    def test_schedule(self):
        for issue, n, major in (("2026Q4",42,0), ("2027Q3",14,5)):
            result = watch.calendar(issue, "2026-11-30")
            self.assertEqual(result["comparable"], n)
            self.assertEqual(result["major_count"], major)
        self.assertEqual(watch.calendar("2024Q3","2024-08-30")["major_count"], 3)
        self.assertEqual(watch.calendar("2026Q4","2026-11-30")["reference_end"],"2026Q3")

    def test_annual_update_only_while_eligible(self):
        history = {watch.quarter(i):{"Y":100} for i in range(114)}
        snap = dict(issue="2025Q3",history=history,as_of="2025-09-30", release="2025-08-29")
        page = "Provincial and territorial economic accounts, 2024 Released: 2025-11-06 Real GDP – Canada 2024 0.4%"
        day = date(2025,11,6)
        due = date(2025,11,28)
        good = watch.advance(snap,page,day,day,due)
        self.assertEqual(good["shift_pp"],0.4)
        self.assertEqual(list(good['prior_year']),['2024Q1','2024Q2','2024Q3','2024Q4'])
        self.assertEqual(history['2024Q1']['Y'],100)
        for asof in (date(2025,11,5),due):
            with self.assertRaises(ValueError):
                watch.advance(snap,page,day,asof,due)
        with self.assertRaises(ValueError):
            watch.advance(snap, page.replace('2024','2022'), day,day,due)
        with self.assertRaises(ValueError):
            watch.advance(dict(snap,issue='2025Q4'), page,day,day,due)

    def test_wrong_expiry(self):
        page = "Provincial and territorial economic accounts, 2024 Released: 2025-11-06 Real GDP – Canada 2024 0.4%"
        snap = dict(issue="2025Q3", history={watch.quarter(i):{"Y":100} for i in range(114)},
                    as_of="2025-09-30", release="2025-08-29")
        with self.assertRaisesRegex(ValueError, "actual"):
            watch.advance(snap, page, date(2025,11,6), date(2025,11,29), date(2025,12,1))

    def test_same_day(self):
        snap = dict(issue="2019Q3", as_of="2019-09-30")
        with self.assertRaisesRegex(ValueError, "same-day"):
            watch.advance(snap,"",date(2019,11,7),date(2019,11,7),date(2019,11,29))
