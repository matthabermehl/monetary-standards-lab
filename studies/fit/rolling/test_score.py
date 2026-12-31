import unittest
from . import score


class ForecastTest(unittest.TestCase):
    def test_uses_only_pre_vintage_observations(self):
        panel = {score.quarter(i): {"a": 1 + .5**i} for i in range(1, 12)}
        panel["2000Q1"] = {"a": 999}
        inputs = score.history(panel, 11, {"A": "a"})
        self.assertEqual(len(inputs), 11)
        self.assertEqual(inputs[-1]["A"], 1 + .5**11)
        forecasts = score.predict(inputs, ("A",), 4)
        self.assertAlmostEqual(forecasts[4]["ar1"]["A"], 1+.5**15)
        self.assertAlmostEqual(forecasts[1]["persistence"]["A"], 1+.5**11)
        del panel[score.quarter(3)]
        with self.assertRaises(ValueError):
            score.history(panel, 11, {"A": "a"})

    def test_no_silent_unpaired_errors(self):
        with self.assertRaisesRegex(ValueError, "nowcast"):
            score.signatures([dict(steps=1, staff_panel={}, observed=dict(B=-1, H=1, M=-1, K=-1))])
        self.assertEqual(score.loss([3, -4]), dict(n=2, bias=-.5, mae=3.5, rmse=12.5**.5))
        with self.assertRaises(ValueError):
            score.loss([1, float("nan")])
        with self.assertRaises(ValueError):
            score.predict([{"A": 1.}]*10, ("A",), 2)

    def test_wrong_target_or_partial_forecast(self):
        cell = dict(origin="2014-Q4", target="2015-Q1", horizon=1, case="carried", law="uniform",
                    worlds=2, completed=2, failures={}, means={"C": .5,"Y": .4,"gap": .1,"CPI": 1.8})
        self.assertEqual(score.check_cell(cell, 2), (71, 1, "uniform", "carried"))
        for edit in (dict(target="2015-Q2"),dict(completed=1),dict(means=None),dict(worlds=3),
                     dict(means=cell["means"] | {"gap": -.1})):
            with self.assertRaises(ValueError):
                score.check_cell(cell | edit, 2)

    def test_materiality_requires_all_three_errors_to_clear_cutoff(self):
        error = {"business_proxy": .25, "H": -.11, "M": .31}
        self.assertTrue(score.triple(error, .1))
        for key in error:
            small = error | {key: -.1 if key == "H" else .1}
            self.assertTrue(score.triple(small))
            self.assertFalse(score.triple(small, .1))
            self.assertFalse(score.triple(error | {key: -error[key]}))

    def test_linked_updates_simultaneously_and_only_from_selected_lags(self):
        import random
        rng = random.Random(2026)
        rows = [{k: rng.uniform(-1, 1) for k in score.KEYS} for _ in range(55)]
        for lag, now in zip(rows, rows[1:]):
            now["H"] = lag["Y"] - .5*lag["personal_proxy"]
            now["M"] = 2.0*lag["business_proxy"] + .25*lag["X"]
        first = score.linked(rows, 1)
        second = score.linked(rows, 2)
        for lag, now in ((rows[-1], first), (first, second)):
            self.assertAlmostEqual(now["H"], lag["Y"] - .5*lag["personal_proxy"])
            self.assertAlmostEqual(now["M"], 2.0*lag["business_proxy"] + .25*lag["X"])
        with self.assertRaisesRegex(ValueError, "unidentified"):
            score.linked(rows[:3], 1)

    def test_revisions_change_targets_only(self):
        old = {"business_proxy": 1., "H": 3., "M": 2.}
        error = {"business_proxy": .2, "H": -.3, "M": .25}
        rows = [{"lead": 2, "target": "2015Q1", "errors": {"staff": error.copy()}}]
        for revised, count in ((old, 1), (old | {"M": 2.4}, 0)):
            result = score.revision_check(rows, {72: old}, {72: revised})
            self.assertEqual(result[2]["2015"]["above_tenth"], count)
            self.assertEqual(rows[0]["errors"]["staff"], error)
