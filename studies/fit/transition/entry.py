"""Household-financed purchase and reopening of an inactive establishment."""

from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil

from studies.fit.firms import bank
from studies.fit.growing.model import WAGE_SHARE


INACTIVE_QUARTERS = 4
LIQUIDATION_DIVISOR = 4
PAYROLL_SHARE = Fraction(str(WAGE_SHARE))


@dataclass(frozen=True, slots=True)
class Sale:
    seed: tuple[int, ...]
    recovery: tuple[int, ...]
    entered: tuple[bool, ...]


def _budget(old, prior, months, protected=0, purchases=None):
    locked = prior.high_savings.locked if prior.high_savings is not None else 0
    if type(months) is not int or months < 0:
        raise ValueError("invalid consumption buffer")
    if purchases is None:
        purchases = old.high
    if any(type(v) is not int or v < 0 for v in (protected, purchases)):
        raise ValueError('invalid household entry reserve')
    reserve = (purchases * old.quote * months + 2) // 3 + protected
    return max(0, old.book.high - locked - reserve)


def _reopen(prior, entered):
    return replace(prior, active=tuple(a or b for a, b in zip(prior.active, entered, strict=True)),
                   confidence=tuple(0. if fresh else confidence for confidence, fresh in
                                    zip(prior.confidence, entered, strict=True)))


def validate(old, prior, row, state, sale, *, months=1, protected=0, purchases=None):
    """Reconcile equity seed, bank recovery and title transfer before operations."""
    before, after = old.book, row.book
    seeded, recovered = sum(sale.seed), sum(sale.recovery)
    if (not all(entered == (seed > 0) and (entered or recovery == 0) and (not entered or not live)
                for entered, seed, recovery, live in
                zip(sale.entered, sale.seed, sale.recovery, prior.active, strict=True))
            or seeded + recovered > _budget(old, prior, months, protected, purchases)
            or after.high != before.high - seeded - recovered
            or after.cash != tuple(cash + seed for cash, seed in zip(before.cash, sale.seed, strict=True))
            or after.deposits != before.deposits - recovered
            or after.equity != before.equity + recovered
            or replace(after, high=before.high, cash=before.cash) != before
            or row != replace(old, book=after)
            or state != _reopen(prior, sale.entered)):
        raise ArithmeticError("entry ledger does not reconcile")


def opening(old, prior, initial, age, loss, *, enabled=True, months=1, protected=0,
            plant=None, purchases=None):
    """Acquire eligible estates in firm order using unlocked household deposits.

    Returns the row and state to use as the new quarter's opening inputs, and
    the opening transaction. The caller clears recorded estate losses on entry.
    """
    firms = old.book.SIZE
    for values in (age, loss):
        bank._vector(values, firms)
    if type(enabled) is not bool:
        raise ValueError("entry switch must be boolean")
    seed = [0] * firms
    recovery = [0] * firms
    if enabled:
        remaining = _budget(old, prior, months, protected, purchases)
        eligible = prior.capital if plant is None else plant
        for i, live in enumerate(prior.active):
            if live or age[i] < INACTIVE_QUARTERS or not eligible[i]:
                continue
            payroll = ceil(old.quote * PAYROLL_SHARE * initial.sales[i])
            liquidation = old.quote * (eligible[i] + prior.inventory[i]) // LIQUIDATION_DIVISOR
            proceeds = min(loss[i], liquidation)
            if payroll and payroll + proceeds <= remaining:
                seed[i] = payroll
                recovery[i] = proceeds
                remaining -= payroll + proceeds

    sale = Sale(tuple(seed), tuple(recovery), tuple(value > 0 for value in seed))
    if not any(sale.entered):
        return old, prior, sale
    book = replace(old.book, high=old.book.high - sum(seed) - sum(recovery),
                   cash=tuple(cash + amount for cash, amount in zip(old.book.cash, seed, strict=True)))
    row = replace(old, book=book)
    state = _reopen(prior, sale.entered)
    validate(old, prior, row, state, sale, months=months, protected=protected, purchases=purchases)
    return row, state, sale
