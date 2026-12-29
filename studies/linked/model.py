"""Quarterly synthetic population, bank and real economy. Shared across F, B, K."""
from dataclasses import dataclass, replace

from studies.fit.growing.model import (CAPITAL_RATIO, LOTS, NOMINAL, PRICE, WAGE_SHARE,
                                       WEAR, FundingError, Shock, _rates)
from . import mortgage
from .bank import Bank, buy, close_credit, fund
from .population import Population, allocate, gaps, pension, population


@dataclass(frozen=True, slots=True)
class Scenario:
    fertility: float = 2.1
    migration: str = "zero"
    longevity: str = "stable"
    productivity: float = .01
    pricing: str = "risk"
    prior: str = "headline"
    stress: bool = False
    smoothing: bool = True
    damped: bool = True
    buffer: bool = False
    feedback: bool = False
    covenant: bool = True

    def __post_init__(self):
        if (self.fertility not in (.8, 1.2, 1.6, 2.1, 2.5, 3.0)
                or self.productivity not in (0., .01, .02)
                or self.pricing not in ("risk", "fixed", "none")
                or self.prior not in ("headline", "common")
                or any(type(x) is not bool for x in (self.stress, self.smoothing, self.damped,
                                                    self.buffer, self.feedback, self.covenant))):
            raise ValueError("unsupported design")
        if self.feedback and (self.migration != "zero" or self.longevity != "stable"):
            raise ValueError("birth response requires a closed population and stable longevity")
        self.people(0)

    def people(self, quarter):
        return population(quarter, self.fertility, self.migration, self.longevity)


@dataclass(frozen=True, slots=True)
class State:
    period: int
    people: Population
    belief: float
    book: Bank = Bank()
    annual_rate: float = .03
    quote: int = PRICE
    wage: int = round(PRICE * WAGE_SHARE)
    efficiency: float = LOTS
    impulse: float = 0.
    potential: float = LOTS
    produced: int = LOTS
    capital: int = round(CAPITAL_RATIO * LOTS)
    inventory: int = LOTS // 5
    investment: int = 210_000
    orders: int = 790_000
    payroll_low: int = 26 * NOMINAL // 100
    account: mortgage.LoanState | None = None
    loss_rate: float = 0.
    purchases: tuple[int, int] = (180_000, 400_000)


@dataclass(frozen=True, slots=True)
class Flow:
    state: State
    price_signal: float
    expected: float
    requested_credit: int
    credit_gap: int
    firm_draw: int
    interest: int
    coupon: int
    payroll: int
    dividend: int
    payout: int
    public: int
    pension_owed: int
    pension_paid: int
    new_mortgage: int
    decision: str
    mortgage_rate: float
    due: int
    paid: int
    accrued: int
    loss: int
    delivered: tuple[int, int, int]
    cash_gap: int
    supply_gap: int

    @property
    def unmet(self):
        return self.cash_gap + self.supply_gap


def opening(regime, scenario):
    if regime not in ("F", "B", "K"):
        raise ValueError("unknown regime")
    prior = -.02 if regime != "F" and scenario.prior == "headline" else .02
    return State(0, scenario.people(0), prior)


def _application(old, pricing):
    if old.period % mortgage.TERM or pricing == "none":
        return old.book, old.account, "none", 0, 0.
    if old.account or old.book.household:
        raise ArithmeticError("overlapping loan")
    # Every ten years a new cohort in this pooled sector buys an existing
    # dwelling. The preceding wage bill sets the price and the underwriting base.
    principal = 3 * old.payroll_low // 2
    if not principal:
        return old.book, None, "no_income", 0, 0.
    offer = mortgage.quote(principal=principal, wages=old.payroll_low, room=old.book.room,
                           annual_rate=old.annual_rate, loss_rate=old.loss_rate, pricing=pricing)
    draw = principal if offer.account else 0
    return (buy(old.book, draw) if draw else old.book, offer.account, offer.reason, draw,
            offer.annual_rate)


