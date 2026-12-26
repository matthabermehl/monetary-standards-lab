"""Exercise the synthetic population and its independent weighted expectations."""

import csv
from collections import Counter
from dataclasses import replace
from datetime import date
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from evidence.population import (
    Population, WeightedCell, joint_residual, margins, sample_households, synthetic_population,
)
from evidence.population.survey import SurveyWave, load_training_wave


class PopulationAcceptance(unittest.TestCase):
    def test_fixed_margins_distinguish_joint_exposure(self):
        concentrated = synthetic_population("concentrated")
        dispersed = synthetic_population("dispersed")
        expected = {
            "tenure": {"owner": Fraction(1, 2), "renter": Fraction(1, 2)},
            "age_years": {35: Fraction(1, 2), 55: Fraction(1, 2)},
            "secured_debt_ticks": {0: Fraction(1, 2), 15_000_000: Fraction(1, 2)},
            "unsecured_debt_ticks": {25_000: Fraction(1, 2), 400_000: Fraction(1, 2)},
            "quarterly_earnings_ticks": {0: Fraction(1, 2), 1_500_000: Fraction(1, 2)},
            "liquid_buffer_ticks": {0: Fraction(5, 12), 600_000: Fraction(7, 12)},
        }
        for population in (concentrated, dispersed):
            self.assertEqual(population.total_weight, 12)
            self.assertEqual(margins(population), expected)
        event = {"secured_debt_ticks": 15_000_000, "liquid_buffer_ticks": 0}
        self.assertEqual(joint_residual(concentrated, event), Fraction(5, 24))
        self.assertEqual(joint_residual(dispersed, event), Fraction(-5, 24))

    def test_sampling_preserves_whole_cells_and_unit_actor_weights(self):
        population = synthetic_population("concentrated")
        draws = sample_households(population, seed=17, size=2400)
        self.assertEqual(len(draws), 2400)
        actual = Counter(draw.household for draw in draws)
        expected_weights = {
            ("owner", 0): 5, ("owner", 600_000): 1, ("renter", 600_000): 6,
        }
        self.assertEqual(len(actual), 3)
        for household, count in actual.items():
            weight = expected_weights[household.tenure, household.liquid_buffer_ticks]
            self.assertAlmostEqual(count / 2400, weight / 12, delta=0.03)
            self.assertIn(household, {cell.household for cell in population.cells})
        self.assertEqual({draw.representation_weight for draw in draws}, {1})
        self.assertEqual([draw.household_id for draw in draws], list(range(1, 2401)))
        reordered = Population(tuple(reversed(population.cells)), "synthetic")
        self.assertEqual(sample_households(reordered, seed=17, size=9, start_id=400), draws[399:408])
        self.assertEqual(sample_households(population, seed=17, size=0), ())
        self.assertEqual(population.effective_weighted_size, Fraction(72, 31))

    def test_negative_or_empty_weights_are_rejected(self):
        household = synthetic_population("concentrated").cells[0].household
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            WeightedCell(household, Fraction(-1, 2))
        with self.assertRaisesRegex(ValueError, "positive total weight"):
            Population((WeightedCell(household, 0),), "synthetic")


class SurveyAcceptance(unittest.TestCase):
    columns = (
        "reference_year", "vintage_available_on", "tenure", "age_years",
        "secured_debt_ticks", "unsecured_debt_ticks", "quarterly_earnings_ticks",
        "liquid_buffer_ticks", "weight", "imputed_fields",
    )
    owner = (2014, "2014-11-30", "owner", 55, 120_000, 1000, 90_000, 0, "2.5", "")
    renter = (2014, "2014-11-30", "renter", 35, 0, 0, 0, 12_000, "1.5", "")
    end = date(2014, 12, 31)
    wave = SurveyWave("invented-test", "synthetic test households", "test-only authorization",
                      2014, date(2014, 11, 30), date(2014, 11, 30), True)

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "invented-wave.csv"

    def load(self, rows, *, header=None, methods=None):
        with self.path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(self.columns if header is None else header)
            writer.writerows(rows)
        return load_training_wave(self.path, self.wave, as_of=self.end, imputation_methods=methods)

    def test_exact_local_weights_and_disclosed_imputation(self):
        renter = self.renter[:-1] + ("liquid_buffer_ticks",)
        fitted = self.load((self.owner, renter), methods={"liquid_buffer_ticks": "invented donor"})
        self.assertEqual(fitted.wave, self.wave)
        self.assertEqual(fitted.as_of, self.end)
        self.assertEqual(fitted.population.data_class, "restricted_survey")
        self.assertEqual(fitted.population.total_weight, 4)
        self.assertEqual(fitted.population.effective_weighted_size, Fraction(32, 17))
        self.assertEqual(fitted.imputed_weights, (("liquid_buffer_ticks", Fraction(3, 2)),))
        self.assertEqual(fitted.imputation_methods, (("liquid_buffer_ticks", "invented donor"),))
        result = margins(fitted.population)
        self.assertEqual(result["liquid_buffer_ticks"][0], Fraction(5, 8))
        self.assertEqual(result["quarterly_earnings_ticks"][0], Fraction(3, 8))
        self.assertEqual(joint_residual(fitted.population, {"tenure": "owner", "liquid_buffer_ticks": 0}),
                         Fraction(15, 64))

    def test_undeclared_or_missing_imputation_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "undisclosed imputation"):
            self.load((self.owner[:-1] + ("liquid_buffer_ticks",),))
        with self.assertRaisesRegex(ValueError, "imputed_fields"):
            self.load((self.owner[:-1],), header=self.columns[:-1])
        with self.assertRaisesRegex(ValueError, "normalized household values"):
            self.load((self.owner[:-3] + ("", "2.5", ""),))

    def test_negative_survey_weight_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            self.load((self.owner[:-2] + ("-0.5", ""), self.renter))

    def test_mixed_wave_cannot_pass_under_an_eligible_manifest(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.load((self.owner, (2015,) + self.renter[1:]))
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.load((self.owner, (2014, "2015-03-01") + self.renter[2:]))

    def test_denied_metadata_is_rejected_before_opening_local_file(self):
        later = date(2015, 3, 1)
        for wave, as_of, reason in (
            (replace(self.wave, local_use_authorized=False), self.end, "authorization"),
            (replace(self.wave, reference_year=2015, first_released_on=later,
                     vintage_available_on=later), later, "outside.*training window"),
            (replace(self.wave, first_released_on=later, vintage_available_on=later), later, "cutoff"),
            (replace(self.wave, vintage_available_on=later), later, "cutoff"),
            (self.wave, date(2014, 10, 15), "cutoff"),
        ):
            with self.subTest(wave=wave, as_of=as_of), self.assertRaisesRegex(ValueError, reason):
                load_training_wave(self.path, wave, as_of=as_of)
