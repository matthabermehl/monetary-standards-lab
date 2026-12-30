"""Conserve integer investment lots when allocating orders across suppliers."""

KEYS = ("extraction", "construction", "manufacturing", "transportation", "other")


def split(total: int, weights: tuple[int, ...]) -> tuple[int, ...]:
    """Apportion integer lots by largest remainder, with ties in input order."""
    if type(total) is not int or total < 0 or any(type(weight) is not int or weight < 0 for weight in weights):
        raise ValueError("allocation requires nonnegative integers")
    if total == 0:
        return (0,) * len(weights)
    denominator = sum(weights)
    if denominator == 0:
        raise ValueError("positive allocation requires positive total weight")
    shares = []
    remainders = []
    leftover = total
    for weight in weights:
        share, remainder = divmod(total * weight, denominator)
        shares.append(share)
        remainders.append(remainder)
        leftover -= share
    if leftover:
        # Python's stable sort retains sector order when remainders are equal.
        priority = sorted(range(len(weights)), key=remainders.__getitem__, reverse=True)
        for index in priority[:leftover]:
            shares[index] += 1
    return tuple(shares)


def orders(delivered: tuple[int, ...], matrix: tuple[tuple[int, ...], ...]) -> tuple[tuple[int, ...], ...]:
    """Return buyer rows and supplier columns, both in KEYS order."""
    size = len(KEYS)
    if len(delivered) != size or len(matrix) != size or any(len(row) != size for row in matrix):
        raise ValueError("expected one supplier weight per buyer and sector")
    return tuple(split(total, weights) for total, weights in zip(delivered, matrix))


def receipt_totals(flows: tuple[tuple[int, ...], ...]) -> tuple[int, ...]:
    """Sum the supplier columns of a flow matrix in KEYS order."""
    size = len(KEYS)
    if len(flows) != size or len(flows[0]) != size:
        raise ValueError("expected one order flow per buyer and sector")
    return tuple(map(sum, zip(*flows, strict=True)))
