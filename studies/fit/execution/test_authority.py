"""Invented Canadian-dollar examples. No public data or network required."""
import unittest

from studies.fit.execution.authority import bridge, program


class AuthorityTest(unittest.TestCase):
    def test_changes_in_authority_and_freezes_are_distinct(self):
        result = bridge(100, 30, 20, 110, 72, 38, 35)
        self.assertEqual(result["conditional_ceiling"], 50)
        self.assertEqual(result["closing_quarter_use"], 42)
        self.assertEqual(result["additional_freeze"], 15)
        self.assertEqual(result["unfrozen_lapse"], 3)

    def test_no_early_report_is_unknown(self):
        result = bridge(100, 30, None, 100, 80, 20, 20)
        self.assertIsNone(result["conditional_ceiling"])
        self.assertEqual(result["unfrozen_lapse"], 0)

    def test_inconsistent_lapse_or_frozen_amount(self):
        for lapse, frozen in [(18, 10), (20, 21)]:
            with self.assertRaises(ValueError):
                bridge(100, 30, 10, 100, 80, lapse, frozen)

    def test_approval_can_exceed_initial_envelope(self):
        self.assertEqual(program(90, 100, 40),
                         {"approved_less_paid": 60, "initial_less_approved": -10})
