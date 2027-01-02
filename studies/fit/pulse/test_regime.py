import unittest
from datetime import date
from studies.fit.pulse import regime as r


class Regime(unittest.TestCase):
    def test_failed_refresh(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            r.build(".", {"groups": {"economy": {"error": "failed"}}}, "../unavailable")

    def test_labels(self):
        self.assertEqual([r.phase(x, y) for x, y in [(-1, -2), (0, -1), (.39, 1), (.4, .1)]],
                         ["contraction", "recovery", "slowdown", "expansion"])

    def test_release_prefix_and_sparse(self):
        obs = [dict(period=f"2020-{i:02d}", release=f"2020-{i+1:02d}-10", growth=i,
                    target=f"2020-{i+1:02d}", state="normal" if i < 6 else "pressure")
               for i in range(1, 9)]
        a = r.forecast(obs[:6], r.CPI, 3)
        b = r.forecast(obs, r.CPI, 3)
        self.assertEqual(a, b[:len(a)])
        self.assertEqual(a[-1]["matched"], 0)
        self.assertTrue(a[-1]["sparse"])
        self.assertAlmostEqual(sum(a[-1]["probabilities"].values()), 1)
        self.assertEqual(r.score(obs, b, r.CPI)["n"], len(b)-1)
        obs[-1]["release"] = obs[-2]["release"]
        with self.assertRaises(ValueError):
            r.forecast(obs, r.CPI, 3)

    def test_release_cutoff(self):
        data = {"2025-02-28": [{"Y":100}, {"Y":99}, {"Y":101}],
                "2025-05-30": [{"Y":100}, {"Y":99}, {"Y":99}, {"Y":97}]}
        obs = r.activity(data, date(2025, 5, 29))
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0]["state"], "recovery")
        self.assertAlmostEqual(obs[0]["growth"], 200/99)
        self.assertEqual(r.activity(data, date(2025, 5, 30))[0], obs[0])

    def test_cpi_threshold_and_revision(self):
        months = {"2014-01": r.Month(1000, date(2014, 2, 12)),
                  "2015-01": r.Month(1030, date(2015, 2, 15))}
        self.assertEqual(r.inflation(months, date(2015, 2, 14)), [])
        self.assertEqual(r.inflation(months, date(2015, 2, 15))[0]["state"], "normal")
        series = dict(points=[["2015-01-01", 105.0]], updates=["2015-03-01T13:30:00+00:00"])
        r.extend_prices(months, series, date(2015, 2, 28))
        with self.assertRaisesRegex(ValueError, "changed"):
            r.extend_prices(months, series, date(2015, 3, 1))

    def test_feasible_support_and_score(self):
        states = ["expansion", "contraction", "recovery", "expansion"]
        obs = [dict(period=f"2020Q{i}", release=f"2020-{i:02d}-10",
                    target=f"2020Q{i+1}" if i < 4 else "2021Q1", state=s)
               for i, s in enumerate(states, 1)]
        calls = r.forecast(obs, r.GDP, 1)
        self.assertEqual(calls[0]["probabilities"]["expansion"], 0)
        self.assertEqual(calls[1]["probabilities"]["recovery"], 0)
        self.assertEqual(calls[0]["probabilities"]["recovery"], .25)
        self.assertEqual(calls[2]["counts"]["contraction"], 1)
        scores = r.score(obs, calls, r.GDP)
        self.assertEqual(scores["brier"]["persistence"], 2)
        self.assertAlmostEqual(scores["brier"]["matched"], (2*.75**2 + .8**2+.2**2+.6**2)/2)
