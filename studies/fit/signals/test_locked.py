import unittest
from . import locked
from studies.fit.yearahead.test_issue import snapshot


class LockTest(unittest.TestCase):
    def test_split(self):
        self.assertEqual([len(group) for group in locked.WINDOWS.values()], [4, 12])
        self.assertEqual(locked.WINDOWS["evaluation"][-1], "2024Q4")
        self.assertEqual(locked.target("2025Q4", 1), "2026Q1")
        self.assertEqual(locked.target("2024Q4", 4), "2025Q4")

    def test_annual(self):
        h = snapshot()["history"]
        y = locked.actual(h, "2012Q1")
        self.assertAlmostEqual(y["Y"], 100 * (h["2013Q1"]["Y"] / h["2012Q1"]["Y"] - 1))
        self.assertAlmostEqual(y["gap"], y["C"] - y["Y"])

    def test_ar(self):
        self.assertAlmostEqual(locked.ar([1, 3, 7, 15, 31], 2), 95)
        self.assertAlmostEqual(locked.ar([3] * 8, -1), 3)

    def test_metrics(self):
        points = [
            dict(point=p, base=base, lo80=p - 1, hi80=p + 1, lo95=p - 2, hi95=p + 2)
            for p, base in [(1, 3), (-2, 0), (0, 0)]
        ]
        s = locked.metrics(points, [-1, -1, 3], [1, 2, 3])
        self.assertEqual((s["hits80"], s["hits95"], s["caught"], s["adjacent_hits"]), (1, 2, 1, 1))
        self.assertEqual(s["mae"], 2)
        self.assertEqual(s["width80"], 2)
        self.assertEqual(locked.metrics([], [], []), {"n": 0})
        self.assertEqual(locked.metrics([points[0], points[2]], [-2, -3], [1, 3])["adjacent_n"], 0)

    def test_missing_revision_preserves_first(self):
        target = {
            q: dict.fromkeys(locked.model.ALL, 1.0) for v in locked.WINDOWS.values() for q in v
        }
        calls = {}
        for q in target:
            row = dict(point=2.0, base=2.0, lo80=1.0, hi80=3.0, lo95=0.0, hi95=4.0)
            calls[q] = dict(
                issue=q,
                target=locked.target(q),
                methods={
                    k: dict.fromkeys(locked.model.ALL, row)
                    for k in (
                        "core",
                        "persist",
                        "ar",
                        "rolling",
                        "fixed",
                        "population",
                        "step",
                        "trailing",
                    )
                },
            )
        altered = dict(target, **{"2022Q1": None})
        result = locked.score(calls, target, altered)["evaluation"]["Y"]
        self.assertEqual(result["paired"]["core"]["first"]["n"], 12)
        self.assertEqual(result["paired"]["core"]["revised"]["n"], 11)