def _production(old, people, trend, expected, rate, shock):
    # One physical good. A unit of labour is the opening workforce divided by LOTS.
    impulse = .60 * old.impulse + .0085 * shock.technology
    efficiency = old.efficiency * (1 + trend + impulse)
    potential = (efficiency * people.labour) ** .75 * (old.capital / CAPITAL_RATIO) ** .25
    productivity = potential / (LOTS * people.labour)
    previous_productivity = old.potential / (LOTS * old.people.labour)
    gap = old.produced / old.potential - 1
    excess = old.inventory / old.potential - .2
    wage_base = .70 * old.wage + .30 * old.quote * WAGE_SHARE * previous_productivity
    wage = round(wage_base * (1 + expected + trend + .60 * impulse + .025 * gap - .003 * excess))
    unit_pay = wage / productivity
    price = round(.35 * old.quote * (1 + expected) + .65 * unit_pay / WAGE_SHARE * (1 + .007 * shock.costs))
    if min(wage, price) <= 0:
        raise FundingError("nonpositive quote")
    real_gap = (1 + rate) / (1 + expected) ** 4 - 1 - .01
    normal = (WEAR + trend) * CAPITAL_RATIO
    share = (normal + .95 * (old.investment / old.potential - normal)
             + .01 * (1 - old.capital / (CAPITAL_RATIO * potential)) - .01 * real_gap)
    plan = max(0, round(potential * share))
    desired = round(.75 * potential + .25 * ((1 + trend) * old.orders + plan) - .30 * excess * potential)
    planned = max(0, min(desired, int(1.15 * potential)))
    if not planned:
        raise FundingError("no production planned")
    return efficiency, impulse, potential, wage, unit_pay, price, real_gap, plan, planned


