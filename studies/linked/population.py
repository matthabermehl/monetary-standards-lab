"""Annual cohorts and quarterly pension and essential goods quantities."""

from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from math import isfinite

from lab.pool import prorate
from studies.grid.demography import AXES, LAST_YEAR, _population_path


OPENING_NEEDS = 300_000
GROUPS = (0, 1, 2)  # Low-income workers, high-income workers, retirees.


@dataclass(frozen=True, slots=True)
class Population:
    workers: float
    children: float
    retirees: float
    total: float
    labour: float
    needs: tuple[int, int, int]


def _proportional(total, weights):
    awards = prorate(total, dict(zip(GROUPS, weights, strict=True)))
    return tuple(awards.get(group, 0) for group in GROUPS)


def population(quarter: int, fertility: float, migration: str, longevity: str) -> Population:
    """Read the synthetic cohort snapshot available at the start of the quarter."""
    if type(quarter) is not int or not 0 <= quarter <= 4 * (LAST_YEAR + 1):
        raise ValueError("quarter outside the cohort path")
    if type(fertility) not in (float, int) or not isfinite(fertility) or fertility < 0:
        raise ValueError("expected nonnegative finite fertility")
    if migration not in AXES["migration"] or longevity not in AXES["longevity"]:
        raise ValueError("unsupported migration or longevity case")
    return _at_year(max(quarter - 1, 0) // 4, fertility, migration, longevity)


@cache
def _at_year(year, fertility, migration, longevity):
    path = _population_path(fertility, migration, longevity)
    return from_mass(path[year], path[0])


def from_mass(today, opening):
    workers = Fraction(today.workers)
    children = Fraction(today.children)
    retirees = Fraction(today.retirees)
    household = (workers + children) / 2
    opening_total = sum(map(Fraction, (opening.workers, opening.children, opening.retirees)))
    total = workers + children + retirees
    need = round(OPENING_NEEDS * total / opening_total)
    return Population(today.workers, today.children, today.retirees, float(total),
                      today.workers / opening.workers, _proportional(need, (household, household, retirees)))


def _require_integer(value: int, label: str, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"invalid {label}")


def pension(pop: Population, payroll: int) -> tuple[int, int]:
    """Return accrued pension and the payroll-funded transfer in whole ticks."""
    _require_integer(payroll, "payroll")
    if pop.workers <= 0:
        raise ValueError("pension formula requires a positive workforce")
    owed = round(payroll * Fraction(35, 100) * Fraction(pop.retirees) / Fraction(pop.workers))
    return owed, min(owed, payroll // 5)


def _require_triple(values: tuple[int, int, int], label: str) -> None:
    if len(values) != len(GROUPS):
        raise ValueError(f"expected three groups for {label}")
    for value in values:
        _require_integer(value, label)


def allocate(available: int, requested: tuple[int, int, int],
             needs: tuple[int, int, int]) -> tuple[int, int, int]:
    """Fill affordable essential orders before allocating discretionary goods."""
    _require_integer(available, "available goods")
    _require_triple(requested, "orders")
    _require_triple(needs, "essential needs")
    essential = tuple(min(order, need) for order, need in zip(requested, needs, strict=True))
    if available < sum(essential):
        return _proportional(available, essential)
    excess_orders = tuple(order - minimum for order, minimum in zip(requested, essential, strict=True))
    discretionary = _proportional(min(available - sum(essential), sum(excess_orders)), excess_orders)
    return tuple(minimum + extra for minimum, extra in zip(essential, discretionary, strict=True))


def gaps(needs: tuple[int, int, int], wallets: tuple[int, int, int], price: int,
         delivered: tuple[int, int, int]) -> tuple[int, int]:
    """Return unaffordable needs and unfilled affordable needs in physical lots.

    The caller supplies checkout balances and places at least each group's attainable
    essential order. Without that order rule, the second gap also contains voluntary
    forgoing of feasible purchases.
    """
    _require_triple(needs, "essential needs")
    _require_triple(wallets, "checkout wallets")
    _require_triple(delivered, "deliveries")
    _require_integer(price, "price", 1)
    unaffordable = unfilled = 0
    for need, cash, received in zip(needs, wallets, delivered, strict=True):
        capacity = cash // price
        if received > capacity:
            raise ValueError("delivery exceeded checkout balance")
        affordable = min(need, capacity)
        unaffordable += need - affordable
        unfilled += max(0, affordable - received)
    return unaffordable, unfilled
