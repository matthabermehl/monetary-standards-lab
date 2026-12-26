"""Exact weighted opening household cells and synthetic dependence probes."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, fields
from fractions import Fraction
from itertools import accumulate
from math import lcm
from random import Random
from typing import Mapping

CURRENCY = "CAD"
TICKS_PER_DOLLAR = 100


@dataclass(frozen=True, order=True)
class Household:
    tenure: str
    age_years: int
    secured_debt_ticks: int
    unsecured_debt_ticks: int
    quarterly_earnings_ticks: int
    liquid_buffer_ticks: int

    def __post_init__(self) -> None:
        if self.tenure not in ("owner", "renter", "other"):
            raise ValueError("invalid household tenure category")
        for name in HOUSEHOLD_FIELDS[1:]:
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")


HOUSEHOLD_FIELDS = tuple(field.name for field in fields(Household))


@dataclass(frozen=True)
class WeightedCell:
    household: Household
    weight: Fraction

    def __post_init__(self) -> None:
        if type(self.weight) not in (int, Fraction) or self.weight < 0:
            raise ValueError("weight must be a nonnegative exact rational")
        object.__setattr__(self, "weight", Fraction(self.weight))


@dataclass(frozen=True)
class Population:
    cells: tuple[WeightedCell, ...]
    data_class: str

    def __post_init__(self) -> None:
        if self.data_class not in ("synthetic", "restricted_survey"):
            raise ValueError("unrecognized population data class")
        if not any(cell.weight for cell in self.cells):
            raise ValueError("population must have positive total weight")
        object.__setattr__(self, "cells", tuple(sorted(self.cells, key=lambda cell: cell.household)))

    @property
    def total_weight(self) -> Fraction:
        return sum((cell.weight for cell in self.cells), Fraction(0))

    @property
    def effective_weighted_size(self) -> Fraction:
        return self.total_weight ** 2 / sum(cell.weight ** 2 for cell in self.cells)


def margins(population: Population) -> dict[str, dict[str | int, Fraction]]:
    """Return weighted probability mass at each exact value, including genuine zeroes."""
    totals = {name: defaultdict(Fraction) for name in HOUSEHOLD_FIELDS}
    for cell in population.cells:
        if cell.weight:
            for name, counts in totals.items():
                counts[getattr(cell.household, name)] += cell.weight
    total_weight = population.total_weight
    return {name: {value: weight / total_weight for value, weight in counts.items()}
            for name, counts in totals.items()}


def joint_residual(population: Population, event: Mapping[str, str | int]) -> Fraction:
    """Return joint probability minus the product of the component probabilities."""
    if len(event) < 2 or not event.keys() <= set(HOUSEHOLD_FIELDS):
        raise ValueError("joint event requires at least two valid household fields")
    component_weights = dict.fromkeys(event, Fraction(0))
    joint_weight = Fraction(0)
    for cell in population.cells:
        hits = {name for name, value in event.items() if getattr(cell.household, name) == value}
        for name in hits:
            component_weights[name] += cell.weight
        if len(hits) == len(event):
            joint_weight += cell.weight
    total_weight = population.total_weight
    independent_probability = Fraction(1)
    for weight in component_weights.values():
        independent_probability *= weight / total_weight
    return joint_weight / total_weight - independent_probability


@dataclass(frozen=True)
class SampledHousehold:
    household_id: int
    household: Household
    representation_weight: int = 1


def sample_households(
    population: Population, *, seed: int, size: int, start_id: int = 1,
) -> tuple[SampledHousehold, ...]:
    """Sample with replacement using one deterministic address per household ID."""
    if type(seed) is not int or type(size) is not int or size < 0:
        raise ValueError("sampling requires an integer seed and nonnegative integer size")
    if type(start_id) is not int or start_id < 1:
        raise ValueError("start_id must be a positive integer")
    if not size:
        return ()
    cells = tuple(cell for cell in population.cells if cell.weight)
    scale = lcm(*(cell.weight.denominator for cell in cells))
    cumulative = tuple(accumulate(cell.weight.numerator * (scale // cell.weight.denominator)
                                  for cell in cells))
    draws = []
    for household_id in range(start_id, start_id + size):
        draw = Random(f"C03-household:{seed}:{household_id}").randrange(cumulative[-1])
        draws.append(SampledHousehold(household_id, cells[bisect_right(cumulative, draw)].household))
    return tuple(draws)


def synthetic_population(structure: str) -> Population:
    """Build the two extreme placements of zero liquidity at these fixed margins."""
    weights = {"concentrated": (5, 1, 0, 6), "dispersed": (0, 6, 5, 1)}
    if structure not in weights:
        raise ValueError("unknown synthetic dependence structure")
    households = (
        Household("owner", 55, 15_000_000, 400_000, 1_500_000, 0),
        Household("owner", 55, 15_000_000, 400_000, 1_500_000, 600_000),
        Household("renter", 35, 0, 25_000, 0, 0),
        Household("renter", 35, 0, 25_000, 0, 600_000),
    )
    return Population(tuple(WeightedCell(household, weight)
                            for household, weight in zip(households, weights[structure])),
                      "synthetic")