def step(regime, scenario, old, signal, shock, *, people=None):
    q = old.period + 1
    if people is None:
        people = scenario.people(q)
    rate = round(_rates(regime, old, signal), 12)
    persistence = .6 if scenario.damped else .8
    belief = old.belief if q <= 4 else persistence * old.belief + .2 * signal
    if not -.5 < belief < .5:
        raise FundingError("belief outside numerical support")
    expected = (1 + belief) ** .25 - 1
    bank, active, decision, new, mortgage_rate = _application(old, scenario.pricing)
    trend = (1 + scenario.productivity) ** .25 - 1
    efficiency, impulse, potential, wage, unit_pay, price, real_gap, plan, planned = (
        _production(old, people, trend, expected, rate, shock))
    target = 2 * price * planned
    finance = fund(bank, regime, target, old.capital * price, old.annual_rate)
    bank = finance.book
    output = min(planned, int(bank.firm / unit_pay))
    if not output:
        raise FundingError("unfunded production")
    payroll = round(unit_pay * output)
    if payroll == 0:
        raise FundingError("payroll below one tick")
    # A utilization covenant scales new investment when the revolver is rationed.
    limit = plan * min(bank.loan, target) // target if scenario.covenant else plan
    investment = min(output, limit)
    capital = old.capital - round(WEAR * old.capital) + investment
    available = old.inventory + output - investment
    dividend = min(bank.firm - payroll, max(0, round(.35 * (bank.firm - .94 * price * potential))))
    # A temporary redistribution of earnings, preserving the full payroll.
    exposed = scenario.stress and 86 <= q <= 93
    low_pay = (1 if exposed else 4) * payroll // 10
    owed, transfer = pension(people, payroll)
    public = min(available, (163 * payroll) // (1000 * price))
    deductions = public * price + transfer
    low_tax = deductions * low_pay // payroll
    low_income = low_pay - low_tax
    high_income = payroll - deductions - low_income
    bank = replace(bank, firm=bank.firm - payroll - dividend + public * price,
                   low=bank.low + low_income, high=bank.high + high_income + dividend,
                   retired=bank.retired + transfer)
    # Pay from liquid wealth only after reserving the essentials budget.
    receipt = mortgage.service(active, max(0, bank.low - people.needs[0] * price))
    bank, payout = close_credit(bank, receipt, finance.interest - finance.coupon, buffer=scenario.buffer)
    loss_rate = 0. if decision != "none" else old.loss_rate
    if receipt.loss:
        loss_rate = receipt.loss / active.terms.principal_ticks

    def order(group, income, buffer, propensity):
        cash = bank.wallets[group]
        discretionary = (income / price + propensity * ((cash - income) / price - buffer * potential))
        response = -.11 * real_gap + .0035 * shock.demand
        if scenario.smoothing:
            prior = old.purchases[group]
            weight, normal = ((.16, .18), (.12, .40))[group]
            resources = discretionary + .40 * (normal * potential - income / price)
            desired = round((1 - weight) * prior * (1 + trend) + weight * resources + prior * response)
        else:
            desired = round(discretionary * (1 + response))
        return min(cash // price, max(people.needs[group], desired))

    requested = (order(0, low_income + finance.coupon - receipt.paid, .32, .15),
                 order(1, high_income + dividend + payout, .48, .10),
                 bank.retired // price)
    delivered = allocate(available - public, requested, people.needs)
    cash_gap, supply_gap = gaps(people.needs, bank.wallets, price, delivered)
    low, high, retired = (wallet - price * qty for wallet, qty in zip(bank.wallets, delivered, strict=True))
    bank = replace(bank, firm=bank.firm + sum(delivered) * price, low=low, high=high, retired=retired)
    inventory = available - public - sum(delivered)
    state = State(q, people, belief, bank, rate, price, wage, efficiency, impulse, potential, output,
                  capital, inventory, investment, sum(requested) + public, low_pay, receipt.account, loss_rate, delivered[:2])
    flow = Flow(state, signal, belief, target, finance.rationed, finance.draw, finance.interest,
                finance.coupon, payroll, dividend, payout, public, owed, transfer, new, decision,
                mortgage_rate, receipt.due, receipt.paid, receipt.interest, receipt.loss,
                delivered, cash_gap, supply_gap)
    check(old, flow, regime)
    return flow


def check(old, flow, regime):
    """Repeat period postings from the opening balances, separately by owner."""
    s, f = flow.state, flow
    b, end = old.book, s.book
    price = s.quote
    gross = f.payroll
    withheld = f.public * price + f.pension_paid
    net_low = s.payroll_low - withheld * s.payroll_low // gross
    net_high = gross - withheld - net_low
    targets = {
        "firm": b.firm - f.interest + f.firm_draw - gross - f.dividend + price * (f.public + sum(f.delivered)),
        "low": b.low + net_low + f.coupon - f.paid - price * f.delivered[0],
        "high": b.high + net_high + f.new_mortgage + f.payout + f.dividend - price * f.delivered[1],
        "retired": b.retired + f.pension_paid - price * f.delivered[2],
        "loan": b.loan + f.firm_draw,
        "household": b.household + f.new_mortgage + f.accrued - f.paid - f.loss,
        "equity": b.equity + f.interest - f.coupon + f.accrued - f.loss - f.payout,
        "reserves": b.reserves + end.advance - b.advance,
    }
    for name, target in targets.items():
        if getattr(end, name) != target:
            raise ArithmeticError("mismatched " + name)
    base = b.reserves - b.advance
    expected_advance = max(0, (end.loan + 3) // 4 - base) if regime == "F" else 0
    if expected_advance != end.advance or f.credit_gap != max(0, f.requested_credit - end.loan):
        raise ArithmeticError("unexplained funding")
    if (f.pension_owed, f.pension_paid) != pension(s.people, gross):
        raise ArithmeticError("pension budget")
    missed_cash = sum(max(0, need - used - cash // price)
                      for need, used, cash in zip(s.people.needs, f.delivered, end.wallets, strict=True))
    if missed_cash != f.cash_gap:
        raise ArithmeticError("affordability mismatch")
    if (end.household != mortgage.balance(s.account) or f.pension_paid > f.pension_owed
            or f.pension_paid * 5 > gross or s.period != old.period + 1):
        raise ArithmeticError("claim mismatch")
    if (min(s.inventory, s.investment, s.capital) < 0 or
            old.inventory + s.produced != s.investment + f.public + sum(f.delivered) + s.inventory or
            s.capital != old.capital - round(WEAR * old.capital) + s.investment):
        raise ArithmeticError("physical conservation")
    gaps_total = sum(max(0, n - d) for n, d in zip(s.people.needs, f.delivered, strict=True))
    if f.unmet != gaps_total or min(f.cash_gap, f.supply_gap) < 0:
        raise ArithmeticError("unexplained essential gap")


@dataclass(frozen=True, slots=True)
class History:
    rows: tuple[Flow, ...]
    stop: str = ""


def simulate(regime: str, scenario: Scenario, tape: tuple[Shock, ...]) -> History:
    old = opening(regime, scenario)
    prices = [old.quote]
    rows = []
    if scenario.feedback:
        from .feedback import opening_cohorts, snapshot, transition
        cohorts = opening_cohorts()
        missing = required = 0
    for shock in tape:
        people = None
        if scenario.feedback:
            if old.period and old.period % 4 == 0:
                cohorts = transition(cohorts, scenario.fertility, missing, required)
                missing = required = 0
            people = snapshot(cohorts)
        signal = prices[-1] / prices[max(0, old.period - 4)] * 1.02 ** (max(0, 4 - old.period) / 4) - 1
        try:
            flow = step(regime, scenario, old, signal, shock, people=people)
        except FundingError as exc:
            return History(tuple(rows), str(exc))
        rows.append(flow)
        old = flow.state
        prices.append(old.quote)
        if scenario.feedback:
            required += people.needs[0]
            missing += max(0, people.needs[0] - flow.delivered[0])
        if old.book.equity < 0:
            return History(tuple(rows), "negative bank equity")
    return History(tuple(rows))
