import unittest

from studies.fit.pulse import intentions as study


class Intentions(unittest.TestCase):
    def test_first_and_revision(self):
        rows = list(study.survey("private"))
        self.assertEqual(len(rows), 7)
        r = rows[3]
        self.assertEqual((r["year"], r["flat"], r["plan"], r["actual"], r["revised"]),
                         (2018, 150120.7, 148428.2, 157227.6, 172203.8))
        self.assertAlmostEqual(r["surprise"], 8799.4)
        self.assertAlmostEqual(r["revision"], 14976.2)
        self.assertIsNone(rows[-1]["revised"])
        self.assertEqual(rows[-1]["released"], "2022-02-25")

    def test_avoid_august_backfill(self):
        rows = list(study.survey("oil"))
        self.assertEqual(len(rows), 11)
        self.assertEqual((rows[5]["cutoff"], rows[5]["plan"], rows[5]["actual"]),
                         ("2020-02-27", 33716.5, 21715.9))
        self.assertEqual(rows[-1]["year"], 2025)

    def test_issuer_lag(self):
        rows = list(study.issuer())
        self.assertIsNone(rows[1]["flat"])
        self.assertEqual((rows[3]["flat"], rows[3]["trailing"], rows[3]["plan"]),
                         (1501, 1587, 3142))
        self.assertEqual(rows[3]["surprise"], -221)
        self.assertLess(rows[3]["flat_release"], rows[3]["cutoff"])

    def test_common_sample(self):
        scores = list(study.scores())
        for group, n in [("issuer_flat", 4), ("issuer", 6), ("private_revised", 6),
                         ("private_matched", 6), ("oil", 11), ("manufacturing", 11)]:
            arms = [r for r in scores if r["group"] == group]
            self.assertGreaterEqual(len(arms), 2)
            self.assertEqual({r["n"] for r in arms}, {n})
