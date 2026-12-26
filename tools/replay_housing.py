"""Reconcile a synthetic rental queue against each family's known wait."""
from dataclasses import dataclass
from fractions import Fraction

from lab.households import (
    Basket, Budget, Household, Housing, Need, Plan, RentalOffer, Work,
    aggregate_hardship, clear_quarter,
)


@dataclass(frozen=True)
class Replay:
    person_quarters: int
    without_housing: int
    mean_shortfall: Fraction
    closing_cash: int


def replay(*, households: int = 3000, slots: int = 50, quarters: int = 60) -> Replay:
    """All families apply in the first quarter. Occupied units stay occupied."""
    if any(type(n) is not int or n <= 0 for n in (households, quarters)):
        raise ValueError("positive household and quarter counts required")
    basket = Basket("local", 2, (
        Need("housing", 1, 30, Fraction(1, 4)),
        Need("food", 4, 10, Fraction(1, 4)),
        Need("heat", 2, 10, Fraction(1, 4)),
        Need("transport", 2, 5, Fraction(1, 4)),
    ))
    work = Work(40, Fraction(5, 2))
    offer = RentalOffer("local", Housing("rental", 1, 30), slots)
    states = [Household(i, 2, "local", 0) for i in range(1, households + 1)]
    depth = Fraction(0)
    people = missing = 0
    for q in range(1, quarters + 1):
        # Reverse submission to expose any accidental priority by arrival order.
        plans = (Plan(Budget(h, basket, work), seek_rental=h.housing is None)
                 for h in reversed(states))
        rows = clear_quarter(q, plans, (offer,))
        states = [row.state for row in rows]
        totals = aggregate_hardship(rows)
        people += totals.person_quarters
        missing += totals.hardship_person_quarters
        depth += totals.shortfall_person_quarters
        waiting = max(households - slots * q, 0)
        if (totals.person_quarters != 2 * households
                or totals.hardship_person_quarters != 2 * waiting
                or totals.shortfall_person_quarters != Fraction(waiting, 2)):
            raise AssertionError(f"quarter {q} lost a person or miscounted housing")
        for i, h in enumerate(states, 1):
            # Each waiting quarter leaves the unused 30 ticks in the budget.
            wait = min((i - 1) // slots, q) if slots else q
            if (h.household_id != i or h.liquid_ticks != 30 * wait
                    or (h.housing is None) != (wait == q)):
                raise AssertionError(f"wrong cash or tenancy for household {i} at {q}")
    return Replay(people, missing, depth / people, sum(h.liquid_ticks for h in states))


if __name__ == "__main__":
    result = replay()
    print(f"Synthetic rental queue over {result.person_quarters:,} person-quarters")
    print(f"Without housing service: {result.without_housing:,} person-quarters")
    print(f"Mean essential shortfall: {result.mean_shortfall}")
    print(f"Closing household cash: {result.closing_cash:,} ticks")
