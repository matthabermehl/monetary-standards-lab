"""Shared quarterly production, spending and working capital under F, B and K."""
from dataclasses import dataclass
from fractions import Fraction
import math

from lab.draws import DrawAddress, draw
from lab.policy import RateRule, Release
from lab.state import Period, Stamp
from .credit import Book, Funding, FundingError

# One initial quarter's output in physical lots. A quote is currency ticks per lot.
LOTS = 1_000_000
PRICE = 1_000_000
NOMINAL = LOTS * PRICE
WEAR = .02
CAPITAL_RATIO = 9.5
TAX_PER_MILLE = 326
WAGE_SHARE = .65
RULE = RateRule()


@dataclass(frozen=True, slots=True)
class Parameters:
    trend: float = .00425
    technology_sd: float = .0085
    demand_sd: float = .0035
    cost_sd: float = .007
    repricing: float = .65
    opening_investment: float = .2081
    conversion_growth: float = .00305
    interest_response: float = .55
    credit_multiple: float = 2.
    expectation_anchor: float = .02
    scarcity_response: float = .22
    retain: bool = True

    def __post_init__(self):
        if not (0 <= self.trend <= .02 and 0 < self.repricing <= 1
                and .1 <= self.opening_investment <= .4 and 0 <= self.conversion_growth <= .01
                and 0 <= self.interest_response <= 3 and .5 <= self.credit_multiple <= 4
                and -.05 <= self.expectation_anchor <= .10 and 0 <= self.scarcity_response <= .5
                and type(self.retain) is bool
                and all(0 <= sd <= .05 for sd in
                        (self.technology_sd, self.demand_sd, self.cost_sd))):
            raise ValueError("unsupported growth parameters")


@dataclass(frozen=True, slots=True)
class Shock:
    technology: float = 0.
    demand: float = 0.
    costs: float = 0.

    def __post_init__(self):
        if not all(-7 <= x <= 7 for x in (self.technology, self.demand, self.costs)):
            raise ValueError("unsupported growth innovation")


def innovations(world, horizon, study=1, law="uniform"):
    """Standardized innovations from common addresses, with optional left tails."""
    if type(horizon) is not int or horizon < 0:
        raise ValueError("invalid horizon")
    if law not in ("uniform", "downturn"):
        raise ValueError("unknown shock law")

    def impulse(t, slot):
        u = draw(DrawAddress(study, world, 0, 0, t, 1, slot))[1]
        smooth = math.sqrt(3) * (2 * u - 1)
        if law == "uniform" or slot == 12:
            return smooth
        event = draw(DrawAddress(study, world, 0, 0, t, 1, slot + 3))[1] < .025
        tail = (.025 - event) / math.sqrt(.025 * .975)
        return .4 * smooth + math.sqrt(.84) * tail

    return tuple(Shock(*(impulse(t, slot) for slot in (10, 11, 12)))
                 for t in range(1, horizon + 1))


@dataclass(frozen=True, slots=True)
class Quarter:
    period: int
    produced: int
    quote: int
    conversion: float
    output: float
    low: int
    high: int
    investment: int
    public: int
    tax_low: int
    tax_high: int
    inventory: int
    capital: int
    wear: int
    wage: int
    payroll_low: int
    payroll_high: int
    dividend: int
    book: Book
    funding: Funding | None
    potential: float
    efficiency: float
    productivity_shock: float
    annual_rate: float
    inflation_signal: float
    short_orders: int
    short_production: int

    @property
    def purchases(self):
        return self.low + self.high

    @property
    def consumption(self):
        return self.purchases * self.conversion

    @property
    def price(self):
        return self.quote / self.conversion


@dataclass(frozen=True)
class History:
    rows: tuple[Quarter, ...]
    failure: str | None = None


