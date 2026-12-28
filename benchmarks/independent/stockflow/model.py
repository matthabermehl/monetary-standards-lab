"""Exact stock-flow equations for a small, imposed credit experiment."""
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import zip_longest


@dataclass(frozen=True)
class Opening:
    a_reserves: int = 32
    b_reserves: int = 30
    old_loan: int = 80
    saver_deposit: int = 100
    borrower_b_deposit: int = 20
    a_equity: int = 12
    b_equity: int = 10
    reserve_floor: Fraction = Fraction(1, 5)
    capital_floor: Fraction = Fraction(1, 10)
    facility_collateral: int = 8
    facility_haircut: Fraction = Fraction(1, 2)


@dataclass(frozen=True)
class Event:
    quarter: int
    event: str
    kind: str
    ticks: int = 0
    interest: int = 0
    renovation_units: int = 0


@dataclass(frozen=True)
class Case:
    opening: Opening
    prices: tuple[Fraction, ...]  # Nominal settlement ticks per reference basket.
    events: tuple[Event, ...]


def scenario(*, default=True, external_credit=True):
    """The common inputs, including the alternative no-discharge and local loan tapes."""
    return Case(Opening(), tuple(map(Fraction, (2, 2, 2, Fraction(5, 2), 3))), (
        Event(1, 'mortgage', 'originate', 10),
        Event(1, 'renovation', 'purchase', 10, renovation_units=5),
        Event(1, 'more_credit', 'external_credit' if external_credit else 'internal_credit', 3),
        Event(2, 'facility_open', 'facility_open'),
        Event(2, 'facility_draw', 'facility_draw', 4),
        Event(2, 'partial_payment', 'mortgage_payment', 3, interest=2),
        Event(3, 'mortgage_close', 'discharge' if default else 'mortgage_payment', 7),
        Event(4, 'facility_repay', 'facility_repay', 4, interest=1),
        Event(4, 'facility_close', 'facility_close'),
    ))


@dataclass(frozen=True)
class State:
    a_reserves: int
    b_reserves: int
    borrower_b_deposit: int
    a_equity: int
    b_equity: int
    borrower_a_deposit: int = 0
    seller_deposit: int = 0
    mortgage: int = 0
    other_loan: int = 0
    interbank: int = 0
    facility_open: bool = False


@dataclass(frozen=True)
class Flows:
    new_credit: int = 0
    renovation_spending: int = 0
    renovation_units: int = 0
    mortgage_principal: int = 0
    mortgage_interest: int = 0
    charge_off: int = 0
    interbank_advance: int = 0
    interbank_principal: int = 0
    interbank_interest: int = 0


@dataclass(frozen=True)
class FinancialRow:
    quarter: int
    event: str
    outcome: str
    stocks: dict[str, int | str | None]


@dataclass(frozen=True)
class BenchmarkRow(FinancialRow):
    price: Fraction
    flows: Flows

    @property
    def household_credit(self):
        return self.stocks['a_loans']

    @property
    def real_household_credit(self):
        return Fraction(self.household_credit) / self.price


