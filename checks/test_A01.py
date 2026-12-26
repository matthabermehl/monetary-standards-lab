from fractions import Fraction
import json
from pathlib import Path
import unittest

from protocol.definitions.microcase import access, allocate, freeze


ROOT = Path(__file__).resolve().parents[1]
DEFINITIONS = ROOT / "protocol" / "definitions"


class StudyDefinitions(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((DEFINITIONS / "microcase.json").read_text())
        self.cohort = freeze(self.case["households"])

    def test_prequote_population_and_weights(self):
        self.assertEqual(self.cohort, (("h1", 2), ("h2", 1)))
        people = sum(count for _, count in self.cohort)
        self.assertEqual(
            {household: Fraction(count, people) for household, count in self.cohort},
            {"h1": Fraction(2, 3), "h2": Fraction(1, 3)},
        )

    def test_lender_screen_leaves_need_denominator_fixed(self):
        for arm, settled_count in {"ordinary": 2, "tight": 1}.items():
            with self.subTest(arm=arm):
                settled, eligible = access(self.cohort, self.case["outcomes"][arm])
                self.assertEqual((settled, eligible), (settled_count, 2))

    def test_omitting_declines_fails(self):
        with self.assertRaisesRegex(ValueError, "frozen cohort"):
            access(self.cohort, {"h1": "settled"})

    def test_household_protection_then_creditor_priority(self):
        example = self.case["servicing"]
        paid, cash_left = allocate(
            example["cash_ticks"], example["protected_ticks"], example["claims"]
        )
        self.assertEqual(paid, {"secured": 30, "other_a": 20, "other_b": 10})
        self.assertEqual(cash_left, 40)
        self.assertEqual(sum(paid.values()) + cash_left, 100)
        self.assertEqual(
            allocate(100, 40, list(reversed(example["claims"]))),
            (paid, cash_left),
        )

    def test_split_agrees_with_study_settings(self):
        split = json.loads((DEFINITIONS / "split.json").read_text())
        study = json.loads((ROOT / "protocol" / "study.json").read_text())
        self.assertEqual(split["status"], "proposed")
        self.assertEqual(
            {key: val["years"] for key, val in split["roles"].items()},
            study["calendar"],
        )
