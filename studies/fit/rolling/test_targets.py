import unittest
from decimal import Decimal

from . import targets


class ReleaseTest(unittest.TestCase):
    def test_timestamp_and_first_release(self):
        self.assertEqual(targets.quarter(72), "2015Q1")
        self.assertEqual(targets.quarter(90), "2019Q3")
        self.assertEqual(targets.release(72), "2015-05-29")
        with self.assertRaises(ValueError):
            targets.release(91)

    def test_personal_is_not_household(self):
        a = {key: Decimal(100) for key in targets.MEMBERS}
        b = dict(a, C=Decimal(110), N=Decimal(90))
        row = targets.changes(a, b)
        self.assertAlmostEqual(row["C"], 10)
        self.assertAlmostEqual(row["personal_proxy"], 0)
        self.assertAlmostEqual(row["gap"], 10)
        with self.assertRaises(ValueError):
            targets.changes(dict(a, X=Decimal(-1)), b)
        with self.assertRaises(ValueError):
            targets.changes(a, dict(b, C=Decimal("NaN")))

    def test_last_vintage_uses_history_only(self):
        for t in range(71, 91):
            uri, body = targets.data_requests({(j, k): j for j in range(71,91)
                                               for k in targets.MEMBERS})[str(t)]
            self.assertIsNone(body)
            self.assertTrue(uri.endswith(targets.panel.periods(count=t+1)[-1]))
        self.assertIn("endReferencePeriod=2019-07-01", uri)
