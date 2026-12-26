"""Read a normalized survey wave in memory within the authorized local environment."""

import csv
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import re
from typing import Mapping

from . import HOUSEHOLD_FIELDS, Household, Population, WeightedCell

_SPLIT = Path(__file__).resolve().parents[2] / "protocol" / "definitions" / "split.json"
_COLUMNS = ("reference_year", "vintage_available_on", *HOUSEHOLD_FIELDS, "weight", "imputed_fields")
_DECIMAL_WEIGHT = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


@dataclass(frozen=True)
class SurveyWave:
    source_id: str
    population: str
    rights_reference: str
    reference_year: int
    first_released_on: date
    vintage_available_on: date
    local_use_authorized: bool = False


@dataclass(frozen=True)
class TrainingWave:
    wave: SurveyWave
    as_of: date
    population: Population
    imputation_methods: tuple[tuple[str, str], ...]
    imputed_weights: tuple[tuple[str, Fraction], ...]


def load_training_wave(
    path: Path,
    wave: SurveyWave,
    *,
    as_of: date,
    imputation_methods: Mapping[str, str] | None = None,
) -> TrainingWave:
    """Load one authorized vintage into a historical fit under the registered split."""
    if wave.local_use_authorized is not True or not all(
        isinstance(value, str) and value.strip()
        for value in (wave.source_id, wave.population, wave.rights_reference)
    ):
        raise ValueError("survey requires recorded local-use authorization and provenance")
    lower, upper = json.loads(_SPLIT.read_text(encoding="utf-8"))["roles"]["train"]["years"]
    if type(wave.reference_year) is not int or not lower <= wave.reference_year <= upper:
        raise ValueError("survey reference year is outside the historical training window")
    if any(type(value) is not date for value in (wave.first_released_on, wave.vintage_available_on, as_of)):
        raise ValueError("survey release, vintage and as-of values must be dates")
    if not wave.reference_year <= wave.first_released_on.year or wave.first_released_on > wave.vintage_available_on:
        raise ValueError("invalid survey release chronology")
    if wave.vintage_available_on > min(as_of, date(upper, 12, 31)):
        raise ValueError("survey vintage was unavailable by the historical training cutoff")

    methods = dict(imputation_methods or {})
    if any(name not in HOUSEHOLD_FIELDS or not isinstance(method, str) or not method.strip()
           for name, method in methods.items()):
        raise ValueError("imputation methods must disclose a method per normalized household field")
    imputed_weights = dict.fromkeys(methods, Fraction(0))
    cells = []
    try:
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            if len(header) != len(_COLUMNS) or set(header) != set(_COLUMNS):
                raise ValueError("survey requires normalized columns and explicit imputed_fields")
            for values in reader:
                if len(values) != len(header):
                    raise ValueError("survey row does not match the normalized columns")
                row = dict(zip(header, values))
                if (row["reference_year"] != str(wave.reference_year)
                        or row["vintage_available_on"] != wave.vintage_available_on.isoformat()):
                    raise ValueError("survey row does not match the authorized training wave and vintage")
                imputed = row["imputed_fields"].split("|") if row["imputed_fields"] else []
                if len(set(imputed)) != len(imputed) or not set(imputed) <= methods.keys():
                    raise ValueError("survey row contains undisclosed imputation")

                if not _DECIMAL_WEIGHT.fullmatch(row["weight"]):
                    raise ValueError("survey weight must be an exact decimal")
                weight = Fraction(row["weight"])
                try:
                    household = Household(
                        row["tenure"], *(int(row[name]) for name in HOUSEHOLD_FIELDS[1:])
                    )
                except ValueError:
                    raise ValueError("survey requires normalized household values including explicit zeroes") from None
                cells.append(WeightedCell(household, weight))
                for name in imputed:
                    imputed_weights[name] += weight
    except (csv.Error, OSError, UnicodeError):
        raise ValueError("unable to read the normalized local survey file") from None

    return TrainingWave(wave, as_of, Population(tuple(cells), "restricted_survey"),
                        tuple(sorted(methods.items())), tuple(sorted(imputed_weights.items())))
