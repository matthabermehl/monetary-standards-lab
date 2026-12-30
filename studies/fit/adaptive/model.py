"""Ten businesses, learning, trade signals and a bank with secured operating lines."""
from dataclasses import dataclass, replace
from math import exp, log, sqrt

from studies.fit.growing.model import (
    CAPITAL_RATIO, LOTS, PRICE, TAX_PER_MILLE, WAGE_SHARE, WEAR, FundingError,
    Quarter, _fill, _open, _rates, coupon_ticks, fisher,
)
from studies.fit.network.allocation import KEYS, split
from studies.fit.network.model import History
from studies.fit.firms import bank, projects
from . import beliefs, market

I = range(2 * len(KEYS))
ZERO = (0,) * len(I)


@dataclass(frozen=True, slots=True)
class Book(bank.Book):
    SIZE = len(I)


def receipt_totals(matrix):
    return tuple(map(sum, zip(*matrix, strict=True)))


@dataclass(frozen=True, slots=True)
class State:
    capital: tuple
    inventory: tuple
    investment: tuple
    shipments: tuple
    sales: tuple
    spread: float
    belief: beliefs.Belief
    expected: float
    repaid: tuple = ZERO
    bridge: tuple = ZERO
    coverage_cut: tuple = ZERO
    active: tuple = (True,) * len(I)
    confidence: tuple = (0.,) * len(I)
    decisions: tuple = ()
    produced: tuple = ZERO
    wear: tuple = ZERO
    payroll: tuple = ZERO
    dividends: tuple = ZERO
    receipts: tuple = ZERO
    payments: tuple = (ZERO,) * len(I)
    final: tuple = ZERO
    defaults: tuple = (False,) * len(I)
    losses: tuple = ZERO
    limited: tuple = ZERO
    denied: tuple = ZERO
    unfilled: tuple = ZERO

    def _flows(self, name):
        return tuple(getattr(d, name) for d in self.decisions) if self.decisions else ZERO

    proposed = property(lambda self: self._flows("proposed"))
    cancelled = property(lambda self: self._flows("cancelled"))
    expired = property(lambda self: self._flows("expired"))
    deferred = property(lambda self: self._flows("deferred"))
    released = property(lambda self: self._flows("released"))
    backlog = property(lambda self: self._flows("backlog"))


