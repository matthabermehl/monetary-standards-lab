"""Dated trade claims and secured commitments for the renewal diagnostic."""

from dataclasses import dataclass, replace
from types import SimpleNamespace

from studies.fit.firms import bank
from studies.fit.network.allocation import split
from studies.fit.renewal import underwriting

Matrix = tuple[tuple[int, ...], ...]
Ticks = tuple[int, ...]
DEFER_DIVISOR = 4
LIMIT_DIVISOR = 4


@dataclass(frozen=True, slots=True)
class Collections:
    book: bank.Book
    paid: Matrix
    losses: Matrix


@dataclass(frozen=True, slots=True)
class Facility:
    trade_cash: Matrix
    final_cash: Ticks
    limit: Ticks


def _matrix(values, size):
    if type(values) is not tuple or len(values) != size:
        raise ValueError("expected one immutable payment row per firm")
    for i, row in enumerate(values):
        bank._vector(row, size)
        if row[i]:
            raise ValueError("self supply creates no invoice")


def _gross(shipments, price):
    if type(price) is not int or price <= 0:
        raise ValueError("expected positive integer ticks per lot")
    n = len(shipments)
    for row in shipments:
        bank._vector(row, n)
    return tuple(tuple(lots * price if i != j else 0 for j, lots in enumerate(row))
                 for i, row in enumerate(shipments))


def _receipts(payments):
    return tuple(map(sum, zip(*payments, strict=True)))


def cash_delta(claims: Matrix) -> Ticks:
    """Cash restored to buyers and removed from sellers when deferring claims."""
    return tuple(sum(row) - incoming for row, incoming in zip(claims, _receipts(claims), strict=True))


