import unittest
from studies.fit.direction import warnings
from studies.fit.direction.insolvency import extract


class Warnings(unittest.TestCase):
    def setUp(self):
        self.point = dict(period="2025-03", released="2025-05-21")
        self.table = dict(
            labour=[dict(self.point, employment=-7, hours=.5)],
            industry=[dict(self.point, orders_mom=-.5), dict(self.point, rail_yoy=-5)],
            insolvency=[dict(self.point, business_yoy=-4)], credit=[])
        self.row = dict(target="2025Q2", cutoff="2025-05-22", stage=1,
                        probabilities={"contraction": .42}, matched={"contraction": .18})

    def test_balance_and_availability(self):
        result = warnings.predict(self.row, self.table, "reconstructed")
        self.assertAlmostEqual(result["update"], .42)
        self.table["labour"][0]["hours"] = None
        self.assertAlmostEqual(warnings.predict(self.row, self.table, "reconstructed")["update"], .47)
        self.assertAlmostEqual(warnings.predict(self.row, self.table, "delayed")["update"], .52)
        self.assertIsNone(warnings.predict(dict(self.row, cutoff="2025-05-20"), self.table, "reconstructed"))
        self.assertIsNone(warnings.predict(dict(self.row, cutoff="2025-07-06"), self.table, "reconstructed"))

    def test_clipping_and_duplicate(self):
        self.table["labour"] = []
        row = dict(self.row, probabilities={"contraction": .98})
        self.assertEqual(warnings.predict(row, self.table, "dated_only")["update"], 1)
        self.table["industry"].append(self.table["industry"][1])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            warnings.predict(row, self.table, "dated_only")

    def test_score_sign_and_misses(self):
        r = dict(self.row, base=.3, previous=.4, update=.4, decline=True)
        stats = warnings.scores([r, dict(r, target="2025Q3", decline=False)])
        self.assertEqual(stats["base"]["caught"], 0)
        self.assertEqual(stats["update"]["caught"], 1)
        self.assertEqual(stats["update"]["false_alarms"], 1)
        self.assertAlmostEqual(stats["gap"], -.03)
        self.assertEqual(stats["changed_alerts"], ["2025Q2", "2025Q3"])
        with self.assertRaisesRegex(ValueError, "one issue"):
            warnings.scores([r, r])

    def test_insolvency_date_and_comparison(self):
        page = ('<meta name="dcterms.modified" content="2025-03-11"> January 2025 '
                'relative to January 2024, business insolvencies decreased by 15.3%.')
        self.assertEqual(extract("2025-01", "", page)["business_yoy"], -15.3)
        self.assertFalse(extract("2025-01", "", page.replace("03-11", "10-05"))["eligible"])
        with self.assertRaisesRegex(ValueError, "year-on-year"):
            extract("2025-01", "", page.replace("January 2024", "December 2024"))