def _open(p):
    investment = round(p.opening_investment * LOTS)
    low = round(.4 * WAGE_SHARE * LOTS * (1 - TAX_PER_MILLE / 1000))
    public = round(WAGE_SHARE * LOTS * TAX_PER_MILLE / 1000)
    balances = Book(12 * NOMINAL // 10, 32 * NOMINAL // 100, 48 * NOMINAL // 100,
                    2 * NOMINAL, NOMINAL // 2)
    return Quarter(0, LOTS, PRICE, 1., float(LOTS), low, LOTS - investment - low - public, investment, public, 0, 0,
                   LOTS // 5, round(CAPITAL_RATIO * LOTS), round(WEAR * CAPITAL_RATIO * LOTS),
                   round(PRICE * WAGE_SHARE), 0, 0, 0, balances, None, LOTS, LOTS,
                   0., .03, .02, 0, 0)


def _rates(regime, previous, inflation, *, rule=RULE):
    gap = previous.produced / previous.potential - 1
    if regime == "F":
        t = Period(previous.period)
        releases = tuple(Release(name, t, Stamp(t, 1, 0), Fraction(round(value * 10**9), 10**9))
                         for name, value in (("inflation", inflation), ("output_gap", gap)))
        decision = rule.decide(Stamp(Period(t.quarter + 1), 0, 0),
                               Fraction(round(previous.annual_rate * 10**9), 10**9), releases)
        return float(decision.annual_rate)
    # Private funding premium responds to scarcity of the fixed reserve stock.
    pressure = previous.book.deposits / (4 * previous.book.reserves) - 1
    return max(0., .03 + .06 * pressure)


def _fill(available, low, high):
    if low + high <= available:
        return low, high
    low_share = round(Fraction(available * low, low + high))
    return low_share, available - low_share


def fisher(previous, previous_sales, current, sales, h):
    """Adjacent volume ratio with household conversion factor h and two final prices."""
    if not math.isfinite(h) or h <= 0:
        raise ValueError("expected positive relative conversion")
    prior_basket = previous - previous_sales + previous_sales / h
    new_basket = current - sales + h * sales
    if min(previous, current, prior_basket, new_basket) <= 0:
        raise FundingError("nonpositive Fisher cross-valuation")
    return math.sqrt((new_basket / previous) * (current / prior_basket))


def coupon_ticks(principal, rate, spread=0):
    """One-quarter reset contract. Integer fourth-root comparison at the half tick."""
    # Rates are quoted to twelve annual decimal places. Square roots round down.
    scale = 10**12
    gross = scale + round(rate * scale) + round(spread * scale)
    value = principal**4 * gross
    floor = math.isqrt(math.isqrt(value // scale))
    boundary = (2 * floor + 1)**4 * scale
    round_up = 16 * value > boundary or (16 * value == boundary and (floor - principal) % 2)
    return floor - principal + int(round_up)


def _step(regime, p, s, old, inflation):
    rate = round(_rates(regime, old, inflation), 12)
    # Current decisions see yesterday's information and today's innovation only.
    factor = 1 + p.trend
    impulse = .60 * old.productivity_shock + p.technology_sd * s.technology
    efficiency = old.efficiency * (factor + impulse)
    potential = efficiency ** .75 * (old.capital / CAPITAL_RATIO) ** .25
    productivity = potential / LOTS
    gap = old.produced / old.potential - 1
    excess = old.inventory / old.potential - .2
    outlook = p.expectation_anchor - p.scarcity_response * (old.book.loan / (4 * old.book.reserves) - 1)
    expected = (1 + .2 * inflation + .8 * outlook) ** .25 - 1
    lot_inflation = (1 + expected) * (1 + p.conversion_growth) - 1
    wage_base = .70 * old.wage + .30 * old.quote * WAGE_SHARE * (old.potential / LOTS)
    wage = round(wage_base * (1 + lot_inflation + p.trend + .60 * impulse + .025 * gap - .003 * excess))
    cost = wage / (WAGE_SHARE * productivity)
    price = round(old.quote * (1 + lot_inflation) * (1 - p.repricing)
                  + p.repricing * cost * (1 + p.cost_sd * s.costs))
    if min(wage, price) <= 0:
        raise FundingError("nonpositive quote")

    # Interest is annual effective, with the same loan spread in all arms.
    real_gap = (1 + rate) / (1 + expected) ** 4 - 1 - .01
    producer_gap = (1 + rate) / (1 + lot_inflation) ** 4 - 1 - .01
    planned_share = ((WEAR + p.trend) * CAPITAL_RATIO
                     + .95 * (old.investment / old.potential - (WEAR + p.trend) * CAPITAL_RATIO)
                     + .01 * (1 - old.capital / (CAPITAL_RATIO * potential))
                     - .01 * producer_gap)
    plan_i = max(0, round(potential * planned_share))
    sales = old.purchases + old.public + old.short_orders
    desired = round(.75 * potential + .25 * (factor * sales + plan_i) - .30 * excess * potential)
    planned = max(0, min(desired, int(1.15 * potential)))
    book = old.book
    interest = coupon_ticks(book.loan, old.annual_rate, .015)
    coupon = coupon_ticks(book.advance, old.annual_rate)
    funded = book.fund(regime, round(p.credit_multiple * price * planned),
                       old.capital * price, interest, coupon, retain=p.retain)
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


def simulate(regime, shocks, parameters=Parameters()):
    if regime not in ("F", "B", "K"):
        raise ValueError("unknown monetary regime")
    rows = [_open(parameters)]
    for shock in shocks:
        if len(rows) >= 5:
            inflation = rows[-1].price / rows[-5].price - 1
        else:
            # Opening contracts assume 2% annual inflation before the recorded history.
            inflation = rows[-1].price / PRICE * 1.02 ** ((5 - len(rows)) / 4) - 1
        try:
            rows.append(_step(regime, parameters, shock, rows[-1], inflation))
        except FundingError as error:
            return History(tuple(rows), f"quarter {len(rows)}: {error}")
    return History(tuple(rows))


def compare(shocks, parameters=Parameters()):
    tape = tuple(shocks)
    runs = {regime: simulate(regime, tape, parameters) for regime in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed base label changed outcomes")
    return runs
