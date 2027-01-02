import unittest

from studies.fit.pulse import preview


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.issue = dict(published="2025-06-30", target="2025-05-01", kind="numeric",
                          advance=3, source="fixture", actual=-100)
        self.history = dict(cutoff="2025-06-30", target="2025Q2", stage=1,
                            estimate=0, actual=2, release="2025-08-29")
        self.levels = {"2025-06-30": [100]*4}

    def test_same_issue_fill_and_quarterly_actual(self):
        later = dict(self.history, stage=-2, target="2025Q3", actual=-10)
        result = preview.replay([self.issue], [self.history, later], self.levels)
        # 100, 103, 103 over a 100 base gives 2 percent.
        self.assertAlmostEqual(result["rows"][0]["preview"], 2)
        self.assertEqual(result["scores"]["current"]["wins"], 1)
        self.assertEqual(result["scores"]["all"]["mae"]["carry"], 2)

    def test_unavailable_cases_are_never_imputed(self):
        for kind, value in (("corrected", 3), ("qualitative", None)):
            issue = dict(self.issue, kind=kind, advance=value)
            pending = dict(self.issue, published="2025-08-29", target="2025-07-01")
            levels = {**self.levels, "2025-08-29": [100]*3}
            report = preview.replay([issue, pending], [self.history], levels)
            self.assertEqual(report["counts"], {kind: 1, "unpublished": 1})
            self.assertEqual(report["scores"]["all"]["n"], 0)

    def test_wrong_edition_or_target_fails(self):
        for changes in (dict(release="2025-06-30"), dict(cutoff="2025-06-29"),
                        dict(target="2025Q1"), dict(estimate=.1), dict(stage=2)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                preview.replay([self.issue], [dict(self.history, **changes)], self.levels)
        for issues in ([self.issue]*2, [dict(self.issue, target="2025-04-01")]):
            with self.assertRaises(ValueError):
                preview.replay(issues, [self.history], self.levels)
