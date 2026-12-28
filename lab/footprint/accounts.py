"""Exact energy, other impacts and regional input–output attribution."""

from collections import Counter
from dataclasses import dataclass, fields
from fractions import Fraction


def exact(value, *, positive=False):
    return type(value) in (int, Fraction) and (value > 0 if positive else value >= 0)


@dataclass(frozen=True, slots=True)
class Impact:
    electricity_wh: Fraction = Fraction(0)
    co2e_grams: Fraction = Fraction(0)
    virgin_equivalent_grams: Fraction = Fraction(0)
    water_litres: Fraction = Fraction(0)
    discarded_grams: Fraction = Fraction(0)

    @property
    def electricity_kwh(self):
        return Fraction(self.electricity_wh, 1000)

    @property
    def co2e_kg(self):
        return Fraction(self.co2e_grams, 1000)

    def __add__(self, other):
        return Impact(*(getattr(self, field.name) + getattr(other, field.name) for field in fields(self)))

    def __mul__(self, quantity):
        return Impact(*(getattr(self, field.name) * quantity for field in fields(self)))

    def __sub__(self, other):
        return self + other * -1


@dataclass(frozen=True, slots=True)
class Grid:
    region: str
    average_grams_per_kwh: Fraction
    marginal_grams_per_kwh: Fraction

    def __post_init__(self):
        if not self.region or not all(exact(row) for row in (self.average_grams_per_kwh, self.marginal_grams_per_kwh)):
            raise ValueError('invalid dated grid factors')

    def emissions(self, wh, factor):
        if factor not in ('average', 'marginal'):
            raise ValueError('choose explicit average or marginal grid factors')
        rate = self.average_grams_per_kwh if factor == 'average' else self.marginal_grams_per_kwh
        return Fraction(wh * rate, 1000)


@dataclass(frozen=True, slots=True)
class Activity:
    key: str
    region: str
    stage: str
    electricity_wh: Fraction = Fraction(0)
    nonpower: Impact = Impact()

    def __post_init__(self):
        if (not self.key or not self.region or not self.stage or not exact(self.electricity_wh)
                or not all(exact(getattr(self.nonpower, field.name)) for field in fields(Impact))
                or self.nonpower.electricity_wh):
            raise ValueError('invalid bottom-up activity or duplicate electricity channel')

    def footprint(self, grids, factor):
        if self.region not in grids:
            raise ValueError(f'no grid factor for {self.region}')
        return self.nonpower + Impact(self.electricity_wh, grids[self.region].emissions(self.electricity_wh, factor))


@dataclass(frozen=True, slots=True)
class Sector:
    name: str
    intensity: Activity


@dataclass(frozen=True, slots=True)
class FinalUse:
    key: str
    consumer_region: str
    source_sector: str
    benchmark_units: Fraction
    bottom_up_key: str | None = None

    def __post_init__(self):
        if not self.key or not self.consumer_region or not self.source_sector or not exact(self.benchmark_units):
            raise ValueError('invalid input–output final use')


@dataclass(frozen=True, slots=True)
class IO:
    sectors: tuple[Sector, ...]
    coefficients: tuple[tuple[Fraction, ...], ...]

    def __post_init__(self):
        size = len(self.sectors)
        if (not size or len({row.name for row in self.sectors}) != size
                or len({row.intensity.key for row in self.sectors}) != size or len(self.coefficients) != size
                or any(len(row) != size or not all(exact(value) for value in row) for row in self.coefficients)):
            raise ValueError('invalid input–output square matrix or sector chart')
        # This finite fixture uses the sufficient productive condition of positive
        # value added per sector, at common basic-price units.
        if any(sum(column) >= 1 for column in zip(*self.coefficients)):
            raise ValueError('input–output columns require positive value added')


@dataclass(frozen=True, slots=True)
class IOAccount:
    gross_output: tuple[tuple[str, Fraction], ...]
    final_demand: tuple[tuple[str, Fraction], ...]
    imported_final_use: tuple[FinalUse, ...]
    imported_intermediates: tuple[tuple[str, str, Fraction], ...]
    excluded_keys: tuple[str, ...]
    by_origin: tuple[tuple[str, Impact], ...]
    footprint: Impact


def _solve(coefficients, demand):
    size = len(demand)
    grid = [[Fraction(int(i == j) - value) for j, value in enumerate(row)] + [Fraction(demand[i])]
            for i, row in enumerate(coefficients)]
    for column in range(size):
        pivot = next((i for i in range(column, size) if grid[i][column]), None)
        if pivot is None:
            raise ValueError('singular input–output technology')
        grid[column], grid[pivot] = grid[pivot], grid[column]
        divisor = grid[column][column]
        grid[column] = [value / divisor for value in grid[column]]
        for i in range(size):
            if i != column:
                multiple = grid[i][column]
                grid[i] = [other - multiple * pivot_value
                           for other, pivot_value in zip(grid[i], grid[column], strict=True)]
    output = tuple(row[-1] for row in grid)
    if any(value < 0 for value in output) or any(
            x != y + sum(a * b for a, b in zip(row, output, strict=True))
            for x, y, row in zip(output, demand, coefficients, strict=True)):
        raise ValueError('input–output quantities do not close')
    return output


def input_output(table, uses, activities, grids, factor):
    """Inventory attribution is exclusive before sector intensities are applied."""
    direct = {row.key: row for row in activities}
    if len(direct) != len(activities) or len({row.key for row in uses}) != len(uses):
        raise ValueError('duplicate energy activity or final use')
    sectors = {row.name: row for row in table.sectors}
    sector_keys = {row.intensity.key for row in table.sectors}
    if direct.keys() & sector_keys:
        raise ValueError('electricity activity overlaps bottom-up and IO boundaries')
    final, imports, exclusions = Counter(), [], set()
    for use in uses:
        if use.source_sector not in sectors or use.consumer_region not in grids:
            raise ValueError('unknown input–output trading region or sector')
        if use.bottom_up_key is not None:
            if (use.bottom_up_key not in direct or use.bottom_up_key in exclusions
                    or (use.key in direct and use.key != use.bottom_up_key)):
                raise ValueError('bottom-up exclusion has missing or duplicate activity attribution')
            exclusions.add(use.bottom_up_key)
            continue
        if use.key in direct:
            raise ValueError('electricity or embodied demand was counted twice')
        sector = sectors[use.source_sector]
        final[sector.name] += use.benchmark_units
        if sector.intensity.region != use.consumer_region:
            imports.append(use)
    demand = tuple(final[row.name] for row in table.sectors)
    production = _solve(table.coefficients, demand)
    impacts = {}
    for sector, units in zip(table.sectors, production, strict=True):
        region = sector.intensity.region
        impacts[region] = impacts.get(region, Impact()) + sector.intensity.footprint(grids, factor) * units
    intermediates = tuple((supplier.name, buyer.name, coefficient * units)
                          for supplier, row in zip(table.sectors, table.coefficients, strict=True)
                          for buyer, coefficient, units in zip(table.sectors, row, production, strict=True)
                          if supplier.intensity.region != buyer.intensity.region and coefficient * units)
    return IOAccount(tuple(zip(sectors, production, strict=True)), tuple(zip(sectors, demand, strict=True)),
                     tuple(imports), intermediates, tuple(sorted(exclusions)), tuple(sorted(impacts.items())),
                     sum(impacts.values(), Impact()))
