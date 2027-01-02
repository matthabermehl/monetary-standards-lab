import unittest
from .transfers import compare, visible, check_group


class Transfers(unittest.TestCase):
    def test_before_proposal_and_vote(self):
        record = ("2017-09-05", "2017-10-04")
        self.assertEqual(visible("2017-06-30", *record), "unseen")
        self.assertEqual(visible("2017-09-05", *record), "proposed")
        self.assertEqual(visible("2017-10-04", *record), "approved")

    def test_overrun_precedes_transfer(self):
        self.assertEqual(compare(100, 120, 109, 113), (13, 4))
        self.assertEqual(compare(100, 120, 99, 80), (0, 0))
        self.assertEqual(compare(100, 120, 106, None), (None, None))
        self.assertEqual(compare(100, 120, 104, 130), (20, 16))

    def test_wrong_sign_and_wrong_funding(self):
        check_group([(-4, -4), (4, 4)], 0)
        with self.assertRaises(ValueError):
            check_group([(4, -4), (4, 4)], 0)
        with self.assertRaises(ValueError):
            check_group([(-4, -4), (0, 0)], -4)

    def test_cutoff_excludes_future_rows(self):
        from .transfers import replay
        self.assertEqual(replay("2017-03-31"), dict(observations=[], changes={}))
        self.assertEqual(replay("2017-06-30")["changes"], {})
        q3 = replay("2017-09-30")
        self.assertIn("2016 Cash Flow", q3["observation_caveat"])
        self.assertNotIn("observation_caveat", replay("2017-11-27"))
        self.assertNotIn("bridge", q3["changes"])
        self.assertEqual(q3["changes"]["station"]["stage"], "proposed")
        self.assertNotIn("CEX130-11-03", [row[1] for row in q3["observations"]])
        self.assertEqual(replay("2017-11-27")["changes"]["bridge"]["stage"], "proposed")
