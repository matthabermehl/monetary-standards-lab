"""Contemporaneous observations for accounts, dated information for decisions."""
from unittest import TestCase
from studies.fit.labour.supply import quarter
from .timing import annual_investment, labour_path


class Timing(TestCase):
    def test_worker_divisor_is_current_not_stale(self):
        jobs = {quarter(i): 100. for i in range(67, 88)}
        jobs["2016Q4"] = 200.
        amounts = [(100, 200, 300, 400, 500)] * 88
        values = annual_investment(amounts, jobs)
        self.assertAlmostEqual(values["I_2014_16"], -20.)
        self.assertAlmostEqual(values["asset_government_2014_16"], -20.)
        jobs["2013Q4"] = 1.
        self.assertEqual(annual_investment(amounts, jobs), values)
        del jobs["2016Q4"]
        with self.assertRaises(KeyError):
            annual_investment(amounts, jobs)

    def test_annual_sums_cannot_hide_a_bad_quarter(self):
        jobs = {quarter(i): 100. for i in range(68, 88)}
        amounts = [(100, 200, 300, 400, 500)] * 88
        amounts[68] = (-50, 200, 300, 400, 500)
        with self.assertRaisesRegex(ValueError, "negative gross investment"):
            annual_investment(amounts, jobs)
        amounts[68] = (0, 200, 300, 400, 500)
        jobs["2014Q1"] = 0.
        with self.assertRaisesRegex(ValueError, "non-positive employment"):
            annual_investment(amounts, jobs)

    def test_hours_have_a_separate_sector_boundary(self):
        from studies.fit.labour.supply import Labour
        inputs = {"hours": {"1996Q4": 100, "1997Q1": 103, "1997Q2": 700}}
        old = (Labour(1., 1., .01), Labour(1.25, 1.4, .02))
        result = labour_path(inputs, old)
        self.assertEqual(result[1].hours, 1.03)
        self.assertEqual(result[1].growth, .02)
        self.assertEqual(old[1].hours, 1.4)