class Unfunded(ValueError):
    """The credit proposal was refused before producing any flows."""


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def snapshot(opening, state):
    s = state
    face = opening.old_loan + s.mortgage + s.other_loan
    a_deposits = opening.saver_deposit + s.borrower_a_deposit
    b_deposits = s.borrower_b_deposit + s.seller_deposit
    base = opening.a_reserves + opening.b_reserves
    require(min(s.a_reserves, s.b_reserves, s.borrower_a_deposit, s.borrower_b_deposit,
                s.seller_deposit, s.mortgage, s.other_loan, s.interbank) >= 0,
            'negative reserve, deposit or credit stock')
    require(s.a_reserves + s.b_reserves == base, 'reserve settlement mismatch')
    require(s.a_reserves + face == a_deposits + s.interbank + s.a_equity,
            'bank A balance sheet mismatch')
    require(s.b_reserves + s.interbank == b_deposits + s.b_equity,
            'bank B balance sheet mismatch')
    return {
        'a_reserves': s.a_reserves, 'a_loans': face, 'a_deposits': a_deposits,
        'a_other_liabilities': s.interbank, 'a_equity': s.a_equity,
        'b_reserves': s.b_reserves, 'b_loans': s.interbank, 'b_deposits': b_deposits,
        'b_other_liabilities': 0, 'b_equity': s.b_equity,
        'issuer_reserves_due': base, 'issuer_equity': -base, 'settlement_stock': base,
        'borrower_a_deposit': s.borrower_a_deposit, 'borrower_b_deposit': s.borrower_b_deposit,
        'borrower_debts': s.mortgage + s.other_loan,
        'borrower_net_worth': s.borrower_a_deposit + s.borrower_b_deposit - s.mortgage - s.other_loan,
        'seller_deposit': s.seller_deposit, 'saver_deposit': opening.saver_deposit,
        'saver_debt': opening.old_loan, 'mortgage': s.mortgage, 'other_loan': s.other_loan,
        'home_lien': 'mortgage' if s.mortgage else None,
        'equipment_lien': 'interbank' if s.facility_open else None,
    }


def check_lending(opening, *, reserves, deposits, equity, loans):
    if reserves < opening.reserve_floor * deposits:
        raise Unfunded('reserve_floor')
    if equity < opening.capital_floor * loans:
        raise Unfunded('capital_floor')


def advance(opening, s, event, price):
    """Roll forward stocks using stock/flow equations, with no journal dependency."""
    ticks, coupon = event.ticks, event.interest
    match event.kind:
        case 'originate' | 'internal_credit' | 'external_credit':
            external = event.kind == 'external_credit'
            mortgage = event.kind == 'originate'
            local = 0 if external else ticks
            settlement = ticks if external else 0
            require(not mortgage or not s.mortgage, 'existing mortgage')
            check_lending(opening, reserves=s.a_reserves - settlement,
                          deposits=opening.saver_deposit + s.borrower_a_deposit + local,
                          equity=s.a_equity, loans=opening.old_loan + s.mortgage + s.other_loan + ticks)
            return replace(s, a_reserves=s.a_reserves - settlement, b_reserves=s.b_reserves + settlement,
                           mortgage=s.mortgage + (ticks if mortgage else 0),
                           other_loan=s.other_loan + (0 if mortgage else ticks),
                           borrower_a_deposit=s.borrower_a_deposit + local,
                           seller_deposit=s.seller_deposit + settlement), Flows(new_credit=ticks)
        case 'purchase':
            require(event.renovation_units * price == ticks, 'invoice quantity times price must equal ticks')
            require(s.borrower_a_deposit >= ticks and s.a_reserves >= ticks, 'unfunded purchase')
            return replace(s, a_reserves=s.a_reserves - ticks, b_reserves=s.b_reserves + ticks,
                           borrower_a_deposit=s.borrower_a_deposit - ticks,
                           seller_deposit=s.seller_deposit + ticks), Flows(
                               renovation_spending=ticks, renovation_units=event.renovation_units)
        case 'mortgage_payment':
            payment = ticks + coupon
            require(0 < s.mortgage and 0 < payment and ticks <= s.mortgage, 'invalid mortgage payment')
            require(min(s.borrower_b_deposit, s.b_reserves) >= payment, 'unfunded mortgage payment')
            return replace(s, a_reserves=s.a_reserves + payment, b_reserves=s.b_reserves - payment,
                           borrower_b_deposit=s.borrower_b_deposit - payment, mortgage=s.mortgage - ticks,
                           a_equity=s.a_equity + coupon), Flows(mortgage_principal=ticks, mortgage_interest=coupon)
        case 'discharge':
            require(ticks == s.mortgage > 0, 'discharge must settle the remaining face')
            return replace(s, mortgage=0, a_equity=s.a_equity - ticks), Flows(charge_off=ticks)
        case 'facility_open':
            require(not s.facility_open, 'facility already open')
            return replace(s, facility_open=True), Flows()
        case 'facility_draw':
            limit = opening.facility_collateral * (1 - opening.facility_haircut)
            require(s.facility_open and s.interbank + ticks <= limit, 'invalid facility draw')
            check_lending(opening, reserves=s.b_reserves - ticks, deposits=s.borrower_b_deposit + s.seller_deposit,
                          equity=s.b_equity, loans=s.interbank + ticks)
            return replace(s, a_reserves=s.a_reserves + ticks, b_reserves=s.b_reserves - ticks,
                           interbank=s.interbank + ticks), Flows(interbank_advance=ticks)
        case 'facility_repay':
            payment = ticks + coupon
            require(s.facility_open and 0 < s.interbank and ticks <= s.interbank
                    and 0 < payment <= s.a_reserves, 'invalid facility repayment')
            return replace(s, a_reserves=s.a_reserves - payment, b_reserves=s.b_reserves + payment,
                           interbank=s.interbank - ticks, a_equity=s.a_equity - coupon,
                           b_equity=s.b_equity + coupon), Flows(interbank_principal=ticks, interbank_interest=coupon)
        case 'facility_close':
            require(s.facility_open and s.interbank == 0, 'facility has not been repaid')
            return replace(s, facility_open=False), Flows()
        case _:
            raise ValueError(f'unknown event kind: {event.kind}')


