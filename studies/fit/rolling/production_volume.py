"""Chain Fisher measures for funded imported goods and separate inventory stocks."""
from dataclasses import replace
from math import isclose, sqrt

from studies.fit.public import volume as base


def basket(row, detail, previous):
    ordinary = base._basket(row, detail, previous)
    if not hasattr(detail, "inputs"):
        return ordinary
    flow = detail.inputs
    if previous is not None and previous.period + 1 != row.period:
        raise ValueError("nonconsecutive inventory accounts")
    if previous is not None and any(flow.opening_use):
        raise ValueError("opening input-use imputation in a realized transition")
    imports = sum(flow.received) + sum(flow.equipment)
    used = sum(flow.used) + sum(flow.opening_use)
    inventory = sum(flow.received) - used
    quote = detail.trade.import_quote
    if sum(flow.paid) != imports * quote and previous is not None:
        raise ArithmeticError("bill does not reconcile to intermediate and equipment imports")
    lines = list(ordinary.lines)
    for i, lots in ((6, sum(flow.equipment)), (9, -imports), (10, inventory)):
        lines[i] += (base._Line(quote, lots),)
    result = replace(ordinary, lines=tuple(lines))
    value = result.values_at(result)
    expected = ordinary.values_at(ordinary).output - quote * used
    if not isclose(value.output, expected, rel_tol=1e-13, abs_tol=.5):
        raise ArithmeticError("expenditure and domestic value added disagree")
    return result


def _growth(period, field, current, prior, prior_at_current, current_at_prior):
    laspeyres, paasche = base._fisher(
        period, getattr(prior, field), getattr(prior_at_current, field),
        getattr(current_at_prior, field), getattr(current, field))
    return sqrt(laspeyres * paasche)


def measure(rows, details):
    """Include purchases once in imports and immediately net their domestic uses."""
    previous_row = previous = None
    indices = []
    for row, detail in zip(rows, details, strict=True):
        current = basket(row, detail, previous_row)
        nominal = current.values_at(current)
        if previous is None:
            if min(nominal.consumption, nominal.business, nominal.output) <= 0:
                raise ValueError("nonpositive opening valuation")
            index = base.Volume(nominal.consumption / row.price, nominal.output / row.quote,
                                row.price, nominal.business / row.quote, nominal,
                                base.Breakdown(*(0 for _ in nominal)))
        else:
            prior = indices[-1]
            prior_at_current = previous.values_at(current)
            current_at_prior = current.values_at(previous)
            c, y, b = (_growth(row.period, k, nominal, prior.nominal, prior_at_current, current_at_prior)
                        for k in ("consumption", "output", "business"))
            contribution = base._contribution(prior.nominal, prior_at_current, current_at_prior, nominal, y)
            index = base.Volume(prior.consumption * c, prior.output * y,
                                prior.price * nominal.consumption / prior.nominal.consumption / c,
                                prior.business * b, nominal, contribution)
        indices.append(index)
        previous_row, previous = row, current
    return tuple(indices)


def business_growth(old, row, prior, detail):
    # The opening basket can infer its finished-stock flow from resource use.
    # Its imported flow is supplied by the separate inventory account.
    before = basket(old, prior, None)
    after = basket(row, detail, old)
    return _growth(row.period, "business", after.values_at(after), before.values_at(before),
                   before.values_at(after), after.values_at(before))
