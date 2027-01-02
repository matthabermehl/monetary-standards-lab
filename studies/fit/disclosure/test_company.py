"""Synthetic checks for the annual commentary comparison."""
from dataclasses import replace
from datetime import date
import unittest

from studies.fit.disclosure import company as c


def fixture(year, stress, sales=80, previous=100):
    return c.Report('Example', year, date(year + 1, 3, 15), 1, previous/2, previous/2,
                    sales/2, sales/2, 2, stress, 'test', 'synthetic')


class TestCompany(unittest.TestCase):
    def test_warning_is_not_counted_again(self):
        first = fixture(2014, True)
        current = fixture(2015, True)
        later = fixture(2016, False, sales=120)
        row = c.compare(first, current, later)
        self.assertEqual(row['financial'], 80)
        self.assertEqual(row['warning'], 72)
        self.assertEqual(row['change'], 80)
        self.assertEqual(row['momentum'], 64)
        self.assertEqual(row['actual'], 120)
        self.assertEqual(row['transition'], 'repeated')
        self.assertEqual(row['origin'], '2016-06-30')
        self.assertEqual(row['target_start'], '2016-07-01')
        self.assertEqual(c.compare(None, current, later)['change'], None)
        self.assertEqual(c.compare(replace(first, stress=False), current, later)['change'], 72)

    def test_future_outcome_invariance_and_omission(self):
        previous = fixture(2014, True)
        current = fixture(2015, False)
        later = fixture(2016, False)
        a = c.compare(previous, current, later)
        b = c.compare(previous, current, replace(later, q3=273, stress=True, prior3=1))
        self.assertEqual(a['change'], 88)
        self.assertEqual(a['transition'], 'absent after warning')
        for arm in c.ARMS:
            self.assertEqual(a[arm], b[arm])
        self.assertNotEqual(a['actual'], b['actual'])

    def test_reject_lookahead_or_wrong_match(self):
        current, later = fixture(2015, True), fixture(2016, False)
        for bad in [replace(current, dated=date(2016,7,1)), replace(current, year=2014),
                    replace(current, firm='Other')]:
            with self.assertRaises(ValueError):
                c.compare(None, bad, later)
        with self.assertRaises(ValueError):
            c.compare(None, current, replace(later, dated=date(2016, 12, 15)))
        with self.assertRaises(ValueError):
            c.compare(fixture(2013, True), current, later)

    def test_score_on_common_rows(self):
        one = c.compare(None, fixture(2014, True), fixture(2015, False, sales=72))
        two = c.compare(fixture(2014, True), fixture(2015, False), fixture(2016, True, sales=100))
        scores = c.score([one,two], 'change')
        self.assertEqual(scores['n'], 1)
        self.assertAlmostEqual(scores['base_mae_pp'], 25)
        self.assertAlmostEqual(scores['mae_pp'], 15)
        self.assertEqual(scores['wins'], 1)

    def test_reassign_only_within_exact_origin(self):
        # Same-year March cannot swap with June. Two June moves can switch.
        def call(origin, move, actual):
            return dict(origin=origin, financial=100, warning=100+move, actual=actual)

        rows = [call('2015-03-31', -10, 100), call('2015-06-30', -10, 90),
                call('2015-06-30', 0, 110)]
        placebo = c.reassign(rows, 'warning')
        self.assertEqual(placebo['arrangements'], 2)
        self.assertEqual(placebo['as_good_or_better'], 1)
        self.assertAlmostEqual(placebo['mean_reassigned_pp'], 10)

    def test_calian_and_project_schedule(self):
        previous = replace(fixture(2014, True), firm='Calian', scheduled=20)
        current = replace(fixture(2015, False), firm='Calian', scheduled=30)
        later = replace(fixture(2016, False), firm='Calian')
        row = c.compare(previous, current, later)
        self.assertEqual(row['target_start'], '2016-04-01')
        self.assertEqual(row['target_end'], '2016-09-30')
        self.assertAlmostEqual(row['schedule'], 120)
        self.assertEqual(row['onset'], 80)
        self.assertAlmostEqual(row['schedule_change'], 132)
