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

    def test_only_prior_financing_of_the_focal_transaction_excludes_a_buyer(self):
        applicant = self.case["households"][1]
        prior = dict(applicant, previous_mortgage_for_focal_transaction=True)
        other = dict(applicant, mortgage_on_other_property=True)
        self.assertEqual(freeze([prior]), ())
        self.assertEqual(freeze([other]), (("h2", 1),))

    def test_lender_screen_leaves_need_denominator_fixed(self):
        for arm, settled_count in {"ordinary": 2, "tight": 1}.items():
            with self.subTest(arm=arm):
                settled, eligible = access(self.cohort, self.case["outcomes"][arm])
                self.assertEqual((settled, eligible), (settled_count, 2))

    def test_omitting_declines_fails(self):
        with self.assertRaisesRegex(ValueError, "frozen cohort"):
            access(self.cohort, {"h1": "settled"})

    def test_duplicate_household_ids_fail_before_selecting_cohort(self):
        households = self.case["households"]
        duplicate = dict(households[0], has_financing_need=False)
        with self.assertRaisesRegex(ValueError, "duplicate household"):
            freeze([*households, duplicate])

    def test_duplicate_frozen_cohort_ids_fail_at_access(self):
        with self.assertRaisesRegex(ValueError, "duplicate household"):
            access((*self.cohort, self.cohort[0]), self.case["outcomes"]["tight"])

    def test_unknown_outcome_is_rejected(self):
        for status in ("funded", "", None):
            with self.subTest(status=status):
                with self.assertRaisesRegex(ValueError, "unrecognized outcome"):
                    access(self.cohort, {"h1": "settled", "h2": status})

    def test_duplicate_claim_ids_fail_before_allocating(self):
        example = self.case["servicing"]
        claims = example["claims"]
        duplicate = dict(claims[0], rank=1)
        with self.assertRaisesRegex(ValueError, "duplicate claim"):
            allocate(example["cash_ticks"], example["protected_ticks"], [*claims, duplicate])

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
        self.assertEqual(split["status"], "approved_for_implementation")
        self.assertEqual(split["approval"]["decision"], "pass")
        self.assertIs(split["approval"]["evaluation_authorized"], False)
        self.assertEqual(split["forecast_scoring"]["horizons_quarters"], [1, 4])
        self.assertTrue(split["forecast_scoring"]["origin_and_all_forecast_quarters_within_scored_window"])
        self.assertEqual(
            {key: val["years"] for key, val in split["roles"].items()},
            study["calendar"],
        )
