"""A quarterly coupled fiat reference for synthetic experiments."""
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
import math

from lab.bank import BankPolicy, Entry, Payment, require
from lab.ledger import Claim
from lab.money import SettlementLedger
from lab.money.rules import FiatPolicy
from lab.policy import RateRule, Release
from lab.state import Account, Actor, Amount, Event, Period, Stamp, Unit


MONEY = 10**12
UNIT = Unit('benchmark-fiat', 'currency', MONEY)
STEADY_RATE = Fraction(1, 200)
WAGE = Fraction(5, 6)
DEBT = Fraction(28, 5)
# Both real note faces have denominator 25, so the nominal mark is an integer
# number of currency ticks at every allowed production price.
PRICE_TICK = Fraction(25, MONEY)
SHARES = (Fraction(2, 5), Fraction(3, 5))
# One actor per type, with efficiency 0.8 / 1.2 and steady hours 0.5 each.
HOUSEHOLDS = ('low', 'high')
FIRM = 'firm'
TREASURY = 'treasury'
ACTORS = ('household', 'household', 'firm', 'treasury', 'central_bank', 'bank')
OWNERS = dict(zip((*HOUSEHOLDS, FIRM, TREASURY, 'issuer', 'bank'), range(1, 7), strict=True))
CASH = (*HOUSEHOLDS, FIRM, TREASURY)
CAPACITY = Fraction(3, 2)


def _fraction(value):
    if type(value) is float and math.isfinite(value):
        return Fraction(str(value))
    if type(value) in (int, Fraction):
        return Fraction(value)
    raise ValueError('use a finite integer, fraction or float')


@dataclass(frozen=True, slots=True)
class FiatConfig:
    """Dimensionless behavioural slopes and opening nominal cash in steady output units."""

    price_mode: str = 'sticky'
    price_adjustment: Fraction = Fraction(1, 4)
    wage_response: Fraction = Fraction(2, 5)
    income_response: Fraction = Fraction(9, 20)
    liquidity_response: Fraction = Fraction(3, 20)
    rate_response: Fraction = Fraction(2)
    household_cash: Fraction = Fraction(3, 10)
    firm_cash: Fraction = Fraction(1)
    cash_shift: Fraction = Fraction(0)

    def __post_init__(self):
        if self.price_mode not in ('sticky', 'flexible'):
            raise ValueError('price_mode must be sticky or flexible')
        for field in ('price_adjustment', 'wage_response', 'income_response',
                      'liquidity_response', 'rate_response', 'household_cash', 'firm_cash', 'cash_shift'):
            object.__setattr__(self, field, _fraction(getattr(self, field)))
        if not (0 < self.price_adjustment <= 1 and 0 <= self.wage_response <= 1
                and 0 <= self.income_response <= Fraction(17, 20)
                and 0 <= self.liquidity_response <= 1 and self.rate_response >= 0
                and self.household_cash >= 0 and self.firm_cash >= 0
                and -self.household_cash * SHARES[0] <= self.cash_shift <= self.household_cash * SHARES[1]):
            raise ValueError('fiat configuration outside supported bounds')


@dataclass(frozen=True, slots=True)
class HouseholdReport:
    name: str
    hours: Fraction
    wages: Fraction
    consumption: Fraction
    demand: Fraction
    offered: Fraction
    dividends: Fraction
    tax: Fraction
    interest: Fraction
    opening_cash_ticks: int
    closing_cash_ticks: int
    opening_note_ticks: int
    debt_ticks: int
    assessed_tax_ticks: int


@dataclass(frozen=True, slots=True)
class QuarterReport:
    quarter: int
    productivity: Fraction
    consumption: Fraction
    output: Fraction
    price: Fraction
    inflation: Fraction
    nominal_rate: Fraction
    real_rate: Fraction
    effort: Fraction
    debt: Fraction
    nominal_debt: Fraction
    tax: Fraction
    interest: Fraction
    scrappage: Fraction
    wage: Fraction
    households: tuple[HouseholdReport, ...]
    opening_cash_ticks: tuple[int, ...]  # Low type, high type, firm, treasury.
    closing_cash_ticks: tuple[int, ...]
    unpaid_tax_ticks: int
    unpaid_interest_ticks: int
    accrued_coupon_ticks: Fraction
    coupon_rounding_ticks: Fraction
    price_gap: Fraction
    residuals: dict[str, int | Fraction]
    status: str


@dataclass(frozen=True, slots=True)
class FiatRun:
    config: FiatConfig
    steady: QuarterReport
    quarters: tuple[QuarterReport, ...]
    journal: tuple[Entry, ...]

    @property
    def survived(self):
        """Whether all requested quarters completed with production and paid tax and interest."""
        return all(row.status == 'settled' for row in self.quarters)