def opening(p, policy):
    row = _open(p)
    w = policy.weights
    bought = split(row.investment, w)
    matrix = tuple(split(n, weights) for n, weights in zip(bought, policy.initial_matrix, strict=True))
    final = split(row.public + row.purchases, w)
    sales = tuple(a+b for a, b in zip(final, receipt_totals(matrix)))
    if not all(sales):
        raise ValueError("opening calibration needs positive sector sales")
    # Measured ratios apply to external revenue, excluding self-deliveries.
    # Preserve each industry's total when redistributing cash and borrowing.
    cash, debt = [], []
    for j, profile in enumerate(policy.funds):
        i = 2 * j
        revenue = row.quote * sum(sales[k] - matrix[k][k] for k in (i, i+1))
        if policy.measured:
            cash_total, debt_total = round(profile.cash * revenue), round(profile.debt * revenue)
        else:
            cash_total, debt_total = round(1.2 * revenue), 2 * revenue
        cash.extend(split(cash_total, (7, 1) if policy.heterogeneous else (4, 1)))
        debt.extend(split(debt_total, (3, 1) if policy.heterogeneous else (4, 1)))
    households = sum(debt) - sum(cash)
    if households <= 0:
        raise ValueError("opening loan balance cannot fund household deposits")
    low, high = split(households, (2, 3))
    book = Book(tuple(cash), low, high, tuple(debt), (sum(debt)+3)//4)
    capital = split(row.capital, w)
    if not all(capital):
        raise ValueError("positive opening capital required to normalize each plant")
    initial = State(capital, split(row.inventory, sales), bought,
                    matrix, sales, bank.spread(book), beliefs.initial(p.expectation_anchor),
                    p.expectation_anchor, final=final, produced=sales)
    return replace(row, book=book, inflation_signal=p.expectation_anchor), initial


def validate(old, prior, row, state, *, trade_net=ZERO, household_payment=0, posting=None):
    """Reconstruct physical stocks, intentions and payments for each establishment."""
    if len(trade_net) != len(I) or sum(trade_net) != 0:
        raise ArithmeticError("unbalanced trade settlement")
    book, fund = row.book, row.funding
    # Optional net cash beyond the private market and mortgage postings.
    # The issuer's corresponding reserve change must be fully funded.
    low = high = reserves = 0
    if posting is not None:
        low, high, reserves = posting.low, posting.high, posting.reserves
        if any(type(v) is not int for v in (low, high, reserves)):
            raise ArithmeticError("noninteger public settlement")
    net = fund.retained + min(0, fund.interest - fund.repo_interest)
    if (len(state.decisions) != len(I) or state.defaults != fund.defaults
            or state.losses != fund.losses or sum(state.wear) != row.wear
            or row.tax_low + row.tax_high + reserves != row.public * row.quote + low + high
            or book.low != fund.book.low + low + row.payroll_low - row.tax_low - row.low * row.quote - household_payment
            or book.high != fund.book.high + high + row.payroll_high + row.dividend - row.tax_high - row.high * row.quote + household_payment
            or sum(state.capital) != row.capital or sum(state.inventory) != row.inventory
            or sum(state.produced) != row.produced or sum(state.investment) != row.investment
            or sum(state.final) != row.public + row.purchases
            or sum(state.payroll) != row.payroll_low + row.payroll_high
            or sum(state.dividends) != row.dividend
            or book.equity != old.book.equity + net - sum(state.losses)
            or book.deposits != old.book.deposits + reserves + fund.draw - sum(state.repaid) - net
            or book.reserves - book.advance != old.book.reserves - old.book.advance + reserves
            or state.spread != bank.spread(book)):
        raise ArithmeticError("national balance failed")
    sold = receipt_totals(state.shipments)
    backlog = prior.backlog
    for i, d in enumerate(state.decisions):
        paid = (state.investment[i] - state.shipments[i][i]) * row.quote
        revenue = (sold[i] - state.shipments[i][i] + state.final[i]) * row.quote
        issuance = 0 if fund.defaults[i] else fund.changes[i] + (old.book.debt[i] + 99) // 100
        if (not 0 <= state.repaid[i] <= state.bridge[i] <= issuance
                or (state.repaid[i] < state.bridge[i] and (book.cash[i] or state.dividends[i]))
                or (fund.defaults[i] and state.coverage_cut[i])
                or state.active[i] != (prior.active[i] and not fund.defaults[i])
                or (not state.active[i] and any((book.cash[i], book.debt[i], state.produced[i],
                                               state.sales[i], state.investment[i], d.backlog)))
                or len(state.payments[i]) != len(I)
                or any(state.payments[i][j] != (0 if i == j else row.quote * state.shipments[i][j])
                       for j in I)
                or state.investment[i] != sum(state.shipments[i])
                or state.sales[i] != sold[i] + state.final[i]
                or state.inventory[i] != prior.inventory[i] + state.produced[i] - state.sales[i]
                or state.capital[i] != prior.capital[i] - state.wear[i] + state.investment[i]
                or d.backlog + d.expired + d.cancelled + d.requested != backlog[i] + d.proposed
                or d.requested != state.investment[i] + state.unfilled[i] + state.denied[i] + state.limited[i]
                or book.debt[i] != old.book.debt[i] + fund.changes[i] - state.losses[i] - state.repaid[i]
                or book.cash[i] != old.book.cash[i] + fund.changes[i] - fund.paid[i] - state.repaid[i]
                - state.payroll[i] - state.dividends[i] + revenue - paid + trade_net[i]
                or state.receipts[i] + state.final[i] * row.quote != revenue
                or sum(state.payments[i]) != paid):
            raise ArithmeticError(f"firm balance failed for {KEYS[i//2]} {i%2}")


def _investment(old, prior, initial, p, policy, oil, capacity, normal, gap, active):
    """Apply the existing buyer limits after testing project survival."""
    decisions, approved, limited = [], [], []
    weights = sum(policy.weights)
    for i in I:
        w = policy.weights[i] / weights
        stock = prior.capital[i]
        share = (.95 * prior.investment[i] / old.potential + .05 * w * normal
                 + .01 * (w - stock / (CAPITAL_RATIO * capacity)) - .01 * w * gap)
        impulse = oil.impulse if i < 2 else 1.
        cost = exp(-policy.equipment[i] * oil.equipment_change)
        proposal = max(0, round(capacity * share * impulse * oil.demand * cost)) if active[i] else 0
        pending = prior.decisions[i].pending if prior.decisions else ((), ())
        d = projects.portfolio(old.period+1, pending, proposal, round(WEAR * stock),
                               prior.confidence[i], policy.sensitivity[i], impulse, gap, active[i])
        sales_base = w * prior.sales[i] * LOTS / initial.sales[i]
        lien = stock * (oil.collateral if i < 2 else 1.)
        limit = int(1.5 * p.opening_investment * min(sales_base, lien / CAPITAL_RATIO))
        approvals = min(limit, d.requested)
        decisions.append(d)
        approved.append(approvals)
        limited.append(d.requested - approvals)
    return tuple(decisions), tuple(approved), tuple(limited)


def finance(arm, p, policy, old, prior, planned, price, unit_pay, signal):
    """Underwrite term leverage and a temporary line for operating payments."""
    limits, cuts, buffers, targets, liens = [], [], [], [], []
    quarterly = (1 + old.annual_rate + prior.spread) ** .25 - 1
    for i in I:
        profile = policy.funds[i//2]
        # Use the last volume sold to others at today's quote. Self supply
        # generates no cash and cannot support additional borrowing.
        revenue = price * (prior.sales[i] - prior.shipments[i][i])
        small = policy.heterogeneous and i % 2
        liquidity = (.625 if small else 1.09375) if policy.heterogeneous else 1.
        leverage = (1.25 if small else .9375) if policy.heterogeneous else 1.
        buffer = round(revenue * liquidity * (profile.cash if policy.measured else 1.2))
        desired = round(revenue * leverage * (profile.debt if policy.measured else 2.))
        # Require projected operating earnings to cover interest even at
        # half historical coverage, with a minimum of one full coupon.
        if policy.measured and quarterly > 0:
            service = int(profile.margin * revenue / (max(1., profile.coverage / 2) * quarterly))
            target = min(desired, service)
        else:
            target = desired
        secured = prior.capital[i] * price
        if i < 2:
            secured = round(secured * signal.collateral)
        # Planned wages and the last external investment bill come before
        # sales. Limit bridge lending to this timing mismatch.
        bills = round(planned[i] * unit_pay) + price * (prior.investment[i] - prior.shipments[i][i])
        principal = old.book.debt[i]
        remaining = principal - (principal + 99) // 100
        base = max(target, remaining)
        after = old.book.cash[i] + base - principal - coupon_ticks(principal, old.annual_rate, prior.spread)
        request = max(0, bills - after) if prior.active[i] else 0
        cuts.append(max(0, desired - base))
        buffers.append(buffer)
        limits.append(base)
        targets.append(target if not request else base + request)
        # Last sales provide an additional borrowing base for the cycle.
        liens.append(secured + revenue)
    funding = old.book.fund(arm, tuple(targets), tuple(liens), old.annual_rate,
                            prior.spread, retain=p.retain)
    bridge = tuple(max(0, d - core) for d, core in zip(funding.book.debt, limits))
    cuts = tuple(0 if failed else cut for failed, cut in zip(funding.defaults, cuts))
    return funding, bridge, cuts, tuple(buffers)


def sweep(arm, book, balances, bridge, low, high):
    """Return operating lines from collections. Any arrears remain real debt."""
    paid = tuple(min(cash, due) for cash, due in zip(balances, bridge))
    debt = tuple(book.debt[i] - paid[i] for i in I)
    cash = tuple(balances[i] - paid[i] for i in I)
    endowment = book.reserves - book.advance
    advance = max(0, (sum(debt)+3)//4 - endowment) if arm == "F" else 0
    if advance > sum(debt)//2:
        raise FundingError("unsecured issuer advance after operating line repayment")
    return Book(cash, low, high, debt, endowment + advance, advance), paid


def _step(arm, p, s, old, prior, initial, previous, current, policy, oil, inflation):
    if not old.book.reserves:
        raise FundingError("zero reserves for scarcity signal")
    rate = round(_rates(arm, old, inflation), 12)
    factor = (1 + current.growth) * (current.hours / previous.hours)
    impulse = .60 * old.productivity_shock + p.technology_sd * s.technology
    efficiency = old.efficiency * (1 + current.growth + impulse)
    # Normalize each plant to opening sales. Capital in a failed estate cannot
    # produce for survivors. Its stock stays on the physical ledger and wears.
    scale = (efficiency * current.hours / LOTS) ** .75
    capacities = tuple(initial.sales[i] * scale * (prior.capital[i] / initial.capital[i]) ** .25
                       if prior.active[i] else 0. for i in I)
    potential = sum(capacities)
    if potential <= 0:
        raise FundingError("no operating capacity")
    productivity = potential / (LOTS * current.hours)
    gap = old.produced / old.potential - 1
    excess = sum(prior.inventory[i] for i in I if prior.active[i]) / old.potential - .2
    pressure = old.book.loan / (4 * old.book.reserves) - 1
    prediction = beliefs.forecast(prior.belief, pressure, p.scarcity_response, inflation,
                                 adaptive=policy.adaptive)
    if prediction <= -1:
        raise FundingError("nonpositive expected gross price change")
    expected = (1 + prediction) ** .25 - 1
    lot_inflation = (1 + expected) * (1 + p.conversion_growth) - 1
    wage_base = .70 * old.wage + .30 * old.quote * WAGE_SHARE * (old.potential / (LOTS * previous.hours))
    wage = round(wage_base * (1 + lot_inflation + current.growth + .60 * impulse + .025 * gap - .003 * excess))
    cost = wage / (WAGE_SHARE * productivity)
    price = round(old.quote * (1 + lot_inflation) * (1 - p.repricing)
                  + p.repricing * cost * (1 + p.cost_sd * s.costs))
    if min(wage, price) <= 0:
        raise FundingError("nonpositive quote")
    # Working capital follows prior sales and own inventories. No firm can
    # spend current orders or borrow against another firm's assets.
    planned = []
    for i, cap in enumerate(capacities):
        forecast = prior.sales[i] + old.short_orders * initial.sales[i] / LOTS
        wanted = .75 * cap + .25 * factor * forecast - .30 * (prior.inventory[i] - .2 * cap)
        planned.append(max(0, min(round(wanted), int(1.15 * cap))))
    unit_pay = wage / productivity
    funded, bridge, cuts, buffers = finance(arm, p, policy, old, prior, planned,
                                            price, unit_pay, oil)
    b = funded.book
    active = tuple(prior.active[i] and not funded.defaults[i] for i in I)
    producer_gap = (1 + rate) / (1 + lot_inflation) ** 4 - 1 - .01 + funded.spread - .015
    normal = (WEAR + factor - 1) * CAPITAL_RATIO
    decisions, approved, limited = _investment(old, prior, initial, p, policy, oil, potential,
                                              normal, producer_gap, active)
    produced = tuple(min(planned[i], int(b.cash[i] / unit_pay)) if active[i] else 0 for i in I)
    output = sum(produced)
    if not output:
        raise FundingError("unfunded production")
    payroll = tuple(round(unit_pay * y) for y in produced)
    cash = tuple(b.cash[i] - payroll[i] for i in I)
    goods = tuple(prior.inventory[i] + produced[i] if active[i] else 0 for i in I)
    trade = market.clear(approved, policy.matrix, goods, cash, price)
    pay = sum(payroll)
    low_pay = round(.4 * pay)
    available = sum(trade.remaining)
    public = min(available, (TAX_PER_MILLE * pay) // (1000 * price))
    tax = public * price
    tax_low = (2 * tax + 2) // 5
    tax_high = tax - tax_low
    low_cash = b.low + low_pay - tax_low
    high_cash = b.high + pay - low_pay - tax_high
    real_gap = (1 + rate) / (1 + expected) ** 4 - 1 - .01

    def order(last, income, balance, target, buffer, sensitivity):
        resources = .40 * target * potential + .60 * income / price + .15 * ((balance - income) / price - buffer * potential)
        desired = ((1 - sensitivity) * last * factor / sqrt(1 + p.conversion_growth) + sensitivity * resources
                   - last * .2 * p.interest_response * real_gap + last * p.demand_sd * s.demand)
        return min(balance // price, max(0, round(desired)))

    low = order(old.low, low_cash - old.book.low, low_cash, .18, .32, .16)
    high = order(old.high, high_cash - old.book.high + old.dividend, high_cash, .40, .48, .12)
    delivered = _fill(available - public, low, high)
    if not sum(delivered):
        raise FundingError("no transaction price")
    final = market.final(sum(delivered) + public, policy.weights, trade.remaining)
    # Pay out excess cash after final settlement, including any residual
    # term funding. Reserve the operating line first. Spend next period.
    collections = tuple(trade.cash[i] + price * final[i] for i in I)
    dividends = tuple(round(.35 * max(0, collections[i] - bridge[i] - buffers[i])) for i in I)
    dividend = sum(dividends)
    balances = tuple(collections[i] - dividends[i] for i in I)
    closing, repaid = sweep(arm, b, balances, bridge, low_cash - price * delivered[0],
                            high_cash - price * delivered[1] + dividend)
    h = 1 + p.conversion_growth
    sales = tuple(a+b for a, b in zip(final, receipt_totals(trade.shipments)))
    inventory = tuple(prior.inventory[i] + produced[i] - sales[i] for i in I)
    wear = tuple(round(WEAR * k) for k in prior.capital)
    capital = tuple(prior.capital[i] - wear[i] + trade.investment[i] for i in I)
    # One-lot offset gives a finite signal when a firm has no sales.
    confidence = tuple(.65 * prior.confidence[i] + .35 * log(
        (sales[i] + 1) / (prior.sales[i] + 1) * old.potential / potential) for i in I)
    volume = fisher(old.produced, old.purchases, output, sum(delivered), h)
    row = Quarter(old.period + 1, output, price, old.conversion * h, old.output * volume,
                  *delivered, sum(trade.investment), public, tax_low, tax_high,
                  sum(inventory), sum(capital), sum(wear), wage, low_pay, pay - low_pay,
                  dividend, closing, funded, potential, efficiency, impulse, rate, inflation,
                  low + high - sum(delivered), sum(planned) - output)
    belief = beliefs.update(prior.belief, prediction, row.price / old.price - 1)
    state = State(capital, inventory, trade.investment, trade.shipments, sales, bank.spread(closing),
                  belief, prediction, repaid, bridge, cuts,
                  active, confidence, decisions, produced, wear, payroll, dividends, trade.receipts,
                  trade.payments, final, funded.defaults, funded.losses, limited, trade.denied, trade.unfilled)
    validate(old, prior, row, state)
    return row, state


def simulate(arm, shocks, p, labour, policy, oil):
    if arm not in ("F", "B", "K"):
        raise ValueError("unknown monetary arm")
    if len(oil) != len(labour) - 1 or any(q.investment_factor != 1 for q in labour):
        raise ValueError("check calendar or duplicate oil response")
    row, state = opening(p, policy)
    rows, states = [row], [state]
    for shock, previous, current, crude in zip(shocks, labour[:-1], labour[1:], oil, strict=True):
        if len(rows) >= 5:
            inflation = row.price / rows[-5].price - 1
        else:
            inflation = row.price / PRICE * (1 + p.expectation_anchor) ** ((5 - len(rows)) / 4) - 1
        try:
            row, state = _step(arm, p, shock, row, state, states[0], previous, current,
                               policy, crude, inflation)
        except FundingError as error:
            return History(tuple(rows), f"quarter {len(rows)}: {error}", tuple(states))
        rows.append(row)
        states.append(state)
    return History(tuple(rows), None, tuple(states))


def compare(shocks, p, labour, policy, oil, common=False):
    fixed = p if common else replace(p, expectation_anchor=-.02)
    tape = tuple(shocks)
    runs = {arm: simulate(arm, tape, p if arm == "F" else fixed, labour, policy, oil)
            for arm in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed-base label changed outcomes")
    return runs
