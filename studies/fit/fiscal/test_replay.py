import unittest

from . import replay


def rows(first, second):
    return [dict(world=1, metrics={"income": first}), dict(world=2, metrics={"income": second})]


class PairedReplayTests(unittest.TestCase):
    def test_factorial_uses_world_matched_contrast(self):
        branches = (rows(14, 31), rows(7, 18), rows(8, 22), rows(5, 13))
        s = replay.paired_estimates(branches, (1, 2), (1, -1, -1, 1))["income"]
        self.assertEqual(s, {"mean": 4, "n": 2, "mcse": 0})

    def test_factorial_never_conditions_on_surviving_runs(self):
        failed = [rows(14, 31)[0], dict(world=2, failure="unfunded debt service")]
        self.assertIsNone(replay.paired_estimates((rows(7, 18), failed), (1, 2), (1, -1)))
        with self.assertRaisesRegex(ValueError, "different paired histories"):
            replay.paired_estimates((failed[::-1], rows(7, 18)), (1, 2), (1, -1))

    def test_undefined_metrics_do_not_change_contrast_population(self):
        s = replay.paired_estimates((rows(14, 31), rows(7, None)), (1, 2), (1, -1))["income"]
        self.assertEqual(s, {"mean": None, "n": 1, "mcse": None})


if __name__ == "__main__":
    unittest.main()
