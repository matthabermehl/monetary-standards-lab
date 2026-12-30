"""Working-capital quotes and settlement using the shared loss-bearing bank."""
from dataclasses import dataclass
from types import SimpleNamespace

from studies.fit.firms import bank
from studies.fit.growing.model import coupon_ticks
from studies.fit.network.allocation import split


@dataclass(frozen=True, slots=True)
class Quote:
    funding: bank.Funding
    term: tuple[int, ...]
    collateral: tuple[int, ...]
    cuts: tuple[int, ...]
    buffers: tuple[int, ...]

    @property
    def spread(self):
        return self.funding.spread


@dataclass(frozen=True, slots=True)
class Metrics:
    invoices: tuple[int, ...]
    expected_receipts: tuple[int, ...]
    requested_line: tuple[int, ...]
    underwriting_cut: tuple[int, ...]
    next_service: tuple[int, ...]


def _principal(debt):
    return (debt + 99) // 100


def _service(debt, rate, spread):
    return _principal(debt) + coupon_ticks(debt, rate, spread)


def provisional(arm, p, policy, old, prior, price, signal, rate):
    """Quote term-only funding before approvals. The caller posts no transfers."""
    term, cuts, buffers, collateral = [], [], [], []
    quarterly = (1 + old.annual_rate + prior.spread) ** .25 - 1
    for i, debt in enumerate(old.book.debt):
        profile = policy.funds[i // 2]
        revenue = price * (prior.sales[i] - prior.shipments[i][i])
        small = policy.heterogeneous and i % 2
        liquidity = (.625 if small else 1.09375) if policy.heterogeneous else 1.
        leverage = (1.25 if small else .9375) if policy.heterogeneous else 1.
        buffer = round(revenue * liquidity * (profile.cash if policy.measured else 1.2))
        desired = round(revenue * leverage * (profile.debt if policy.measured else 2.))
        target = desired
        if policy.measured and quarterly > 0:
            target = min(target, int(profile.margin * revenue /
                                     (max(1., profile.coverage / 2) * quarterly)))
        surviving_debt = debt - _principal(debt)
        core = max(surviving_debt, target) if prior.active[i] else surviving_debt
        plant = prior.capital[i] * price
        if i < 2:
            plant = round(plant * signal.collateral)
        term.append(core)
        cuts.append(max(0, desired - core))
        buffers.append(buffer)
        collateral.append(plant + revenue)
    term, collateral = tuple(term), tuple(collateral)
    result = old.book.fund(arm, term, collateral, old.annual_rate, prior.spread, retain=p.retain)
    cuts = tuple(0 if failed else cut for failed, cut in zip(result.defaults, cuts))
    return Quote(result, term, collateral, cuts, tuple(buffers))


def _orders_and_receipts(old, prior, policy, planned, price, payroll, approved, rate, quote):
    """Forecast only repeat final demand and independently cash-backed orders."""
    opening = old.book
    funding = quote.funding
    active = tuple(opens and not fails for opens, fails in zip(prior.active, funding.defaults))
    size = len(active)
    invoices, own = [0] * size, [0] * size
    incoming = [0] * size
    for buyer, amount in enumerate(approved):
        if not active[buyer] or not amount:
            continue
        order = split(amount, policy.matrix[buyer])
        own[buyer] = order[buyer]
        external = amount - own[buyer]
        invoices[buyer] = external * price
        if not external:
            continue
        # Do not finance a line with orders dependent on the same extension
        # of credit. Include scheduled debt service ahead of buyer spending.
        debt = opening.debt[buyer]
        available = (opening.cash[buyer] - funding.due[buyer] - _principal(debt)
                     - payroll[buyer] - _service(funding.book.debt[buyer], rate, quote.spread))
        affordable = min(external, max(0, available) // price)
        if not affordable:
            continue
        if affordable < external:
            order = split(affordable, order[:buyer] + (0,) + order[buyer + 1:])
        for seller, lots in enumerate(order):
            if seller != buyer:
                incoming[seller] += lots

    receipts = tuple(
        price * min(max(0, stock + output - self_supply), (last_final + firm_orders) // 2)
        if operates else 0
        for stock, output, self_supply, last_final, firm_orders, operates in
        zip(prior.inventory, planned, own, prior.final, incoming, active)
    )
    return tuple(invoices), receipts, active


def _line_limit(request, receipts, core, rate, spread):
    """Largest draw whose principal and next installment fit projected receipts."""
    high = min(request, receipts)
    if not high:
        return 0
    high_slack = receipts - high - _service(core + high, rate, spread)
    if high_slack >= 0:
        return high
    low = 0
    low_slack = receipts - _service(core, rate, spread)
    if low_slack <= 0:
        return 0
    # Exact monotone search. The coupon and amortization are almost linear,
    # so interpolation usually identifies the last affordable tick immediately.
    while high - low > 1:
        width = high - low
        offset = low_slack * width // (low_slack - high_slack)
        draw = low + max(1, min(width - 1, offset))
        slack = receipts - draw - _service(core + draw, rate, spread)
        if slack == 0:
            return draw
        if slack > 0:
            low, low_slack = draw, slack
        else:
            high, high_slack = draw, slack
    return low


def underwrite(arm, p, policy, old, prior, planned, price, unit_pay, signal, approved, rate,
               *, quote=None):
    """Settle one funding decision from the opening book and current approvals."""
    if quote is None:
        quote = provisional(arm, p, policy, old, prior, price, signal, rate)
    payroll = tuple(round(output * unit_pay) for output in planned)
    invoices, receipts, active = _orders_and_receipts(old, prior, policy, planned, price, payroll,
                                                      approved, rate, quote)
    requested = tuple(max(0, pay + invoice - cash) if operates else 0
                      for pay, invoice, cash, operates in
                      zip(payroll, invoices, quote.funding.book.cash, active))

    # Credit may lift the closing spread. Bound it with pre-retention equity
    # and the largest possible loan, before haircut or bank-wide rationing.
    capital = quote.funding.book.equity - quote.funding.retained
    maximum_loan = sum(core + min(request, revenue) for core, request, revenue, operates in
                       zip(quote.term, requested, receipts, active) if operates)
    spread = bank.spread(SimpleNamespace(loan=maximum_loan, equity=capital))
    allowed = tuple(_line_limit(request, revenue, core, rate, spread)
                    for request, revenue, core in zip(requested, receipts, quote.term))
    if any(allowed):
        targets = tuple(core + line for core, line in zip(quote.term, allowed))
        funding = old.book.fund(arm, targets, quote.collateral, old.annual_rate, prior.spread,
                                retain=p.retain)
    else:
        funding = quote.funding
    bridge = tuple(max(0, debt - core) for debt, core in zip(funding.book.debt, quote.term))
    service = tuple(_service(debt, rate, funding.spread) for debt in funding.book.debt)
    buffers = tuple(max(buffer, due) for buffer, due in zip(quote.buffers, service))
    cuts = tuple(request - line for request, line in zip(requested, allowed))
    return funding, bridge, quote.cuts, buffers, Metrics(invoices, receipts, requested, cuts, service)
