import unittest

from studies.fit.execution.substitution import annual, winter, calls


class TestSubstitution(unittest.TestCase):
    def test_entry_stock_is_not_spending(self):
        result = annual({"a": 10, "b": 1, "gone": 10},
                        {"a": 20, "b": 3, "gone": 17, "new": 50},
                        {"a": 23, "b": 8, "new": 54, "late": 80})
        self.assertEqual((result["loss"], result["gain"]), (7, 3))
        self.assertEqual(result["first_pair"], 4)
        self.assertEqual(result["entry_stock"], 80)
        self.assertEqual(result["exit_pace"], 7)
        self.assertEqual(result["pair_change"], -7)

    def test_slowing_project_cannot_replace_itself(self):
        result = winter({"a": 0, "b": 5}, {"a": 20, "b": 7},
                        {"a": 23, "b": 10}, {"a": 25, "b": 14},
                        {"a": 80, "b": 1})
        self.assertEqual(result["gap"], 18)
        self.assertEqual(result["peers"], ["b"])
        self.assertEqual(result["season"], 3)
        self.assertEqual(result["cap"], 1)
        self.assertEqual(calls(result, [(10, 4)])["scaled"], 8.2)

    def test_zero_balance_and_missing_history(self):
        result = winter({"a": 0, "b": 0}, {"a": 10, "b": 1},
                        {"a": 20, "b": 5, "new": 0}, {"a": 30, "b": 10, "new": 30},
                        {"a": 0, "b": 5, "new": 15})
        self.assertEqual(result["peers"], ["b"])
        self.assertEqual(calls(result, [])["scaled"], 4)
        self.assertEqual(calls(result, [(1, -3)])["typical"], 1)

    def test_constant_total_distinct_from_constant_cost(self):
        from studies.fit.execution.substitution import stable
        self.assertEqual(stable(({"a": 10, "b": 5}, {"a": 12, "b": 5}),
                                ({"a": 5, "b": 4}, {"a": 3, "b": 6})), {"a"})
