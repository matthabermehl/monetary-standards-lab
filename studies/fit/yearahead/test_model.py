import unittest
from .model import KEYS, correction, rates, predict, choose, resolve, forecast
from studies.fit.rolling.targets import quarter


def sample(n=72):
    return {
        quarter(t): {k: 100 * (1 + 0.001 * (i + 1)) ** t for i, k in enumerate(KEYS)}
        for t in range(n)
    }


class ForecastTest(unittest.TestCase):
    def test_calendar_and_growth(self):
        hist = sample()
        arr = rates(hist, "2015Q1")
        self.assertEqual(arr.shape, (68, len(KEYS)))
        self.assertAlmostEqual(arr[-1, 0], 100 * (1.001**4 - 1))
        with self.assertRaises(ValueError):
            rates(sample(73), "2015Q1")
        del hist["2000Q1"]
        with self.assertRaises(ValueError):
            rates(hist, "2015Q1")

    def test_endogenous_history_and_gap(self):
        hist = sample()
        picked, _ = choose(hist, "2015Q1")
        a = forecast(hist, "2015Q1", picked, {}, [])
        self.assertAlmostEqual(a["point"]["gap"], a["point"]["C"] - a["point"]["Y"])
        self.assertEqual(a["point"], a["core"])
        self.assertEqual(a["issue"], "2015Q1")
        self.assertEqual(a["target"], "2016Q1")
        for row in hist.values():
            row.update(U=1.0e10, FX=-100)
        b = forecast(hist, "2015Q1", picked, {}, [])
        self.assertEqual(a, b)

    def test_delayed_release(self):
        hist = sample()
        picked, _ = choose(hist, "2015Q1")
        r = forecast(hist, "2015Q1", picked, {}, [])
        settled = resolve(r, "2016-05-31", dict(r["point"]))
        with self.assertRaises(ValueError):
            forecast(sample(76), "2016Q1", picked, {}, [settled])
        out = forecast(sample(77), "2016Q2", picked, {}, [settled])
        self.assertEqual(out["interval"]["C"]["resolved_n"], 1)
        with self.assertRaises(ValueError):
            resolve(r, "2015-09-14", dict(r["point"]))

    def test_missing_feature_is_neutral(self):
        train = [({"factory_sales": k}, float(k)) for k in (-5, 5)]
        self.assertEqual(correction(train, {}, ["factory_sales"]), 0)
        self.assertGreater(correction(train, {"factory_sales": 9}, ["factory_sales"]), 0)
        self.assertEqual(correction(train, {"factory_sales": 9}, []), 0)
        self.assertEqual(
            correction(train[:1], {"factory_sales": 9}, ["factory_sales"]),
            correction(train[:1], {}, []),
        )

    def test_no_cross_vintage_change_in_issued_rows(self):
        hist = sample()
        picked, _ = choose(hist, "2015Q1")
        r = forecast(hist, "2015Q1", picked, {}, [])
        v = dict(r["point"])
        closed = resolve(r, "2016-05-31", v)
        v["Y"] = -99
        self.assertNotEqual(closed["actual"]["Y"], -99)
        self.assertNotIn("actual", r)


class ArchiveTest(unittest.TestCase):
    def test_archive_failures_never_pollute_point(self):
        history = sample()
        picked, _ = choose(history, "2015Q1")
        plain = forecast(history, "2015Q1", picked, {}, [])
        failed = forecast(
            history, "2015Q1", picked, {}, [], {"baseline": None, "informed": {"X": None, "Y": -23}}
        )
        self.assertEqual(failed["methods"]["hybrid"], plain["point"])
        self.assertEqual(failed["interval"], plain["interval"])
        self.assertEqual(failed["methods"]["informed"], {"Y": -23})
        with self.assertRaises(ValueError):
            forecast(
                history,
                "2015Q1",
                picked,
                {},
                [],
                {"baseline": {}, "informed": {}, "integrated": {"Y": -100}},
            )

    def test_exact_horizon(self):
        import numpy as np

        cycle = np.tile(np.arange(1.0, 6.0), 7).reshape(-1, 1)
        self.assertAlmostEqual(predict(cycle, "Y", "ar"), 5)
        self.assertAlmostEqual(predict(cycle, "Y", "own"), 4)