def productivity_path(horizon: int, impact=0.001, persistence=0.8) -> tuple[Fraction, ...]:
    """A tape of additive deviations from steady productivity 1."""
    impact, persistence = _fraction(impact), _fraction(persistence)
    if type(horizon) is not int or horizon < 0 or impact <= -1 or not 0 <= persistence < 1:
        raise ValueError('invalid productivity shock path inputs')
    return tuple(impact * persistence**quarter for quarter in range(horizon))


def simulate(productivity_deviations: Iterable, config: FiatConfig = FiatConfig()) -> FiatRun:
    """Consume one shock per quarter using only that quarter and previously settled state.

    The report retains a terminal shortfall quarter and leaves later shocks unconsumed.
    The steady reference is the analytical seed, including under alternate opening stocks.
    """
    economy = _FiatEconomy(config)
    quarters = []
    for quarter, deviation in enumerate(productivity_deviations, 1):
        productivity = 1 + _fraction(deviation)
        if productivity <= 0:
            raise ValueError('productivity must remain positive')
        result = economy.step(quarter, productivity)
        quarters.append(result)
        if result.status != 'settled':
            break
    return FiatRun(config, economy.steady, tuple(quarters), economy.ledger.journal)


def _amount(ticks):
    return Amount(ticks, UNIT)


def _split(ticks, left_share=SHARES[0]):
    """Allocate an integer total with largest-remainder rounding for two recipients."""
    left = round(ticks * left_share)
    return left, ticks - left


def _steady(config):
    buffers = _split(round(config.household_cash * MONEY))
    wages = _split(round(WAGE * MONEY))
    taxes = _split(round(DEBT * STEADY_RATE * MONEY))
    dividends = _split(round((1 - WAGE) * MONEY))
    notes = _split(round(DEBT * MONEY))
    cash = (*buffers, round(config.firm_cash * MONEY), 0)
    households = tuple(HouseholdReport(
        name, Fraction(1, 2), Fraction(wages[i], MONEY), SHARES[i], SHARES[i], SHARES[i],
        Fraction(dividends[i], MONEY), Fraction(taxes[i], MONEY), Fraction(taxes[i], MONEY),
        buffers[i], buffers[i], notes[i], notes[i], taxes[i],
    ) for i, name in enumerate(HOUSEHOLDS))
    return QuarterReport(
        0, Fraction(1), Fraction(1), Fraction(1), Fraction(1), Fraction(0), STEADY_RATE,
        STEADY_RATE, Fraction(1), DEBT, DEBT, DEBT * STEADY_RATE, DEBT * STEADY_RATE, Fraction(0), WAGE,
        households, cash, cash, 0, 0, DEBT * STEADY_RATE * MONEY, Fraction(0), Fraction(0), {}, 'analytical_seed',
    )


@dataclass(frozen=True, slots=True)
class _PublicNote:
    holder: str
    obligor: str
    face: Fraction

    def mark(self, price):
        ticks = self.face * price * MONEY
        require(ticks.denominator == 1, 'public note mark is off the price grid')
        return int(ticks)


