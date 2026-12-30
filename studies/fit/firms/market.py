"""Exploratory integer supplier market; lots and nominal ticks stay distinct.

Buyers commit opening funds before receiving any sales revenue. There is one
clearing round: shortages release money but do not trigger replacement orders.
Self supply competes for physical stock and never creates a nominal payment.
"""

from dataclasses import dataclass

from ..network.allocation import KEYS, orders, split

_SIZE = len(KEYS)


@dataclass(frozen=True, slots=True)
class Result:
    shipments: tuple[tuple[int, ...], ...]
    investment: tuple[int, ...]
    remaining: tuple[int, ...]
    cash: tuple[int, ...]
    payments: tuple[tuple[int, ...], ...]
    denied: tuple[int, ...]
    unfilled: tuple[int, ...]
    receipts: tuple[int, ...]


def _vector(value: tuple[int, ...]) -> None:
    if len(value) != _SIZE or any(type(x) is not int or x < 0 for x in value):
        raise ValueError("expected five nonnegative integer sector values")


def clear(
    requested: tuple[int, ...],
    matrix: tuple[tuple[int, ...], ...],
    available: tuple[int, ...],
    cash: tuple[int, ...],
    price: int,
) -> Result:
    """Settle buyer-row equipment orders against supplier-column stocks.

    ``requested`` and ``available`` are lots; ``cash`` is post-payroll ticks;
    ``price`` is positive ticks per lot. Matrix weights follow network.KEYS.
    ``denied`` counts lots removed for funding and ``unfilled`` counts remaining
    lots lost to supplier shortages. Supplier receipts exclude self supply.
    Integer pro rata ties use the stable sector order in network.allocation.
    """
    _vector(requested)
    _vector(available)
    _vector(cash)
    if type(price) is not int or price <= 0:
        raise ValueError("price must be positive integer ticks per lot")
    planned = orders(requested, matrix)
    funded = []
    denied = []
    for buyer, row in enumerate(planned):
        external = requested[buyer] - row[buyer]
        affordable = min(external, cash[buyer] // price)
        if affordable < external:
            weights = tuple(0 if supplier == buyer else amount for supplier, amount in enumerate(row))
            reduced = list(split(affordable, weights))
            reduced[buyer] = row[buyer]
            funded.append(reduced)
        else:
            funded.append(list(row))
        denied.append(external - affordable)

    remaining = []
    for supplier, stock in enumerate(available):
        demand = tuple(row[supplier] for row in funded)
        total = sum(demand)
        if total > stock:
            allocated = split(stock, demand)
            for buyer in range(_SIZE):
                funded[buyer][supplier] = allocated[buyer]
            remaining.append(0)
        else:
            remaining.append(stock - total)

    shipments = tuple(tuple(row) for row in funded)
    investment = tuple(map(sum, shipments))
    payments = tuple(tuple(0 if buyer == seller else amount * price for seller, amount in enumerate(row))
                     for buyer, row in enumerate(shipments))
    receipts = tuple(map(sum, zip(*payments)))
    settled = tuple(balance - sum(row) + receipt for balance, row, receipt in zip(cash, payments, receipts))
    unfilled = tuple(wanted - cut - delivered for wanted, cut, delivered in zip(requested, denied, investment))
    return Result(shipments, investment, tuple(remaining), settled, payments, tuple(denied), unfilled, receipts)


def final(total: int, weights: tuple[int, ...], available: tuple[int, ...]) -> tuple[int, ...]:
    """Allocate combined household/public lots, then substitute for shortages.

    First cap the weighted preference allocation at each supplier's inventory.
    Redistribute its shortfall in proportion to remaining physical stocks,
    including suppliers with zero initial preference. No cash is settled here;
    the caller must fund final demand and credit actual seller receipts.
    """
    _vector(weights)
    _vector(available)
    if type(total) is not int or total < 0 or total > sum(available):
        raise ValueError("final demand must be nonnegative integer lots within stock")
    preferred = split(total, weights)
    delivered = tuple(min(wanted, stock) for wanted, stock in zip(preferred, available))
    shortage = total - sum(delivered)
    if not shortage:
        return delivered
    spare = tuple(stock - used for stock, used in zip(available, delivered))
    substitute = split(shortage, spare)
    return tuple(used + extra for used, extra in zip(delivered, substitute))
