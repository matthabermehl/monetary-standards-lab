"""Synthetic checks for the monthly industry lead."""
import unittest
from studies.fit.disclosure import industry


class IndustryTests(unittest.TestCase):
    def test_quarters_use_three_months_in_each_year(self):
        # Ratio of quarterly means, not a mean of monthly growth rates.
        levels = [10, 20, 30] + [40] * 9 + [20, 25, 30]
        self.assertEqual(industry.growth(levels, 1), 25)
        self.assertEqual(industry.growth([x * 3 for x in levels], 1), 25)

    def test_excludes_same_day_and_later_news(self):
        dates = ["2020-02-28", "2020-03-31", "2020-05-29"]
        with self.assertRaises(ValueError):
            industry.between(dates, dates[0], dates[-1])
        dates.insert(2, "2020-04-30")
        self.assertEqual(industry.between(dates, dates[0], dates[-1]), dates[:3])

    def test_revision_is_change_in_industry_not_gap(self):
        # First expenditure estimate 4%, initial industry 3%, update 3.5%.
        forecasts = industry.forecasts(4, 3, 3.25, 3.5, [-1, 0])
        self.assertEqual(forecasts["news"], 0.5)
        self.assertEqual(forecasts["early_news"], 0.25)
        self.assertEqual(forecasts["latest_gap"], -0.5)
        self.assertEqual(forecasts["calendar_news"], 0)

    def test_future_revisions_do_not_change_the_call(self):
        initial = [{"Y": 100}] * 72  # through 2014Q4
        data = {d: [100] * 48 for d in ["2015-03-03", "2015-03-31", "2015-04-30"]}
        data["2015-04-30"][-1] = 103

        def run(final):
            return industry.evaluate({"2015-03-03": initial,
                                      "2015-05-29": initial[:-1]+[{"Y": final}, {"Y": 123}]},
                                     data)

        old, revised = run(101), run(105)
        self.assertAlmostEqual(old[0]["news"], 1)
        self.assertEqual(old[1]["news"], 0)
        self.assertAlmostEqual(revised[0].pop("actual") - old[0].pop("actual"), 4)
        self.assertEqual(old, revised)

    def test_wrong_month_cannot_replace_missing_observation(self):
        spec = industry.panel.Spec(industry.TABLE, (1, 1, 1, 1, 1), ())
        point = dict(refPer="2014-12-01", refPerRaw="2014-12-01", value=134,
                     frequencyCode=6, scalarFactorCode=6, decimals=0, symbolCode=0,
                     securityLevelCode=0, statusCode=0)
        row = dict(productId=industry.TABLE, coordinate="1.1.1.1.1.0.0.0.0.0",
                   vectorId=13, vectorDataPoint=[point])
        with self.assertRaisesRegex(ValueError, "months"):
            industry.levels(row, spec, 13, ["2014-11-01"])

    def test_calendar_uses_only_the_same_age_and_season(self):
        # Three industry editions per expenditure vintage. Only the previous
        # Q2-to-Q3 revision informs the next fall calendar forecast.
        accounts, months = {}, {}
        for i, month in enumerate(("08", "11", "02", "05", "08", "11")):
            year = 2015 + (i >= 2)
            date = f"{year}-{month}-28"
            levels = [{"Y": 100}] * (74+i)
            if i in (1, 5):
                levels[-2] = {"Y": 101 if i == 1 else 130}
            accounts[date] = levels
            for j in range(3):
                m = int(month)+j
                months[f"{year+(m>12)}-{(m-1)%12+1:02d}-28"] = [100] * 48
        final = industry.evaluate(accounts, months)[-12:]
        self.assertAlmostEqual(final[0]["calendar"], 1)
        self.assertEqual(final[1]["calendar"], 0)
        self.assertEqual(final[0]["history"], 1)