def replay(case):
    o = case.opening
    state = State(o.a_reserves, o.b_reserves, o.borrower_b_deposit, o.a_equity, o.b_equity)
    require(case.prices and all(type(p) is Fraction and p > 0 for p in case.prices), 'invalid price tape')
    rows = [BenchmarkRow(0, 'opening', 'settled', snapshot(o, state), case.prices[0], Flows())]
    seen = {'opening'}
    for event in case.events:
        require(event.event not in seen, 'duplicate event')
        seen.add(event.event)
        require(type(event.quarter) is int and max(1, rows[-1].quarter) <= event.quarter < len(case.prices),
                'invalid event quarter')
        require(all(type(t) is int and t >= 0 for t in (event.ticks, event.interest, event.renovation_units)),
                'flows require nonnegative integer ticks and quantities')
        require(event.kind in {'mortgage_payment', 'facility_repay'} or event.interest == 0,
                'interest is allowed only with a payment')
        require(event.kind == 'purchase' or event.renovation_units == 0, 'quantity requires an invoice')
        require(event.kind not in {'facility_open', 'facility_close'} or event.ticks == 0,
                'opening or closing a facility has no settlement')
        require(event.kind not in {'originate', 'external_credit', 'internal_credit', 'facility_draw', 'purchase'}
                or event.ticks > 0, 'an advance or invoice needs positive ticks')
        price = case.prices[event.quarter]
        try:
            state, flows = advance(o, state, event, price)
        except Unfunded as refusal:
            outcome, flows = str(refusal), Flows()
        else:
            outcome = 'settled'
        rows.append(BenchmarkRow(event.quarter, event.event, outcome, snapshot(o, state), price, flows))
    return tuple(rows)


def compare(independent, production):
    """Report the first event or financial stock at which the two traces diverge."""
    for index, (expected, actual) in enumerate(zip_longest(independent, production)):
        key = lambda row: (row.quarter, row.event, row.outcome) if row else None
        if key(expected) != key(actual):
            raise ValueError(f'row {index}: expected {key(expected)}, observed {key(actual)}')
        for field in sorted(expected.stocks.keys() | actual.stocks.keys()):
            if field not in expected.stocks or field not in actual.stocks:
                raise ValueError(f'Q{expected.quarter} {expected.event}: missing {field}')
            if expected.stocks[field] != actual.stocks[field]:
                raise ValueError(f'Q{expected.quarter} {expected.event}: {field} expected '
                                 f'{expected.stocks[field]}, observed {actual.stocks[field]}')
