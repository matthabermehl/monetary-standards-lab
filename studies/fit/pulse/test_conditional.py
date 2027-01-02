import unittest

from studies.fit.pulse import conditional as c


class Conditional(unittest.TestCase):
    def setUp(self):
        self.row = dict(target="2026Q1", cutoff="2026-03-01", stage=1, estimate=.25,
                        advance_estimate=-9)
        baseline = dict(contraction=.5, recovery=.5, slowdown=0, expansion=0)
        self.prev = dict(period="2025Q4", target="2026Q1", release="2026-03-01",
                         growth=-.5, feasible=baseline, probabilities=baseline)
        self.history = [dict(target=f"{2024+i//4}Q{1+i%4}", cutoff="2023-12-31",
                             release="2026-03-01", stage=1, estimate=.5, actual=x)
                        for i, x in enumerate([0, .25, .5, 1]*2)]

    def test_signed_residuals(self):
        def run():
            return c.forecast(self.row, self.history, self.prev)

        self.assertEqual(run()["probabilities"],
                         dict(contraction=.25, recovery=.75, expansion=0, slowdown=0))
        self.prev["growth"] = 0
        self.assertEqual(run()["probabilities"],
                         dict(contraction=.25, recovery=0, expansion=.25, slowdown=.5))
        self.history.append(dict(self.history[-1], stage=2, actual=-99))
        self.history.append(dict(self.history[-2], target="2026Q1", actual=-99))
        self.assertEqual(run()["n"], 8)
        self.history[0]["release"] = "2026-03-02"
        self.assertIsNone(run())

    def test_previous_sign_gate(self):
        for edit in [dict(release="2026-03-02"), dict(period="2025Q3"), dict(target="2026Q2")]:
            self.assertIsNone(c.forecast(self.row, self.history, dict(self.prev, **edit)))

    def test_score(self):
        p = dict(contraction=.25, recovery=.75, expansion=0, slowdown=0)
        row = dict(self.row, probabilities=p, feasible=p, matched=p, outcome="contraction")
        result = c.score([row])
        self.assertEqual(result["multiclass"]["bridge"], 1.125)
        self.assertEqual(result["contraction"]["bridge"], .5625)

    def test_replay_and_vintage_conflict(self):
        actual = dict(period="2026Q1", target="2026Q2", release="2026-05-31",
                      growth=1, state="recovery")
        history = self.history + [dict(self.row, release=actual["release"], actual=1)]
        snapshot = dict(active=self.row)
        archive = dict(activity=dict(forecasts=[self.prev, actual]))
        result = c.build(history, snapshot, archive)
        self.assertEqual(result["rows"][0]["probabilities"]["recovery"], .75)
        self.assertIsNone(result["latest"])
        actual["release"] = "2026-06-01"
        with self.assertRaisesRegex(ValueError, "first releases disagree"):
            c.build(history, snapshot, archive)

    def test_duplicate_error(self):
        with self.assertRaisesRegex(ValueError, "duplicated"):
            c.forecast(self.row, self.history + self.history, self.prev)
