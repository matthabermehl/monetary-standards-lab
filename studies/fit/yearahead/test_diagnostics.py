import unittest
from .diagnostics import direction, changes


class DirectionTest(unittest.TestCase):
    def test_acceleration_is_not_growth_sign(self):
        check = direction([2, 2, 2, 2, 2], [1.5, 3, 2.5, 1, 2], [3, 1, 2, 1.5, 2])
        self.assertEqual(check["correct"], 2)
        self.assertEqual((check["caught_slower"], check["caught_faster"]), (1, 1))
        self.assertEqual(check["ties"], 2)
        self.assertEqual(check["mae"], 0.6)
        with self.assertRaises(ValueError):
            direction([2], [1], [])

    def test_omit_both_sides(self):
        d = changes([2, 3, 2, 3], [2, 2.5, 2.9, 3], ["2016Q3", "2016Q4", "2017Q1", "2017Q2"])
        self.assertEqual(d["all"]["correct"], 2)
        self.assertEqual(d["large"]["n"], 1)
        self.assertEqual(d["omit"]["2016"]["n"], 1)
        self.assertEqual(d["omit"]["2017"]["correct"], 1)
