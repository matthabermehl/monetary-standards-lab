"""Quarterly production with scheduled renewals and current-order operating credit."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import exp, isfinite, log, sqrt

from studies.fit.growing.model import (
    CAPITAL_RATIO, LOTS, PRICE, TAX_PER_MILLE, WAGE_SHARE, WEAR, FundingError,
    Quarter, _fill, _rates, fisher,
)
from studies.fit.network.model import History
from studies.fit.firms import bank
from studies.fit.adaptive import beliefs, conditions, market, model as legacy
from studies.fit.adaptive.model import I, ZERO, receipt_totals, sweep
from . import projects, underwriting

VINTAGES = tuple(projects.opening_vintages(i) for i in I)


@dataclass(frozen=True, slots=True)
class Design(conditions.Design):
    projects: bool = True
    invoices: bool = True
    pressure: str = "change"
    liquidity: float | None = None

    def __post_init__(self):
        if self.pressure not in ("level", "change", "off"):
            raise ValueError("unknown reserve signal")
        if self.liquidity is not None and (not isfinite(self.liquidity) or self.liquidity <= 0):
            raise ValueError("invalid household liquidity ratio")


@dataclass(frozen=True, slots=True)
class State(legacy.State):
    maintenance_gap: tuple = ZERO
    replacement: tuple = ZERO
    expansion: tuple = ZERO
    expansion_plan: tuple = ZERO
    credit: underwriting.Metrics | None = None
    pressure: float = 0.


def pressure_signal(rule, current, last):
    if rule == "change":
        return current - last
    if rule == "level":
        return current
    if rule == "off":
        return 0.
    raise ValueError("unknown reserve signal")


def opening(p, policy):
    row, start = legacy.opening(p, policy)
    plans = tuple(max(0, n - round(WEAR*k)) for n, k in zip(start.investment, start.capital))
    state = State(start.capital, start.inventory, start.investment, start.shipments,
                  start.sales, start.spread, start.belief, start.expected,
                  produced=start.produced, final=start.final, expansion_plan=plans,
                  pressure=row.book.loan / (4 * row.book.reserves) - 1)
    return row, state


def validate(old, prior, row, state, policy, *, trade_net=ZERO, household_payment=0, posting=None):
    legacy.validate(old, prior, row, state, trade_net=trade_net, household_payment=household_payment,
                    posting=posting)
    if state.pressure != old.book.loan / (4 * old.book.reserves) - 1:
        raise ArithmeticError("undated reserve signal")
    if policy.projects:
        for i, d in enumerate(state.decisions):
            need = prior.maintenance_gap[i] + state.wear[i] if state.active[i] else 0
            limit = min(state.investment[i], d.replacement.requested)
            invalid = state.replacement[i] != limit
            if getattr(policy, "independent_admission", False) or getattr(policy, "protect_residential", False):
                # Separate asset envelopes can fund housing before all commercial repairs.
                invalid = not (0 <= state.replacement[i] <= limit
                               and 0 <= state.expansion[i] <= d.expansion.requested)
            if (invalid
                    or state.expansion[i] + state.replacement[i] != state.investment[i]
                    or state.maintenance_gap[i] + state.replacement[i] != need
                    or state.maintenance_gap[i] < d.replacement.backlog
                    or state.expansion_plan[i] != d.expansion.proposed):
                raise ArithmeticError("inconsistent project execution")
    if policy.invoices:
        m = state.credit
        for i in I:
            if (not 0 <= state.bridge[i] <= m.requested_line[i] - m.underwriting_cut[i]
                    or sum(state.payments[i]) > m.invoices[i]
                    or (state.dividends[i] and row.book.cash[i] < m.next_service[i])):
                raise ArithmeticError("invalid invoice or service allocation")


def _investment(old, prior, initial, p, policy, oil, capacity, normal, gap, active):
    """Apply the existing buyer limits after testing project survival."""
    if not policy.projects:
        return legacy._investment(old, prior, initial, p, policy, oil, capacity, normal, gap, active)
    decisions, approved, limited = [], [], []
    weights = sum(policy.weights)
    for i in I:
        w = policy.weights[i] / weights
        stock = prior.capital[i]
        # Undone maintenance is a separate claim on the installed stock.
        # Include it in the expansion baseline to avoid two replacement orders.
        base = stock + prior.maintenance_gap[i]
        share = (.75 * prior.expansion_plan[i] / old.potential
                 + .25 * w * (normal - WEAR * CAPITAL_RATIO)
                 + .01 * (w - base / (CAPITAL_RATIO * capacity)) - .01 * w * gap)
        impulse = oil.impulse if i < 2 else 1.
        cost = exp(-policy.equipment[i] * oil.equipment_change)
        proposal = max(0, round(capacity * share * impulse * oil.demand * cost)) if active[i] else 0
        pending = prior.decisions[i].pending if prior.decisions else ((), ())
        d = projects.portfolio(old.period+1, pending, proposal, round(WEAR * stock),
                               prior.confidence[i], policy.sensitivity[i], impulse, gap, active[i],
                               vintages=VINTAGES[i], maintenance_gap=prior.maintenance_gap[i])
        sales_base = w * prior.sales[i] * LOTS / initial.sales[i]
        lien = stock * (oil.collateral if i < 2 else 1.)
        limit = int(1.5 * p.opening_investment * min(sales_base, lien / CAPITAL_RATIO))
        approvals = min(limit, d.requested)
        decisions.append(d)
        approved.append(approvals)
        limited.append(d.requested - approvals)
    return tuple(decisions), tuple(approved), tuple(limited)


def affordable(planned, cash, unit_pay):
    """Use the same integer tick payroll for both funding and production."""
    if round(planned * unit_pay) <= cash:
        return planned
    lots = int(cash / unit_pay)
    return lots + int(round((lots + 1) * unit_pay) <= cash)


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
    news = pressure_signal(policy.pressure, pressure, prior.pressure)
    prediction = beliefs.forecast(prior.belief, news, p.scarcity_response, inflation,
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
    credit = None
    # The indicative term quote observes actual mandatory service and losses.
    # Only the subsequent bank settlement posts transfers.
    if policy.invoices:
        quote = underwriting.provisional(arm, p, policy, old, prior, price, oil, rate)
        defaults, spread = quote.funding.defaults, quote.spread
    else:
        funded, bridge, cuts, buffers = legacy.finance(
            arm, p, policy, old, prior, planned, price, unit_pay, oil)
        defaults, spread = funded.defaults, funded.spread
    active = tuple(prior.active[i] and not defaults[i] for i in I)
    producer_gap = (1 + rate) / (1 + lot_inflation) ** 4 - 1 - .01 + spread - .015
    normal = (WEAR + factor - 1) * CAPITAL_RATIO
    decisions, approved, limited = _investment(old, prior, initial, p, policy, oil, potential,
                                              normal, producer_gap, active)
    if policy.invoices:
        funded, bridge, cuts, buffers, credit = underwriting.underwrite(
            arm, p, policy, old, prior, planned, price, unit_pay, oil, approved, rate, quote=quote)
        if funded.defaults != defaults:
            raise ArithmeticError("new lending changed earlier service decisions")
    b = funded.book
    if policy.invoices:
        produced = tuple(affordable(planned[i], b.cash[i], unit_pay) if active[i] else 0 for i in I)
    else:
        produced = tuple(min(planned[i], int(b.cash[i] / unit_pay)) if active[i] else 0 for i in I)
    output = sum(produced)
    if not output:
        raise FundingError("unfunded production")
    payroll = tuple(round(unit_pay * y) for y in produced)
    cash = tuple(b.cash[i] - payroll[i] for i in I)
    goods = tuple(prior.inventory[i] + produced[i] if active[i] else 0 for i in I)
    held = ZERO
    if credit is not None:
        # Withhold only the part of service not covered by projected collections.
        held = tuple(min(cash[i], max(0, bridge[i] + credit.next_service[i]
                                      - credit.expected_receipts[i])) for i in I)
    spendable = tuple(cash[i] - held[i] for i in I)
    trade = market.clear(approved, policy.matrix, goods, spendable, price)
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

    low_buffer, high_buffer = .32, .48
    if policy.liquidity is not None:
        buffer = .58 * policy.liquidity
        low_buffer, high_buffer = .4 * buffer, .6 * buffer
    low = order(old.low, low_cash - old.book.low, low_cash, .18, low_buffer, .16)
    high = order(old.high, high_cash - old.book.high + old.dividend, high_cash, .40, high_buffer, .12)
    delivered = _fill(available - public, low, high)
    if not sum(delivered):
        raise FundingError("no transaction price")
    final = market.final(sum(delivered) + public, policy.weights, trade.remaining)
    # Pay out excess cash after final settlement, including any residual
    # term funding. Reserve the operating line first. Spend next period.
    collections = tuple(trade.cash[i] + held[i] + price * final[i] for i in I)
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
    maintenance = repairs = expansion = plans = ZERO
    if policy.projects:
        installs = tuple(projects.execute(decisions[i], trade.investment[i],
                                          maintenance_gap=prior.maintenance_gap[i]) for i in I)
        maintenance = tuple(x.maintenance_gap for x in installs)
        repairs = tuple(x.replacement for x in installs)
        expansion = tuple(x.expansion for x in installs)
        plans = tuple(d.expansion.proposed for d in decisions)
    state = State(capital, inventory, trade.investment, trade.shipments, sales, bank.spread(closing),
                  belief, prediction, repaid, bridge, cuts,
                  active, confidence, decisions, produced, wear, payroll, dividends, trade.receipts,
                  trade.payments, final, funded.defaults, funded.losses, limited, trade.denied, trade.unfilled,
                  maintenance, repairs, expansion, plans, credit, pressure)
    validate(old, prior, row, state, policy)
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
