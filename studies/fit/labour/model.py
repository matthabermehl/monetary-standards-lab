"""Common hourly production extension of the frozen growing-economy transition.

Keep the older grid's exact source files intact. The flat-workforce test compares
the full state against that implementation, including every financial posting.
"""
from dataclasses import replace
import math

from studies.fit.growing.model import (
    CAPITAL_RATIO, LOTS, PRICE, TAX_PER_MILLE, WAGE_SHARE, WEAR, FundingError,
    History, Quarter, _fill, _open, _rates, coupon_ticks, fisher,
)


def _step(regime, p, s, old, inflation, previous, current, projects=None):
    rate = round(_rates(regime, old, inflation), 12)
    # Current decisions see yesterday's information and today's innovation only.
    # Hourly efficiency and head count enter once each. Planned aggregate
    # spending and replacement investment use growth in total effective hours.
    factor = (1 + current.growth) * (current.hours / previous.hours)
    impulse = .60 * old.productivity_shock + p.technology_sd * s.technology
    efficiency = old.efficiency * (1 + current.growth + impulse)
    potential = (efficiency * current.hours) ** .75 * (old.capital / CAPITAL_RATIO) ** .25
    productivity = potential / (LOTS * current.hours)
    gap = old.produced / old.potential - 1
    excess = old.inventory / old.potential - .2
    outlook = p.expectation_anchor - p.scarcity_response * (old.book.loan / (4 * old.book.reserves) - 1)
    expected = (1 + .2 * inflation + .8 * outlook) ** .25 - 1
    lot_inflation = (1 + expected) * (1 + p.conversion_growth) - 1
    wage_base = .70 * old.wage + .30 * old.quote * WAGE_SHARE * (old.potential / (LOTS * previous.hours))
    wage = round(wage_base * (1 + lot_inflation + current.growth + .60 * impulse + .025 * gap - .003 * excess))
    cost = wage / (WAGE_SHARE * productivity)
    price = round(old.quote * (1 + lot_inflation) * (1 - p.repricing)
                  + p.repricing * cost * (1 + p.cost_sd * s.costs))
    if min(wage, price) <= 0:
        raise FundingError("nonpositive quote")

    # Interest is annual effective, with the same loan spread in all arms.
    real_gap = (1 + rate) / (1 + expected) ** 4 - 1 - .01
    producer_gap = (1 + rate) / (1 + lot_inflation) ** 4 - 1 - .01
    hours_growth = current.hours / previous.hours - 1
    normal_i = (WEAR + current.growth + (1 + current.growth) * hours_growth) * CAPITAL_RATIO
    planned_share = (normal_i
                     + .95 * (old.investment / old.potential - normal_i)
                     + .01 * (1 - old.capital / (CAPITAL_RATIO * potential))
                     - .01 * producer_gap)
    collateral = old.capital * price
    if projects is None:
        plan_i = max(0, round(potential * planned_share * current.investment_factor))
    else:
        # A project authorization changes orders. Only Book.fund posts cash.
        plan_i, collateral = projects.plan(old, potential, normal_i, producer_gap, price)
    sales = old.purchases + old.public + old.short_orders
    desired = round(.75 * potential + .25 * (factor * sales + plan_i) - .30 * excess * potential)
    planned = max(0, min(desired, int(1.15 * potential)))
    book = old.book
    interest = coupon_ticks(book.loan, old.annual_rate, .015)
    coupon = coupon_ticks(book.advance, old.annual_rate)
    funded = book.fund(regime, round(p.credit_multiple * price * planned),
                       collateral, interest, coupon, retain=p.retain)
    unit_pay = wage / productivity
    output = min(planned, int(funded.book.firm / unit_pay))
    if not output:
        raise FundingError("unfunded production")
    payroll = round(unit_pay * output)
    low_pay = round(.4 * payroll)
    # Own-account capital uses the same paid labour and goods as consumption.
    investment = min(plan_i, output)
    wear = round(WEAR * old.capital)
    capital = old.capital - wear + investment
    available = old.inventory + output - investment
    dividend = min(funded.book.firm - payroll,
                   max(0, round(.35 * (funded.book.firm - .94 * price * potential))))
    # Withholding buys whole lots of public services. Any change stays with workers.
    public = min(available, (TAX_PER_MILLE * payroll) // (1000 * price))
    tax = public * price
    tax_low = (2 * tax + 2) // 5
    tax_high = tax - tax_low
    wallets = funded.book.pay(low_pay, payroll - low_pay, dividend).sell(tax_low, tax_high)
    available -= public

    def order(prior, income, cash, balance_target, buffer, sensitivity):
        normal = balance_target * potential
        resources = .40 * normal + .60 * income / price + .15 * ((cash - income) / price - buffer * potential)
        desired = ((1 - sensitivity) * prior * factor / math.sqrt(1 + p.conversion_growth) + sensitivity * resources
                   - prior * .2 * p.interest_response * real_gap + prior * p.demand_sd * s.demand)
        return min(cash // price, max(0, round(desired)))

    low = order(old.low, low_pay - tax_low + coupon, wallets.low, .18, .32, .16)
    high_income = payroll - low_pay - tax_high + dividend + interest - coupon - funded.retained
    high = order(old.high, high_income, wallets.high, .40, .48, .12)
    delivered = _fill(available, low, high)
    closing = wallets.sell(delivered[0] * price, delivered[1] * price)
    inventory = available - sum(delivered)
    if not sum(delivered):
        raise FundingError("no transaction price")
    h = 1 + p.conversion_growth
    volume = fisher(old.produced, old.purchases, output, sum(delivered), h)
    return Quarter(old.period + 1, output, price, old.conversion * h,
                   old.output * volume, *delivered, investment, public,
                   tax_low, tax_high, inventory, capital,
                   wear, wage, low_pay, payroll - low_pay, dividend, closing, funded,
                   potential, efficiency, impulse, rate, inflation,
                   low + high - sum(delivered), planned - output)


def simulate(regime, shocks, parameters, labour, *, projects=None):
    if regime not in ("F", "B", "K"):
        raise ValueError("unknown monetary regime")
    rows = [replace(_open(parameters), inflation_signal=parameters.expectation_anchor)]
    for shock, previous, current in zip(shocks, labour[:-1], labour[1:], strict=True):
        if len(rows) >= 5:
            inflation = rows[-1].price / rows[-5].price - 1
        else:
            # Before a full year is observed, fill only missing quarters with the prior.
            inflation = rows[-1].price / PRICE * (1 + parameters.expectation_anchor) ** ((5 - len(rows)) / 4) - 1
        try:
            row = _step(regime, parameters, shock, rows[-1], inflation, previous, current, projects)
            if projects is not None:
                projects.settle(row)
            rows.append(row)
        except FundingError as error:
            return History(tuple(rows), f"quarter {len(rows)}: {error}")
    return History(tuple(rows))


def compare(shocks, parameters, labour, *, common=False):
    tape = tuple(shocks)
    if len(tape) + 1 != len(labour):
        raise ValueError("supply and innovation calendars disagree")
    fixed = parameters if common else replace(parameters, expectation_anchor=-.02)
    runs = {arm: simulate(arm, tape, parameters if arm == "F" else fixed, labour)
            for arm in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed base label changed outcomes")
    return runs
