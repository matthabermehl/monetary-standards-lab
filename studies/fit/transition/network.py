"""Quarterly qualification and finite reallocation of equipment orders."""

from dataclasses import dataclass

from studies.fit.network.allocation import split


QUALIFY_QUARTERS = 2
INVENTORY_DIVISOR = 2
DISPATCH_DIVISOR = 4
COST_DIVISOR = 20

Lots = tuple[int, ...]
Matrix = tuple[Lots, ...]


@dataclass(frozen=True, slots=True)
class State:
    outage: Lots
    dispatch: Lots


@dataclass(frozen=True, slots=True)
class Plan:
    state: State | None
    matrix: Matrix
    redirected: Matrix
    capacity: Lots
    resource_cost: Lots
    blocked: Lots


def _lots(values, firms):
    if len(values) != firms or any(type(value) is not int or value < 0 for value in values):
        raise ValueError("expected nonnegative integer values in firm order")


def _assign(demand, routes, capacity):
    """Split proposals by link weight and ration competing buyers by lot demand."""
    firms = len(demand)
    moved = [[0] * firms for _ in demand]
    spare = list(capacity)
    left = list(demand)
    while any(left) and any(spare):
        weights = [tuple(w if space else 0 for w, space in zip(row, spare)) for row in routes]
        offers = [split(lots, row) if lots and any(row) else (0,) * firms
                  for lots, row in zip(left, weights)]
        if not any(map(any, offers)):
            break
        for seller, offers_to_seller in enumerate(zip(*offers)):
            total = sum(offers_to_seller)
            accepted = (split(spare[seller], offers_to_seller) if total > spare[seller]
                        else offers_to_seller)
            for buyer, lots in enumerate(accepted):
                moved[buyer][seller] += lots
                left[buyer] -= lots
                spare[seller] -= lots
    return tuple(map(tuple, moved))


def plan(matrix: Matrix, state: State | None, *, active: tuple[bool, ...],
         shipments: Matrix, inventory: Lots, requested: Lots,
         available: tuple[bool, ...] | None = None, enabled: bool = True) -> Plan:
    """Map prior-close evidence and today's approved lots to a clearing matrix.

    ``active``, ``shipments`` and ``inventory`` describe the previous close.
    ``available`` optionally excludes current defaults or recognizes re-openings
    without treating them as observations of supplier qualification.
    """
    firms = len(matrix)
    if available is None:
        available = active
    for flags in (active, available):
        if len(flags) != firms or any(type(flag) is not bool for flag in flags):
            raise ValueError("expected operating flags in firm order")
    for values in (inventory, requested):
        _lots(values, firms)
    if len(shipments) != firms or type(enabled) is not bool:
        raise ValueError("expected one shipment row per firm and a boolean switch")
    for row in (*matrix, *shipments):
        _lots(row, firms)

    original = tuple(split(lots, row) for lots, row in zip(requested, matrix))
    blocked = tuple(sum(lots for lots, live in zip(row, available) if not live)
                    for row in original)
    zero = (0,) * firms
    if not enabled:
        return Plan(state, matrix, (zero,) * firms, zero, zero, blocked)

    past_outage = state.outage if state else zero
    past_dispatch = state.dispatch if state else zero
    for values in (past_outage, past_dispatch):
        _lots(values, firms)
    external = tuple(sum(column) - column[seller]
                     for seller, column in enumerate(zip(*shipments)))
    outage = tuple(0 if live else count + 1 for live, count in zip(active, past_outage))
    dispatch = tuple(count + 1 if live and lots else 0
                     for live, lots, count in zip(active, external, past_dispatch))
    state = State(outage, dispatch)
    capacity = tuple(min(stock // INVENTORY_DIVISOR, lots // DISPATCH_DIVISOR)
                     if live and age >= QUALIFY_QUARTERS else 0
                     for live, age, stock, lots in zip(available, dispatch, inventory, external))
    failed = tuple(not live and age >= QUALIFY_QUARTERS for live, age in zip(available, outage))
    stranded = tuple(tuple(lots if closed else 0 for lots, closed in zip(row, failed))
                     if available[buyer] else zero for buyer, row in enumerate(original))
    # Use original external links for compatibility. A positive old weight can
    # qualify even when it rounds to no lots in this particular order.
    routes = tuple(tuple(weight if seller != buyer else 0 for seller, weight in enumerate(row))
                   for buyer, row in enumerate(matrix))
    redirected = _assign(tuple(map(sum, stranded)), routes, capacity)
    weights = []
    left_blocked = []
    for row, baseline, candidates, added, missing in zip(matrix, original, stranded, redirected, blocked):
        moved = sum(added)
        if moved:
            removed = split(moved, candidates)
            row = tuple(before - gone + new for before, gone, new in zip(baseline, removed, added))
        weights.append(row)
        left_blocked.append(missing - moved)
    costs = tuple((sum(column) + COST_DIVISOR - 1) // COST_DIVISOR for column in zip(*redirected))
    routed = tuple(weights) if any(map(any, redirected)) else matrix
    return Plan(state, routed, redirected, capacity, costs, tuple(left_blocked))


def charge(plan: Plan, goods: Lots) -> tuple[Lots, Lots]:
    """Consume retooling lots before clearing, leaving redirected stock on offer."""
    _lots(goods, len(plan.resource_cost))
    usable = tuple(stock - cost for stock, cost in zip(goods, plan.resource_cost))
    if any(stock < sum(column) for stock, column in zip(usable, zip(*plan.redirected))):
        raise ArithmeticError("goods stock cannot cover planned switching and its resource cost")
    return usable, plan.resource_cost
