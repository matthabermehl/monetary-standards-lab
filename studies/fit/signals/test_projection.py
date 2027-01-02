import unittest
from math import nan
from . import projection as p


class ProjectionTest(unittest.TestCase):
    def test_quarterly_boundaries(self):
        self.assertEqual(p.index("2015Q1"), 72)
        self.assertEqual(p.dates("2023Q1", 4), ["2022Q1", "2022Q2", "2022Q3", "2022Q4"])
        with self.assertRaises(ValueError):
            p.index("2023Q5")

    def test_fx(self):
        def fixture(day):
            return {"d": day, "FXUSDCAD": {"v": "1.3"}}

        obj = {
            "seriesDetail": {"FXUSDCAD": {"label": "USD/CAD"}},
            "observations": [fixture("2017-04-03")],
        }
        self.assertEqual(p.decode(obj, "FXUSDCAD", "2017-04-03", "2017-04-03"), {"2017-04-03": 1.3})
        for bad in (
            fixture("2017-04-03"),
            fixture("2017-04-04"),
            {"d": "2017-04-02", "FXUSDCAD": {"v": nan}},
        ):
            with self.assertRaises(ValueError):
                p.decode(
                    dict(obj, observations=obj["observations"] + [bad]),
                    "FXUSDCAD",
                    "2017-04-01",
                    "2017-04-03",
                )

    def test_no_lookahead(self):
        sims = {"2019Q1": 1, "2019Q2": 2, "2019Q3": 3, "2019Q4": 4, "2020Q1": 3, "2020Q2": 200}
        a = p.adjust("2020Q1", 2, sims)
        self.assertEqual(a, dict(rolling=3, step=1, trailing=2.5))
        del sims["2019Q2"]
        self.assertIsNone(p.adjust("2020Q1", 2, sims)["trailing"])
        sims["2020Q1"] = None
        self.assertIsNone(p.adjust("2020Q1", 2, sims)["step"])