def _dispatch_claims(payments):
    return tuple(tuple(x // DEFER_DIVISOR for x in row) for row in payments)


def _apply(cash, delta):
    return tuple(x + d for x, d in zip(cash, delta, strict=True))


def opening(book, shipments, price, *, rate=0., spread=0.):
    """Back out unpaid opening deliveries from the inherited cash settlement."""
    gross = _gross(shipments, price)
    _matrix(gross, book.SIZE)
    targets = _dispatch_claims(gross)
    # Reclassify only the opening seller cash above mandatory bank service.
    # Allocate a constrained seller's limit across its customers in proportion
    # to the targeted deferral for each, using the project's stable split rule.
    surplus = tuple(max(0, cash - underwriting._service(debt, rate, spread))
                    for cash, debt in zip(book.cash, book.debt, strict=True))
    columns = tuple(column if sum(column) <= balance else split(balance, column)
                    for column, balance in zip(zip(*targets, strict=True), surplus, strict=True))
    claims = tuple(zip(*columns, strict=True))
    return replace(book, cash=_apply(book.cash, cash_delta(claims))), claims


def collect(book, claims, rate, spread):
    """Settle one matured vintage out of buyer cash after senior bank service."""
    _matrix(claims, book.SIZE)
    paid = []
    losses = []
    for cash, debt, row in zip(book.cash, book.debt, claims, strict=True):
        due = sum(row)
        available = max(0, cash - underwriting._service(debt, rate, spread)) if due else 0
        settled = row if available >= due else split(available, row)
        paid.append(settled)
        losses.append(tuple(x - y for x, y in zip(row, settled, strict=True)))
    payments = tuple(paid)
    cash = _apply(book.cash, tuple(-d for d in cash_delta(payments)))
    return Collections(replace(book, cash=cash), payments, tuple(losses))


def validate_collections(book, claims, collections, *, rate=None, spread=None):
    """Audit the paired cash and maturity ledger, optionally checking priority."""
    _matrix(claims, book.SIZE)
    _matrix(collections.paid, book.SIZE)
    _matrix(collections.losses, book.SIZE)
    expected_cash = _apply(book.cash, tuple(-d for d in cash_delta(collections.paid)))
    if replace(book, cash=expected_cash) != collections.book:
        raise ArithmeticError("trade collection changed an unpaired balance")
    for i, (face, paid, loss) in enumerate(zip(claims, collections.paid, collections.losses, strict=True)):
        if any(x != y + z for x, y, z in zip(face, paid, loss, strict=True)):
            raise ArithmeticError("trade maturity does not reconcile")
        if sum(paid) > book.cash[i]:
            raise ArithmeticError("trade collection used unfunded buyer cash")
        if rate is not None and spread is not None:
            available = max(0, book.cash[i] - underwriting._service(book.debt[i], rate, spread))
            expected = face if available >= sum(face) else split(available, face)
            if paid != expected:
                raise ArithmeticError("trade collection violated cash priority")


def defer(payments, cash):
    """Convert part of this quarter's gross settlement into next quarter's debt."""
    _matrix(payments, len(cash))
    bank._vector(cash, len(cash))
    # The cash market already reserved the gross payment. Market cash must
    # therefore contain the full incoming dispatch proceeds, even with no final
    # sales or own starting cash. Current claims never finance current orders.
    if any(balance < incoming for balance, incoming in zip(cash, _receipts(payments), strict=True)):
        raise ValueError("gross dispatch receipts are missing from seller cash")
    claims = _dispatch_claims(payments)
    return _apply(cash, cash_delta(claims)), claims


def validate_deferral(payments, claims):
    """Check that the current claims are the exact deferred part of dispatch."""
    _matrix(payments, len(claims))
    _matrix(claims, len(payments))
    if claims != _dispatch_claims(payments):
        raise ArithmeticError("trade deferral does not match one-quarter terms")


def cash_payments(payments, claims):
    """Dispatch-only cash, excluding a valid opening or current claim vintage."""
    _matrix(payments, len(claims))
    _matrix(claims, len(payments))
    cash = tuple(tuple(x - y for x, y in zip(gross, face, strict=True))
                 for gross, face in zip(payments, claims, strict=True))
    if any(x < 0 for row in cash for x in row):
        raise ArithmeticError("trade claim exceeds its underlying shipment")
    return cash


def facility(final, shipments, price, claims=None):
    """Close a conditional commitment from one realized quarter of trading."""
    gross = _gross(shipments, price)
    bank._vector(final, len(gross))
    cash = gross if claims is None else cash_payments(gross, claims)
    return Facility(cash, tuple(lots * price for lots in final),
                    tuple(incoming // LIMIT_DIVISOR for incoming in _receipts(cash)))


def _facility_capacity(facility, active):
    """Recheck prior commitments and receipts against surviving buyers."""
    realized = _receipts(tuple(row for row, survives in zip(facility.trade_cash, active, strict=True)
                               if survives))
    if not realized:
        return (0,) * len(active), (0,) * len(active)
    limits = tuple(min(limit, cash // LIMIT_DIVISOR)
                   for limit, cash in zip(facility.limit, realized, strict=True))
    # Final sales and past customer cash provide evidence for new cash sales.
    # Past invoice face amounts and their eventual collections are excluded.
    receipts = tuple((final + cash) // 2 for final, cash in zip(facility.final_cash, realized, strict=True))
    return limits, receipts


def _enhanced(requested, base, receipts, linked, limits, quote, rate, spread):
    """Test repayment on the combined draw and apply one total collateral cap."""
    targets = []
    for request, ordinary, cash, alternative, limit, core, pledge in zip(
            requested, base, receipts, linked, limits, quote.term, quote.collateral, strict=True):
        ceiling = min(request, ordinary + limit, max(0, pledge // 2 - core))
        if ceiling <= ordinary or alternative <= cash:
            targets.append(ordinary)
        else:
            extra = underwriting._line_limit(ceiling, alternative, core, rate, spread)
            targets.append(max(ordinary, extra))
    return tuple(targets)


def underwrite(arm, p, policy, old, prior, planned, price, unit_pay, signal, approved, rate,
               *, quote=None, facility=None, trade_credit=False):
    """Reprice the dated line, then let the original bank settle and ration it."""
    if facility is None and not trade_credit:
        return underwriting.underwrite(arm, p, policy, old, prior, planned, price, unit_pay,
                                       signal, approved, rate, quote=quote)
    if quote is None:
        quote = underwriting.provisional(arm, p, policy, old, prior, price, signal, rate)
    payroll = tuple(round(output * unit_pay) for output in planned)
    invoices, receipts, active = underwriting._orders_and_receipts(
        old, prior, policy, planned, price, payroll, approved, rate, quote)
    requested = tuple(max(0, pay + invoice - cash) if operates else 0
                      for pay, invoice, cash, operates in zip(payroll, invoices, quote.funding.book.cash, active))
    if trade_credit:
        # Part of the projected current-order cash arrives only at next
        # opening. Assign the original forecast to final sales first.
        receipts = tuple(receipt - max(0, receipt - (final // 2) * price) // DEFER_DIVISOR
                         for receipt, final in zip(receipts, prior.final, strict=True))

    limits, linked = (0,) * len(active), receipts
    if facility is not None and any(requested):
        limits, continuing = _facility_capacity(facility, active)
        linked = tuple(max(receipt, min(amount, price * max(0, stock + output - own)))
                       if limit and request else receipt
                       for receipt, amount, stock, output, own, limit, request in zip(
                           receipts, continuing, prior.inventory, planned,
                           (n - gross // price for n, gross in zip(approved, invoices, strict=True)),
                           limits, requested, strict=True))

    # Price the ordinary option exactly as in the original rule. A facility
    # that would not increase any feasible draw cannot worsen this quote.
    capital = quote.funding.book.equity - quote.funding.retained
    max_loan = sum(core + min(request, receipt) for core, request, receipt, operates in
                   zip(quote.term, requested, receipts, active) if operates)
    spread = bank.spread(SimpleNamespace(loan=max_loan, equity=capital))

    def ordinary_at(rate_spread):
        return tuple(underwriting._line_limit(request, receipt, core, rate, rate_spread)
                     for request, receipt, core in zip(requested, receipts, quote.term, strict=True))

    ordinary = ordinary_at(spread)
    base = allowed = ordinary
    if any(limits):
        enhanced = _enhanced(requested, ordinary, receipts, linked, limits, quote, rate, spread)
        if enhanced != ordinary:
            extra_loan = sum(core + line for core, line, operates in zip(quote.term, enhanced, active)
                             if operates)
            enhanced_spread = bank.spread(SimpleNamespace(loan=extra_loan, equity=capital))
            if enhanced_spread > spread:
                base = ordinary_at(enhanced_spread)
                enhanced = _enhanced(requested, base, receipts, linked, limits, quote, rate, enhanced_spread)
            if any(line > original for line, original in zip(enhanced, ordinary, strict=True)):
                allowed = enhanced
            else:
                base = ordinary
    expected = tuple(alternative if line > regular else receipt
                     for line, regular, alternative, receipt in zip(allowed, base, linked, receipts, strict=True))
    if any(allowed):
        targets = tuple(core + line for core, line in zip(quote.term, allowed, strict=True))
        funding = old.book.fund(arm, targets, quote.collateral, old.annual_rate, prior.spread,
                                retain=p.retain)
    else:
        funding = quote.funding
    bridge = tuple(max(0, debt - core) for debt, core in zip(funding.book.debt, quote.term))
    service = tuple(underwriting._service(debt, rate, funding.spread) for debt in funding.book.debt)
    buffers = tuple(max(buffer, due) for buffer, due in zip(quote.buffers, service))
    cuts = tuple(request - limit for request, limit in zip(requested, allowed, strict=True))
    return funding, bridge, quote.cuts, buffers, underwriting.Metrics(
        invoices, tuple(expected), requested, cuts, service)
