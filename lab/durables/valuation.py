"""Exact present costs for specified nominal outlays and discount factors."""

from fractions import Fraction


def present_cost(outlays, discount_factors=None) -> Fraction:
    """Discount signed outlays (including terminal sale and debt settlement once).

    Supply cumulative accumulation factors, beginning with one at time zero.
    For an exact calculation, use integer or rational inputs.
    """
    costs = tuple(outlays)
    factors = (1,) * len(costs) if discount_factors is None else tuple(discount_factors)
    if (len(factors) != len(costs) or (factors and factors[0] != 1) or
            any(type(factor) not in (int, Fraction) or factor <= 0 for factor in factors) or
            any(type(cost) not in (int, Fraction) for cost in costs)):
        raise ValueError("provide rational outlays and positive cumulative discount factors")
    return sum((Fraction(cost) / factor for cost, factor in zip(costs, factors)), Fraction(0))
