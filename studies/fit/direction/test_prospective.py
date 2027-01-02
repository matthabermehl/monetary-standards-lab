from copy import deepcopy
import unittest

from studies.fit.direction.prospective import advance


class Prospective(unittest.TestCase):
    def setUp(self):
        self.now = "2027-01-03T12:00:00+00:00"
        self.old = dict(calls=[], scores=[])
        self.feed = dict(
            groups=dict(economy=dict(error=None, edition="current", checked=self.now)),
            series=dict(gdp=dict(points=[["2026-09-01", 99], ["2026-10-01", 100]],
                                 updates=["2026-12-23T13:30:00+00:00"]*2, release="2026-12-23T13:30:00+00:00"),
                        cpi=dict(points=[], updates=[])),
            advance=dict(period="2026-11-01", published="2026-12-23", month_change=-.1))
        self.signals = dict(
            nowcast_checked=self.now, regime_checked=self.now, errors={}, conditional=dict(latest=None),
            nowcast=dict(active=dict(target="2026Q4", stage=1, cutoff="2026-12-23", estimate=.2)),
            regime=dict(activity=dict(forecasts=[]),
                        inflation=dict(forecasts=[], latest=dict(target="2026-12", release="2026-12-14",
                                                                probabilities=dict(pressure=.05)))))
        survey = dict(publication="2026-11-09", retrieved_at=self.now, observation="2026Q3", id="m",
                      metrics=dict(cpi={"2026Q4": 3}, gdp={"2026Q4": 1.5}))
        self.sources = dict(sources=dict(mps=dict(checked_at=self.now, latest=survey, stale=False)))
        self.volumes = {}

    def run_check(self):
        return advance(self.old, self.feed, self.signals, self.sources, self.volumes, self.now)

    def change_date(self, day):
        self.now = day+"T15:00:00+00:00"
        self.feed["groups"]["economy"].update(edition="later", checked=self.now)
        self.signals.update(nowcast_checked=self.now, regime_checked=self.now)

    def test_unchanged_and_stale(self):
        self.old = self.run_check()
        self.assertEqual(len(self.old["calls"]), 5)
        self.signals["nowcast"]["active"]["estimate"] = 1
        self.assertEqual(self.run_check(), self.old)
        self.feed["groups"]["economy"]["error"] = "failed"
        with self.assertRaisesRegex(ValueError, "stale"):
            self.run_check()
        self.change_date("2027-01-01")
        with self.assertRaisesRegex(ValueError, "regressed"):
            self.run_check()

    def test_clock_change_uses_elapsed_time(self):
        self.now = "2027-11-07T18:00:00+00:00"
        self.feed["groups"]["economy"]["checked"] = "2027-11-06T17:30:00+00:00"
        self.signals.update(regime_checked="2027-11-06T17:30:00+00:00",
                            nowcast_checked="2027-11-06T17:30:00+00:00")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.run_check()

    def test_stale_surveys_do_not_register(self):
        self.sources["sources"]["mps"]["checked_at"] = "2026-11-09T18:00:00+00:00"
        self.assertEqual(len(self.run_check()["calls"]), 3)
        self.sources["sources"]["mps"]["checked_at"] = self.now
        self.sources["sources"]["mps"]["latest"]["retrieved_at"] = "2027-01-04T18:00:00+00:00"
        self.assertEqual(len(self.run_check()["calls"]), 3)

    def test_monthly_revision_cannot_rescore_or_revive(self):
        self.old = self.run_check()
        self.change_date("2027-01-29")
        self.feed["series"]["gdp"].update(points=[["2026-10-01", 110], ["2026-11-01", 111]],
                                          release=self.now, updates=[self.now]*2)
        first = self.run_check()
        self.assertEqual(len(first["scores"]), 1)
        self.assertAlmostEqual(first["scores"][0]["error"], 100/110+.1)
        late = deepcopy(self.old)
        for call in late["calls"]:
            call["created"] = self.now
        self.old = late
        skipped = self.run_check()
        self.assertEqual(len(skipped["excluded"]), 1)
        self.change_date("2027-01-30")
        self.feed["series"]["gdp"].update(points=[["2026-10-01", 110], ["2026-11-01", 115]],
                                          release=self.now, updates=[self.now]*2)
        self.old = skipped
        self.assertFalse(self.run_check()["scores"])
        self.old = first
        self.assertEqual(self.run_check()["scores"], first["scores"])

    def test_same_edition_q4_and_cpi(self):
        self.old = self.run_check()
        self.change_date("2027-03-01")
        self.signals["regime"]["activity"]["forecasts"] = [
            dict(period="2026Q4", release="2027-03-01", growth=-.4)]
        self.volumes["2026Q4"] = ("2027-03-01", [{"Y":v} for v in (100, 101, 103, 102, 101.6)])
        self.signals["regime"]["inflation"]["forecasts"] = [
            dict(period="2026-12", release="2027-01-18", growth=3.)]
        points = [[f"{y}-{m}-01", 100 if y == 2025 else 105] for y in [2025, 2026] for m in [10, 11, 12]]
        self.feed["series"]["cpi"] = dict(points=points, updates=["2027-01-18T13:30:00+00:00"]*6)
        r = self.run_check()
        kinds = {c["id"]: c["kind"] for c in r["calls"]}
        scores = {kinds[row["id"]]: row for row in r["scores"]}
        self.assertAlmostEqual(scores["inflation_risk"]["brier"], .0025)
        self.assertAlmostEqual(scores["survey_cpi"]["error"], 2.)
        self.assertAlmostEqual(scores["survey_gdp"]["error"], .1)
        self.assertAlmostEqual(scores["quarter_gdp"]["error"], -.6)
