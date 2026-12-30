"""Exact dynamic firm clearing, with opening-cash funding and one stock round."""

from dataclasses import dataclass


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


def _vector(values, n):
    if len(values) != n or any(type(x) is not int or x < 0 for x in values):
        raise ValueError("expected matching nonnegative integer firm values")


_MATRICES = {}  # At most 64 immutable matrices, retained with identity keys.


def _metadata(matrix):
    cached = _MATRICES.get(id(matrix))
    if cached is not None and cached[0] is matrix:
        return cached[1]
    n = len(matrix)
    rows = []
    for row in matrix:
        _vector(row, n)
        rows.append((sum(row), tuple(i for i, value in enumerate(row) if value)))
    metadata = tuple(rows)
    if len(_MATRICES) >= 64:
        del _MATRICES[next(iter(_MATRICES))]
    _MATRICES[id(matrix)] = (matrix, metadata)
    return metadata


def _split(total, weights, denominator, active):
    """Unchecked hot-path largest remainder; caller validates all inputs."""
    shares = [0] * len(weights)
    if not total:
        return shares
    if not denominator:
        raise ValueError("positive allocation requires positive total weight")
    remainders = []
    left = total
    for i in active:
        share, remainder = divmod(total * weights[i], denominator)
        shares[i] = share
        left -= share
        remainders.append((-remainder, i))
    if left:
        remainders.sort()
        for _, i in remainders[:left]:
            shares[i] += 1
    return shares


def clear(requested, matrix, available, cash, price):
    """Settle buyer rows against supplier columns, in stable input order.

    Lots and ticks are nonnegative exact integers, with positive ticks/lot
    ``price``. Opening cash funds external orders before any sales receipts.
    Self supply uses physical inventory and no cash. Funding cuts precede
    supplier rationing. Neither released funds nor shortages trigger reorders.
    """
    n = len(requested)
    _vector(requested, n)
    _vector(available, n)
    _vector(cash, n)
    if type(price) is not int or price <= 0:
        raise ValueError("price must be positive integer ticks per lot")
    if len(matrix) != n:
        raise ValueError("expected one supplier row per firm")
    # Accept immutable tuple matrices directly without copying in millions of
    # repeated calls. Other sequences receive the same validation and semantics.
    if type(matrix) is not tuple or any(type(row) is not tuple for row in matrix):
        matrix = tuple(tuple(row) for row in matrix)
    metadata = _metadata(matrix)
    funded = []
    denied = []
    for buyer, (wanted, weights, (denominator, active)) in enumerate(zip(requested, matrix, metadata)):
        row = _split(wanted, weights, denominator, active)
        external = wanted - row[buyer]
        affordable = min(external, cash[buyer] // price)
        denied.append(external - affordable)
        if affordable < external:
            own = row[buyer]
            row[buyer] = 0
            row = _split(affordable, row, external, (i for i in active if i != buyer))
            row[buyer] = own
        funded.append(row)
    remaining = []
    for seller, stock in enumerate(available):
        demand = [row[seller] for row in funded]
        total = sum(demand)
        if total > stock:
            allocation = _split(stock, demand, total, (i for i, value in enumerate(demand) if value))
            for buyer, row in enumerate(funded):
                row[seller] = allocation[buyer]
            remaining.append(0)
        else:
            remaining.append(stock - total)
    investment = []
    payments = []
    receipts = [0] * n
    settled = list(cash)
    for buyer, row in enumerate(funded):
        investment.append(sum(row))
        paid = [0] * n
        for seller, amount in enumerate(row):
            if seller != buyer:
                value = amount * price
                paid[seller] = value
                receipts[seller] += value
                settled[seller] += value
                settled[buyer] -= value
        payments.append(tuple(paid))
    unfilled = tuple(wanted - cut - delivered for wanted, cut, delivered in zip(requested, denied, investment))
    return Result(tuple(map(tuple, funded)), tuple(investment), tuple(remaining), tuple(settled), tuple(payments), tuple(denied), unfilled, tuple(receipts))


def final(total, weights, available):
    """Allocate funded final lots by preferences, substituting spare inventory."""
    n = len(weights)
    _vector(weights, n)
    _vector(available, n)
    if type(total) is not int or total < 0 or total > sum(available):
        raise ValueError("final demand must be nonnegative integer lots within stock")
    preferred = _split(total, weights, sum(weights), (i for i, w in enumerate(weights) if w))
    delivered = [min(wanted, stock) for wanted, stock in zip(preferred, available)]
    shortage = total - sum(delivered)
    if shortage:
        spare = [stock - used for stock, used in zip(available, delivered)]
        extra = _split(shortage, spare, sum(spare), (i for i, w in enumerate(spare) if w))
        return tuple(used + addition for used, addition in zip(delivered, extra))
    return tuple(delivered)


def expand(matrix, sizes=(4, 1), *, concentrated=True):
    """Expand five sectors to adjacent firms, largest first in each sector.

    Each buyer's sector mix stays exactly proportional to its source row.
    Default large buyers use 85/15 supplier weights and small buyers 60/40;
    weighting buyers 4/1 recovers 80/20. With more size classes, middle buyers
    use proportional shares and the largest/smallest receive balanced shifts.
    ``concentrated=False`` uses proportional supplier weights for every buyer.
    """
    if len(matrix) != 5:
        raise ValueError("expected a five-sector matrix")
    for row in matrix:
        _vector(row, 5)
    if not sizes or any(type(x) is not int or x <= 0 for x in sizes) or any(a < b for a, b in zip(sizes, sizes[1:])):
        raise ValueError("sizes must be positive integers in descending order")
    if type(concentrated) is not bool:
        raise ValueError("concentrated must be boolean")
    k = len(sizes)
    rows = []
    for sector_row in matrix:
        for buyer in range(k):
            shares = list(sizes)
            if concentrated and k > 1:
                shares = [4 * x for x in sizes]
                shift = sizes[-1] if buyer == 0 else -sizes[0] if buyer == k - 1 else 0
                shares[0] += shift
                shares[-1] -= shift
            rows.append(tuple(weight * share for weight in sector_row for share in shares))
    return tuple(rows)
