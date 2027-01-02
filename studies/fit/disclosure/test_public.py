"""Small invented projects. No archived project records are required."""
import unittest

from studies.fit.disclosure import public


class TimingTests(unittest.TestCase):
    def test_subsequent_fiscal_year(self):
        # January through December next year is 24 months, of which 12 are in scope.
        self.assertEqual(public.allocate(240, 2015, 2016, None), 120)
        # October through December next year, six of fifteen months in scope.
        self.assertEqual(public.allocate(240, 2015, 2016, "2015-10"), 96)
        self.assertEqual(public.allocate(240, 2015, 2016, "2016-04"), 0)
        self.assertEqual(public.allocate(240, 2015, 2015, "2014-09"), 180)

    def test_late_report_about_an_earlier_start(self):
        notices = [dict(available="2015-02-17", month="2015-10"),
                   dict(available="2015-04-01", month="2015-01")]
        self.assertEqual(public.latest(notices, "2015-02-17"), notices[0])
        self.assertIsNone(public.latest(notices, "2015-02-16"))

    def test_exit_and_negative_revision(self):
        self.assertIsNone(public.change({"cost": 42}, None))
        self.assertIsNone(public.change(None, {"cost": 19}))
        self.assertEqual(public.change({"cost": 42}, {"cost": 19}), -23)

    def test_first_and_last_are_both_censored_at_issue(self):
        old = dict(cost=5, due=2014, remaining=260)
        now = dict(cost=25, due=2016, remaining=240)
        a = dict(available="2014-10-21", month="2015-01", status="expected")
        b = dict(available="2015-02-17", month="2015-10", status="expected")
        c = dict(available="2015-04-01", month="2015-01", status="reported")
        row = public.forecast(2015, "2015-02-17", old, now, [c, b, a])
        self.assertEqual(row, public.forecast(2015, "2015-02-17", old, now, [a, b]))
        self.assertEqual((row["cap"], row["first_notice"], row["dated"]), (20, 120, 96))
        unknown = public.forecast(2015, "2015-02-17", None, now, [c])
        self.assertEqual((unknown["cap"], unknown["dated"]), (0, 120))
        self.assertEqual(unknown["status"], "absent")

    def test_narrative_gap_is_not_a_project_exit(self):
        old = dict(marker="opens next year", url="old")
        rows = public.milestones({(2015, "a"): old, (2015, "b"): old,
                                  (2016, "a"): dict(marker="", url="new")})
        self.assertEqual([x["next_state"] for x in rows], ["no_date", "off_list"])

    def test_exit_scenarios_preserve_opening_predictions(self):
        sources, rows = {}, []
        for y in public.YEARS:
            sources["budget", y] = dict(base=100, budget=101)
            sources["review", y + 1] = dict(actual=98)
            for observed in (5, None):
                rows.append(dict(year=y, remaining=9, observed=observed,
                                 **dict.fromkeys(public.METHODS, 6)))
        annual = public.aggregate(sources, rows)
        self.assertEqual([(r["observed"], r["cap"]) for r in annual[:4]],
                         [(5, 6), (5, 12), (14, 12), (98, 100)])
