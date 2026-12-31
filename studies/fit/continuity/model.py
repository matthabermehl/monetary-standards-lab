"""Shared quarterly economy with outstanding trade claims and established finance."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from math import isfinite, log, sqrt

from studies.fit.growing.model import (
    LOTS, PRICE, TAX_PER_MILLE, WAGE_SHARE, WEAR, CAPITAL_RATIO, FundingError,
    Quarter, _fill, _rates, fisher,
)
from studies.fit.network.model import History
from studies.fit.network.allocation import split
from studies.fit.firms import bank
from studies.fit.adaptive import beliefs, market
from studies.fit.adaptive.model import I, ZERO, receipt_totals, sweep
from studies.fit.renewal import model as renewal, projects, underwriting
from . import finance, production, savings, survey


@dataclass(frozen=True, slots=True)
class Design(renewal.Design):
    trade_credit: bool = True
    facilities: bool = True
    smooth_sales: bool = True
    phase_inventory: bool = True
    surveyed: bool = True
    restricted: bool = True
    gain: float = .35
    credibility: float = .8
    savings_rule: savings.SavingsRule = savings.SavingsRule(.55, .62, 4)
    asset_weights: tuple = (.35, .25, .10, .28, .02)

    def __post_init__(self):
        renewal.Design.__post_init__(self)
        if not self.projects or not self.invoices or not self.adaptive:
            raise ValueError("continuity requires the renewal project, invoice and learning rules")
        if not (0 < self.gain <= 1 and 0 <= self.credibility <= 1):
            raise ValueError("invalid expectation weights")
        if (len(self.asset_weights) != 5 or any(not isfinite(w) or w < 0 for w in self.asset_weights)
                or abs(sum(self.asset_weights)-1) > 1e-10):
            raise ValueError("invalid opening investment categories")


@dataclass(frozen=True, slots=True)
class State(renewal.State):
    claims: tuple = ()
    trade_paid: tuple = ()
    trade_losses: tuple = ()
    facility: finance.Facility | None = None
    low_savings: savings.Savings | None = None
    high_savings: savings.Savings | None = None
    planned: tuple = ZERO
    released_savings: int = 0


def opening(p, policy, *, firm_cash=None):
    row, start = renewal.opening(p, policy)
    if firm_cash is not None:
        residual = row.book.deposits - sum(firm_cash)
        if len(firm_cash) != len(I) or min(firm_cash) < 0 or residual <= 0:
            raise ValueError("unfunded corporate allocation")
        low, high = split(residual, (2, 3))
        row = replace(row, book=replace(row.book, cash=firm_cash, low=low, high=high))
    state = State(**{f.name: getattr(start, f.name) for f in fields(start)})
    claims = ()
    if policy.trade_credit:
        book, claims = finance.opening(row.book, start.shipments, row.quote,
                                       rate=row.annual_rate, spread=start.spread)
        row = replace(row, book=book)
    line = (finance.facility(start.final, start.shipments, row.quote, claims or None)
            if policy.facilities else None)
    belief = replace(start.belief, credibility=policy.credibility) if policy.surveyed else start.belief
    low = high = None
    if policy.restricted:
        low = savings.open_savings(row.book.low, round(.18*row.quote*row.potential), policy.savings_rule)
        high = savings.open_savings(row.book.high, round(.40*row.quote*row.potential), policy.savings_rule)
    return row, replace(state, claims=claims, facility=line, belief=belief,
                        low_savings=low, high_savings=high)


def validate(old, prior, row, state, policy, *, term=None, household_payment=0, protected=(0, 0), posting=None):
    delta = ZERO
    if policy.trade_credit:
        for i, face in enumerate(prior.claims):
            available = max(0, old.book.cash[i] - row.funding.due[i] - (old.book.debt[i]+99)//100)
            due = face if sum(face) <= available else split(available, face)
            if state.trade_paid[i] != due:
                raise ArithmeticError("creditor priority violated")
            if (state.claims[i][i] or state.trade_paid[i][i] or state.trade_losses[i][i]
                    or sum(state.trade_paid[i]) > old.book.cash[i]):
                raise ArithmeticError("unfunded or self-directed trade settlement")
            for amount, paid, loss, billed, deferred in zip(
                    face, state.trade_paid[i], state.trade_losses[i], state.payments[i],
                    state.claims[i], strict=True):
                if (paid < 0 or loss < 0 or amount != paid + loss
                        or deferred != billed // finance.DEFER_DIVISOR):
                    raise ArithmeticError("trade claim did not clear exactly once")
        delta = tuple(a-b for a, b in zip(finance.cash_delta(state.claims),
                                           finance.cash_delta(state.trade_paid), strict=True))
    if policy.facilities:
        line = state.facility
        if (line is None or line.limit != tuple(v//finance.LIMIT_DIVISOR
                                                for v in receipt_totals(line.trade_cash))
                or line.final_cash != tuple(x*row.quote for x in state.final)):
            raise ArithmeticError("invalid operating commitment")
        for i, cash in enumerate(line.trade_cash):
            if any(v != state.payments[i][j] - (state.claims[i][j] if policy.trade_credit else 0)
                   for j, v in enumerate(cash)):
                raise ArithmeticError("deferred proceeds pledged twice")
    if policy.restricted:
        if state.released_savings != prior.low_savings.due[0]+prior.high_savings.due[0]:
            raise ArithmeticError("incorrect savings release")
        for before, after, balance, original, dividend, share in (
                (prior.low_savings, state.low_savings, row.book.low, old.book.low, 0, .18),
                (prior.high_savings, state.high_savings, row.book.high-protected[1], old.book.high-protected[0],
                 row.dividend, .40)):
            if term is not None:
                term.validate_settlement(before, after, balance, original, dividend,
                                         round(share*row.quote*row.potential), policy.savings_rule)
                continue
            locked = before.locked - before.due[0]
            target = policy.savings_rule.target(balance, round(share*row.quote*row.potential))
            addition = min(max(0, balance-original-dividend)+dividend, max(0, target-locked))
            if (after.due != before.due[1:] + (addition,) or balance - dividend < locked
                    or after.locked > balance):
                raise ArithmeticError("invalid savings settlement")
    renewal.validate(old, prior, row, state, policy, trade_net=delta, household_payment=household_payment,
                     posting=posting)


def _step(arm, p, s, old, prior, initial, previous, current, policy, oil, inflation, equipment_history,
          *, investment=None, term=None, wage_factor=None, demand_shift=0., operations=None, sectors=None, fiscal=None):
    if not old.book.reserves:
        raise FundingError("zero reserves for scarcity signal")
    rule = getattr(fiscal, 'rate_rule', None) if arm == 'F' else None
    rate = round(_rates(arm, old, inflation) if rule is None else
                 _rates(arm, old, inflation, rule=rule), 12)
    factor = (1 + current.growth) * (current.hours / previous.hours)
    impulse = .60 * old.productivity_shock + p.technology_sd * s.technology
    efficiency = old.efficiency * (1 + current.growth + impulse)
    # Normalize each plant to opening sales. Capital in a failed estate cannot
    # produce for survivors. Its stock stays on the physical ledger and wears.
    scale = (efficiency * current.hours / LOTS) ** .75
    capacities = tuple(initial.sales[i] * scale * (prior.capital[i] / initial.capital[i]) ** .25
                       if prior.active[i] else 0. for i in I)
    if sectors is not None:
        capacities = sectors.capacities(capacities, prior, initial.sales, scale)
    potential = sum(capacities)
    if potential <= 0:
        raise FundingError("no operating capacity")
    productivity = potential / (LOTS * current.hours)
    gap = old.produced / old.potential - 1
    excess = sum(prior.inventory[i] for i in I if prior.active[i]) / old.potential - .2
    pressure = old.book.loan / (4 * old.book.reserves) - 1
    news = renewal.pressure_signal(policy.pressure, pressure, prior.pressure)
    prediction = beliefs.forecast(prior.belief, news, p.scarcity_response, inflation,
                                 adaptive=policy.adaptive)
    if prediction <= -1:
        raise FundingError("nonpositive expected gross price change")
    expected = (1 + prediction) ** .25 - 1
    lot_inflation = (1 + expected) * (1 + p.conversion_growth) - 1
    wage_base = .70 * old.wage + .30 * old.quote * WAGE_SHARE * (old.potential / (LOTS * previous.hours))
    wage = round(wage_base * (1 + lot_inflation + current.growth + .60 * impulse + .025 * gap - .003 * excess))
    if operations is not None:
        wage = round(wage_base * operations.wage_signal.apply(
            1 + lot_inflation + current.growth + .60 * impulse))
    if wage_factor is not None:
        wage = round(old.wage * wage_factor)
    if fiscal is not None:
        wage = fiscal.wage(wage, old.wage, expected, current.growth)
    cost = wage / (WAGE_SHARE * productivity)
    price = round(old.quote * (1 + lot_inflation) * (1 - p.repricing)
                  + p.repricing * cost * (1 + p.cost_sd * s.costs))
    if min(wage, price) <= 0:
        raise FundingError("nonpositive quote")
    planned = production.plan(capacities, factor, prior, initial.sales, old.short_orders,
                              smooth_sales=policy.smooth_sales, phase_inventory=policy.phase_inventory,
                              equipment_history=equipment_history)
    unit_pay = wage / productivity
    # Reserve bank service before settling last quarter's trade invoices.
    # Unpaid amounts expire on both sides of the invoice. No new cash is issued.
    settled = old
    paid = losses = ()
    if policy.trade_credit:
        maturity = finance.collect(old.book, prior.claims, old.annual_rate, prior.spread)
        paid, losses = maturity.paid, maturity.losses
        settled = replace(old, book=maturity.book)
    security = prior if sectors is None else sectors.security(prior)
    bank_oil = replace(oil, collateral=1.) if getattr(policy, "neutral_bank_oil", False) else oil
    quote = underwriting.provisional(arm, p, policy, settled, security, price, bank_oil, rate)
    defaults, spread = quote.funding.defaults, quote.spread
    active = tuple(prior.active[i] and not defaults[i] for i in I)
    producer_gap = (1 + rate) / (1 + lot_inflation) ** 4 - 1 - .01 + spread - .015
    normal = (WEAR + factor - 1) * CAPITAL_RATIO
    if investment is None:
        investment = renewal._investment
    decisions, approved, limited = investment(old, prior, initial, p, policy, oil, potential,
                                              normal, producer_gap, active)
    if operations is not None:
        policy, prior = operations.route(policy, prior, active, approved)
    funded, bridge, cuts, buffers, credit = finance.underwrite(
        arm, p, policy, settled, prior, planned, price, unit_pay, bank_oil, approved, rate,
        quote=quote, facility=prior.facility, trade_credit=policy.trade_credit)
    if funded.defaults != defaults:
        raise ArithmeticError("new lending changed earlier service decisions")
    if sectors is not None:
        buffers = sectors.working_capital(buffers, credit, payroll_plan=planned, unit_pay=unit_pay)
    b = funded.book
    produced = tuple(renewal.affordable(planned[i], b.cash[i], unit_pay) if active[i] else 0 for i in I)
    output = sum(produced)
    if not output:
        raise FundingError("unfunded production")
    payroll = tuple(round(unit_pay * y) for y in produced)
    cash = tuple(b.cash[i] - payroll[i] for i in I)
    goods = tuple(prior.inventory[i] + produced[i] if active[i] else 0 for i in I)
    held = tuple(min(cash[i], max(0, bridge[i]+credit.next_service[i]-credit.expected_receipts[i]))
                 for i in I)
    spendable = tuple(cash[i] - held[i] for i in I)
    trade = market.clear(approved, policy.matrix, goods, spendable, price)
    dispatch, claims = trade.cash, ()
    if policy.trade_credit:
        dispatch, claims = finance.defer(trade.payments, trade.cash)
    pay = sum(payroll)
    low_pay = round(.4 * pay)
    available = sum(trade.remaining)
    real_gap = (1 + rate) / (1 + expected) ** 4 - 1 - .01

    spending_factor = factor if sectors is None else sectors.spending_factor(factor)

    def order(last, income, balance, target, buffer, sensitivity):
        resources = .40 * target * potential + .60 * income / price + .15 * ((balance - income) / price - buffer * potential)
        desired = ((1 - sensitivity) * last * spending_factor / sqrt(1 + p.conversion_growth) + sensitivity * resources
                   - last * .2 * p.interest_response * real_gap + last * p.demand_sd * s.demand
                   + last * demand_shift)
        return min(balance // price, max(0, round(desired)))

    low_buffer, high_buffer = .32, .48
    if policy.liquidity is not None:
        buffer = .58 * policy.liquidity
        low_buffer, high_buffer = .4 * buffer, .6 * buffer
    if fiscal is not None:
        if arm != "F" or not policy.restricted or sectors is not fiscal:
            raise ValueError("public accounts require the integrated fiat settlement")
        result = fiscal.clear(old, prior, b, pay, low_pay, available, price, wage, potential,
                              rate, prediction, order, low_buffer, high_buffer)
        public, tax_low, tax_high = result.public, result.tax_low, result.tax_high
        household_payment, delivered = result.payment, result.delivered
        low_cash, high_cash = result.balances
        low, high = result.requests
        poor, rich = result.funds
        b = replace(b, reserves=b.reserves + result.posting.reserves)
    else:
        public = min(available, (TAX_PER_MILLE * pay) // (1000 * price))
        tax = public * price
        tax_low = (2 * tax + 2) // 5
        tax_high = tax - tax_low
        low_cash = b.low + low_pay - tax_low
        high_cash = b.high + pay - low_pay - tax_high
        low_available, high_available = low_cash, high_cash
        if policy.restricted:
            poor = savings.prepare(old.book.low, prior.low_savings, b.low-old.book.low+low_pay, tax_low)
            rich = savings.prepare(old.book.high, prior.high_savings, b.high-old.book.high+pay-low_pay, tax_high)
            low_available, high_available = poor.liquid, rich.liquid
        household_payment = principal_paid = 0
        if operations is not None and policy.mortgage:
            if not policy.restricted:
                raise ValueError("mortgage settlement needs liquid deposit accounts")
            if sectors is None:
                household_payment = operations.payment(poor.liquid, policy)
                principal_paid = operations.service.principal_paid
            else:
                household_payment, principal_paid = sectors.settle(
                    poor, rich, low_pay-tax_low, rate, prediction, price)
            low_cash -= household_payment
            high_cash += household_payment
            low_available -= household_payment
            high_available += household_payment
            poor = replace(poor, liquid=low_available, income=poor.income-household_payment)
            rich = replace(rich, liquid=high_available, income=rich.income+household_payment)
        # Renewal classifies net cash saved. Consumption treats a principal
        # transfer as a change in liquid balances, with only interest as income.
        low = order(old.low, low_cash - old.book.low + principal_paid, low_available, .18, low_buffer, .16)
        last_high = old.high
        if sectors is not None:
            high_available, last_high = sectors.domestic(high_available, last_high)
        high_income = high_cash - old.book.high + old.dividend - principal_paid
        if sectors is not None:
            high_income -= sectors.investor_rent
        high = order(last_high, high_income, high_available, .40, high_buffer, .12)
        if sectors is not None:
            high = sectors.education(high, price)
        delivered = _fill(available - public, low, high)
    if not sum(delivered):
        raise FundingError("no transaction price")
    final = market.final(sum(delivered) + public, policy.weights, trade.remaining)
    # Pay out excess cash after final settlement, including any residual
    # term funding. Reserve the operating line first. Spend next period.
    collections = tuple(dispatch[i] + held[i] + price * final[i] for i in I)
    dividends = tuple(round(.35 * max(0, collections[i] - bridge[i] - buffers[i])) for i in I)
    dividend = sum(dividends)
    balances = tuple(collections[i] - dividends[i] for i in I)
    closing, repaid = sweep(arm, b, balances, bridge, low_cash - price * delivered[0],
                            high_cash - price * delivered[1] + dividend)
    protected = (0, 0)
    if fiscal is not None:
        protected = result.protected
    elif sectors is not None:
        protected = sectors.deliver(delivered[1], price)
        rich = replace(rich, liquid=rich.liquid-protected[1],
                       income=rich.income+protected[0]-protected[1])
    low_savings = high_savings = None
    released = 0
    if policy.restricted:
        close = savings.close_savings if term is None else term.close_savings
        spending = result.spending if fiscal is not None else tuple(price*x for x in delivered)
        low_savings = close(poor, spending[0], 0,
                                            round(.18*price*potential), policy.savings_rule)
        high_savings = close(rich, spending[1], dividend,
                                             round(.40*price*potential), policy.savings_rule)
        released = poor.released + rich.released
    facility = (finance.facility(final, trade.shipments, price, claims or None)
                if policy.facilities else None)
    h = 1 + p.conversion_growth
    sales = tuple(a+b for a, b in zip(final, receipt_totals(trade.shipments)))
    inventory = tuple(prior.inventory[i] + produced[i] - sales[i] for i in I)
    wear = (operations.wear if operations is not None else tuple(round(WEAR * k) for k in prior.capital))
    capital = tuple(prior.capital[i] - wear[i] + trade.investment[i] for i in I)
    # One-lot offset gives a finite signal when a firm has no sales.
    confidence = tuple(.65 * prior.confidence[i] + .35 * log(
        (sales[i] + 1) / (prior.sales[i] + 1) * old.potential / potential) for i in I)
    if operations is not None:
        # A successor's first sale has no comparable quarter of its own.
        confidence = tuple(0. if prior.active[i] and not operations.prior.active[i]
                           else confidence[i] for i in I)
    # Setup goods are intermediate use. Keep physical output in the plant
    # ledger and measure final volume net of setup in both Fisher baskets.
    before, now = (0, 0) if operations is None else operations.setup_costs()
    volume = fisher(old.produced - before, old.purchases, output - now, sum(delivered), h)
    row = Quarter(old.period + 1, output, price, old.conversion * h, old.output * volume,
                  *delivered, sum(trade.investment), public, tax_low, tax_high,
                  sum(inventory), sum(capital), sum(wear), wage, low_pay, pay - low_pay,
                  dividend, closing, funded, potential, efficiency, impulse, rate, inflation,
                  low + high - sum(delivered), sum(planned) - output)
    realized = row.price / old.price - 1
    belief = (survey.update_belief(prior.belief, prediction, realized, policy.gain)
              if policy.surveyed else beliefs.update(prior.belief, prediction, realized))
    execute = getattr(operations, "execute_projects", None)
    if execute is not None:
        installs = execute(decisions, trade.investment, prior)
    else:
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
                  maintenance, repairs, expansion, plans, credit, pressure,
                  claims, paid, losses, facility, low_savings, high_savings, planned, released)
    validate(old, prior, row, state, policy, term=term, household_payment=household_payment,
             protected=protected, posting=result.posting if fiscal is not None else None)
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
        recent = tuple(map(production.equipment_sales, states[-3:-1])) if policy.smooth_sales else ()
        try:
            row, state = _step(arm, p, shock, row, state, states[0], previous, current,
                               policy, crude, inflation, recent)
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
