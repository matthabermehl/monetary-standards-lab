"""Synthetic cutoff tests."""
import unittest

from .timing import align


class Timing(unittest.TestCase):
    def setUp(self):
        self.issue = dict(period='2020Q4', target='2021Q1', state='slowdown',
                          release='2021-03-01', probabilities={'expansion': .3})
        self.row = dict(previous='2020Q4', previous_release='2021-03-01',
                        target='2021Q1', cutoff='2021-03-31', release='2021-05-31',
                        probabilities={'expansion': .6}, matched={'expansion': .3})

    def test_same_cutoff(self):
        a, b = align(self.row, self.issue)
        self.assertEqual(a['release'], '2021-03-31')
        self.assertEqual(a['release'], b['release'])
        self.assertEqual(a['probabilities']['expansion'], .6)
        self.assertEqual(b['probabilities']['expansion'], .3)
        self.assertNotIn('outcome', a)

    def test_outside_window(self):
        for cutoff in ('2021-02-28', '2021-05-31'):
            with self.assertRaises(ValueError):
                align(dict(self.row, cutoff=cutoff), self.issue)

    def test_wrong_comparator(self):
        with self.assertRaises(ValueError):
            align(dict(self.row, matched={'expansion': .6}), self.issue)

    def test_march_spans_year_end(self):
        from .timing import march_stress
        rows = [dict(entry='2019-12-30', exit='2020-04-03', stock=-.25, bond=.02,
                     equity=0, transition_equity=1),
                dict(entry='2020-04-03', exit='2020-07-03', stock=.2, bond=0,
                     equity=1, transition_equity=0)]
        result = march_stress(rows, 0)
        self.assertAlmostEqual(result['signal'], 1.2)
        self.assertAlmostEqual(result['matched'], 1.1)
        self.assertAlmostEqual(result['transition'], 1.)