class _FiatEconomy:
    def __init__(self, config):
        self.config = config
        self.steady = self.previous = _steady(config)
        low, high, firm, treasury = self.steady.closing_cash_ticks
        shifted = round((config.household_cash * SHARES[0] + config.cash_shift) * MONEY)
        cash = (shifted, low + high - shifted, firm, treasury)
        self.notes = tuple(_PublicNote(name, TREASURY, DEBT * share)
                           for name, share in zip(HOUSEHOLDS, SHARES, strict=True))
        self.interest_remainder = Fraction(0)
        start = Stamp(Period(0), 0, 0)
        actors = tuple(Actor(i, kind, start.period, 'benchmark') for i, kind in enumerate(ACTORS, 1))
        accounts = []
        claims = []

        def pair(key, holder, debtor, instrument, ticks):
            debtor = OWNERS[debtor]
            accounts.extend((
                Account(key, OWNERS[holder], _amount(ticks), instrument=instrument, issuer_or_outside=debtor),
                Account(f'{key}-liability', debtor, _amount(ticks), instrument='liability',
                        issuer_or_outside=debtor),
            ))
            claims.append(Claim(key, key, f'{key}-liability'))

        for key, ticks in zip(CASH, cash, strict=True):
            pair(key, key, 'issuer', 'cash', ticks)
        pair('reserve', 'bank', 'issuer', 'reserve', 0)
        pair('issuer-funding', 'issuer', 'bank', 'deposit', 0)
        # F02 rates are supplied as simple annualized rates (four quarters per year).
        self.rule = RateRule(inflation_target=Fraction(0), neutral_real=4 * STEADY_RATE,
                             inflation_weight=Fraction(3, 2), output_weight=Fraction(0),
                             smoothing=Fraction(0))
        self.ledger = SettlementLedger(
            regime='F', actors=actors, accounts=tuple(accounts), claims=tuple(claims), unit=UNIT,
            as_of=start, policies={OWNERS['bank']: BankPolicy()},
            fiat=FiatPolicy(OWNERS['issuer'], 'issuer-funding', (), self.rule, 4 * STEADY_RATE),
        )

    def event(self, kind):
        self.sequence += 1
        return Event(f'{self.quarter}:{kind}', Stamp(Period(self.quarter), self.sequence, 0), kind, 0, kind)

    def cash(self):
        return tuple(self.ledger.account(key).balance.ticks for key in CASH)

    def clear(self, kind, instructions):
        event = self.event(kind)
        orders = tuple(Payment(f'{event.event_id}:{source}:{target}', OWNERS[source],
                               source, target, _amount(ticks))
                       for source, target, ticks in instructions if ticks)
        entry = self.ledger.clear_wave(event, orders)
        settled = {(row.payment.source, row.payment.destination): row.paid_ticks for row in entry.settlements}
        return tuple(settled.get((source, target), 0) for source, target, _ in instructions)

    def fiscal(self, due, opening_remainder):
        # Positive coupons are funded by taxes first. Negative coupons are
        # collected first and fund matched rebates. Treasury cannot borrow.
        exact_due = due + opening_remainder
        signed_ticks = int(exact_due)
        assessments = _split(signed_ticks)
        debits = self.clear('tax' if signed_ticks >= 0 else 'negative_coupon', tuple(
            (note.holder, note.obligor, abs(ticks))
            for note, ticks in zip(self.notes, assessments, strict=True)
        ))
        credits = self.clear('coupon' if signed_ticks >= 0 else 'tax_rebate', tuple(
            (note.obligor, note.holder, ticks)
            for note, ticks in zip(self.notes, _split(sum(debits)), strict=True)
        ))
        self.interest_remainder = exact_due - signed_ticks
        if signed_ticks >= 0:
            return assessments, debits, credits
        return assessments, tuple(-ticks for ticks in credits), tuple(-ticks for ticks in debits)

    def step(self, quarter, z):
        self.quarter, self.sequence = quarter, 0
        opening = self.cash()
        prior = self.previous
        released = Stamp(Period(quarter - 1), 99, 0)
        releases = (
            Release('inflation', released.period, released, 4 * prior.inflation),
            Release('output_gap', released.period, released, prior.output - 1),
        )
        decision = self.ledger.issuer.open_quarter(self.event('policy'), self.rule, releases)
        self.ledger.issuer.pay_reserve_interest(self.event('reserve_interest'))
        nominal_rate = decision.annual_rate / 4
        expected_real = (1 + nominal_rate) / (1 + prior.inflation) - 1

        wage = WAGE * (1 + self.config.wage_response * (z - 1))
        target_price = wage / (WAGE * z)
        adjustment = self.config.price_adjustment if self.config.price_mode == 'sticky' else 1
        quote = prior.price + adjustment * (target_price - prior.price)
        price = round(quote / PRICE_TICK) * PRICE_TICK
        require(price > 0, 'price below minimum quote unit')
        inflation = price / prior.price - 1
        real_rate = (1 + nominal_rate) / (1 + inflation) - 1

        orders = []
        for i, share in enumerate(SHARES):
            slope = self.config.income_response + (Fraction(3, 20) if i == 0 else -Fraction(3, 20))
            slope = max(Fraction(0), slope)
            expected_income = wage * share * prior.effort / price + prior.households[i].dividends / prior.price
            money_gap = Fraction(opening[i], MONEY) / price - Fraction(self.steady.closing_cash_ticks[i], MONEY)
            demand = (share + slope * (expected_income - share) + self.config.liquidity_response * money_gap
                      - self.config.rate_response * share * (expected_real - STEADY_RATE))
            orders.append(max(0, round(demand * price * MONEY)))

        # The wage bill must be prefundable, even if none of the produced goods sell.
        labour_limit = int(CAPACITY * z * price * MONEY)
        cash_limit = int(opening[2] * z * price / wage)
        output_ticks = min(sum(orders), labour_limit, cash_limit)
        output = Fraction(output_ticks, MONEY) / price
        effort = output / z
        payroll = _split(round(wage * effort * MONEY))
        wages = self.clear('payroll', tuple((FIRM, name, ticks)
                                           for name, ticks in zip(HOUSEHOLDS, payroll, strict=True)))
        require(wages == payroll, 'prefunded payroll did not settle')

        old_debt = tuple(note.mark(prior.price) for note in self.notes)
        new_debt = tuple(note.mark(price) for note in self.notes)
        accrued = DEBT * real_rate * price * MONEY
        opening_remainder = self.interest_remainder
        due, taxes, interest = self.fiscal(accrued, opening_remainder)
        paid_tax, paid_interest = sum(taxes), sum(interest)
        unpaid_tax = sum(abs(due_i - paid_i) for due_i, paid_i in zip(due, taxes, strict=True))
        unpaid_interest = sum(abs(due_i - paid_i) for due_i, paid_i in zip(due, interest, strict=True))

        allocations = _split(output_ticks, Fraction(orders[0], sum(orders))) if output_ticks else (0, 0)
        receipts = self.clear('goods', tuple((name, FIRM, ticks)
                                             for name, ticks in zip(HOUSEHOLDS, allocations, strict=True)))
        dividends = self.clear('dividend', tuple(
            (FIRM, name, ticks)
            for name, ticks in zip(HOUSEHOLDS, _split(max(0, sum(receipts) - sum(wages))), strict=True)
        ))
        closing = self.cash()
        self.ledger.reconcile()
        consumption = Fraction(sum(receipts), MONEY) / price
        scrappage = Fraction(sum(allocated - paid for allocated, paid in zip(allocations, receipts, strict=True)),
                             MONEY) / price

        hours = (effort / 2, effort / 2)
        revaluation = sum(new_debt) - sum(old_debt)
        net_positions = {key: self.ledger.balance_sheet(owner).equity for key, owner in OWNERS.items()}
        for note, marked in zip(self.notes, new_debt, strict=True):
            net_positions[note.holder] += marked
            net_positions[note.obligor] -= marked
        residuals = {
            'monetary_stock_ticks': sum(closing) - sum(opening),
            'issued_cash_ticks': sum(closing) - self.ledger.stock,
            'public_debt_units': Fraction(sum(new_debt), MONEY) / price - DEBT,
            'public_debt_revaluation_ticks': revaluation - DEBT * (price - prior.price) * MONEY,
            'note_return_ticks': revaluation + accrued - nominal_rate * sum(old_debt),
            'coupon_rounding_ticks': sum(due) + self.interest_remainder - accrued - opening_remainder,
            'fiscal_cash_ticks': closing[3] - (opening[3] + paid_tax - paid_interest),
            'fiscal_primary_balance_ticks': paid_tax - paid_interest,
            'firm_cash_ticks': closing[2] - (opening[2] + sum(receipts) - sum(wages) - sum(dividends)),
            'goods_units': output - consumption - scrappage,
            'labour_units': effort - sum(hours_i * 2 * share for hours_i, share in zip(hours, SHARES, strict=True)),
            'net_financial_assets_ticks': sum(net_positions.values()),
        }
        households = []
        for i, name in enumerate(HOUSEHOLDS):
            residuals[f'{name}_cash_ticks'] = closing[i] - (
                opening[i] + wages[i] + dividends[i] + interest[i] - taxes[i] - receipts[i]
            )
            real_change = (Fraction(closing[i] + new_debt[i], MONEY) / price
                           - Fraction(opening[i] + old_debt[i], MONEY) / prior.price)
            cash_flows = wages[i] + dividends[i] + interest[i] - taxes[i] - receipts[i]
            cash_revaluation = Fraction(opening[i], MONEY) * (1 / price - 1 / prior.price)
            residuals[f'{name}_real_wealth'] = real_change - Fraction(cash_flows, MONEY) / price - cash_revaluation
            households.append(HouseholdReport(
                name, hours[i], Fraction(wages[i], MONEY), Fraction(receipts[i], MONEY) / price,
                Fraction(orders[i], MONEY) / price, Fraction(allocations[i], MONEY) / price,
                Fraction(dividends[i], MONEY),
                Fraction(taxes[i], MONEY), Fraction(interest[i], MONEY), opening[i], closing[i],
                old_debt[i], new_debt[i], due[i],
            ))
        require(not any(residuals.values()), 'coupled fiat accounting residual')
        status = 'fiscal_shortfall' if unpaid_tax or unpaid_interest else 'settled' if output else 'no_production'
        self.previous = QuarterReport(
            quarter, z, consumption, output, price, inflation, nominal_rate, real_rate, effort,
            DEBT, Fraction(sum(new_debt), MONEY), Fraction(paid_tax, MONEY), Fraction(paid_interest, MONEY),
            scrappage, wage, tuple(households), opening, closing, unpaid_tax, unpaid_interest,
            accrued, self.interest_remainder, price - quote, residuals, status,
        )
        return self.previous
