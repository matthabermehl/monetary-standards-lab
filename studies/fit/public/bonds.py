"""Federal fiscal cash, fixed-coupon debt and auction settlement in nominal ticks."""

from dataclasses import dataclass, replace
from fractions import Fraction

from studies.fit.growing.credit import FundingError

BASIS = 10_000
HOLDERS = ("domestic", "foreign", "central")


def _check_ticks(*amounts: int) -> None:
    if any(type(amount) is not int or amount < 0 for amount in amounts):
        raise ValueError("expected nonnegative integer ticks")


def _rate(value: float | Fraction, *, allow_negative: bool = False) -> Fraction:
    if type(value) not in (int, float, Fraction):
        raise ValueError("expected a finite annual rate")
    rate = Fraction(str(value))
    if not allow_negative and rate < 0:
        raise ValueError("expected a nonnegative annual rate")
    return rate


@dataclass(frozen=True, slots=True)
class Bid:
    ticks: int
    minimum_rate: float | Fraction = 0

    def __post_init__(self) -> None:
        _check_ticks(self.ticks)
        object.__setattr__(self, "minimum_rate", _rate(self.minimum_rate))


@dataclass(frozen=True, slots=True)
class Bond:
    holder: str
    principal: int
    rate: float | Fraction
    maturity: int
    coupon_remainder: Fraction = Fraction(0)

    def __post_init__(self) -> None:
        _check_ticks(self.principal, self.maturity)
        if self.holder not in HOLDERS or not self.principal or not self.maturity:
            raise ValueError("invalid bond holder, principal or maturity")
        if not isinstance(self.coupon_remainder, Fraction) or not 0 <= self.coupon_remainder < 1:
            raise ValueError("coupon remainder must be a fraction of a tick")
        object.__setattr__(self, "rate", _rate(self.rate))


@dataclass(frozen=True, slots=True)
class State:
    """Closing fiscal cash, outstanding federal claims and retained central coupons."""

    cash: int = 0
    quarter: int = 0
    bonds: tuple[Bond, ...] = ()
    central_equity: int = 0

    def __post_init__(self) -> None:
        _check_ticks(self.cash, self.quarter, self.central_equity)
        if not isinstance(self.bonds, tuple) or any(
            not isinstance(bond, Bond) or bond.maturity <= self.quarter for bond in self.bonds
        ):
            raise ValueError("expected outstanding bonds maturing after the closing quarter")

    @property
    def principal(self) -> int:
        return sum(bond.principal for bond in self.bonds)

    @property
    def central_principal(self) -> int:
        return sum(bond.principal for bond in self.bonds if bond.holder == "central")


@dataclass(frozen=True, slots=True)
class Settlement:
    state: State
    spending: int
    unfunded: int
    domestic_delta: int
    foreign_delta: int
    reserve_delta: int
    issued_domestic: int
    issued_foreign: int
    issued_central: int
    matured_domestic: int
    matured_foreign: int
    matured_central: int
    interest_domestic: int
    interest_foreign: int
    interest_central: int
    remittance: int
    revenue: int

    @property
    def issued(self) -> int:
        return self.issued_domestic + self.issued_foreign + self.issued_central

    @property
    def matured(self) -> int:
        return self.matured_domestic + self.matured_foreign + self.matured_central

    @property
    def interest(self) -> int:
        return self.interest_domestic + self.interest_foreign + self.interest_central

    @property
    def debt_service(self) -> int:
        return self.matured + self.interest

    @property
    def financed_deficit(self) -> int:
        return max(0, self.spending + self.interest - self.revenue - self.remittance)


def primary_bps_for(year: int, quarter: int) -> int:
    """Illustrative federal nominal-bond purchase cap for 1997Q1 through 2019Q3."""
    if (type(year) is not int or type(quarter) is not int or not 1 <= quarter <= 4
            or not (1997, 1) <= (year, quarter) <= (2019, 3)):
        raise ValueError("quarter outside the study's routine-purchase schedule")
    for effective, bps in (
        ((2017, 4), 1300),
        ((2017, 1), 1400),
        ((2015, 4), 1500),
        ((2011, 4), 2000),
        ((2010, 4), 1500),
        ((2009, 3), 500),
    ):
        if (year, quarter) >= effective:
            return bps
    return 1000


def market_bid(liquid: int, *, rate: float, inflation: float, outside_rate: float,
               real_hurdle: float = .005, max_bps: int = 1000,
               full_spread: float = .02) -> Bid:
    """Convert named liquid savings and an ex-ante rate outlook into a voluntary bid."""
    _check_ticks(liquid, max_bps)
    hurdle = max(_rate(outside_rate), _rate(inflation, allow_negative=True) + _rate(real_hurdle))
    spread = _rate(full_spread)
    if max_bps > BASIS or spread <= 0:
        raise ValueError("invalid market bid participation or yield spread")
    participation = min(1, max(0, (_rate(rate) - hurdle) / spread))
    return Bid(int(Fraction(liquid * max_bps, BASIS) * participation), hurdle)


def _funded_bid(bid: Bid | None, cash: int, rate: Fraction) -> int:
    return min(cash, bid.ticks) if bid is not None and rate >= bid.minimum_rate else 0


def settle(state: State, *, revenue: int, requested: int, domestic_cash: int,
           foreign_cash: int, rate: float | Fraction, mandatory: int = 0,
           domestic_bid: Bid | None = None, foreign_bid: Bid | None = None,
           primary_bps: int = 0, primary_limit: int = 0, maturity: int = 20,
           remittance_bps: int = BASIS, issuer: str = "federal") -> Settlement:
    """Issue federal debt, service due claims, then allocate the financed spending limit.

    Cash ceilings are unlocked CAD deposits after revenue collection and before
    this quarter's fiscal receipts. Mandatory spending is part of requested.
    """
    _check_ticks(revenue, requested, domestic_cash, foreign_cash, mandatory,
                 primary_bps, primary_limit, maturity, remittance_bps)
    annual_rate = _rate(rate)
    if requested < mandatory or not maturity or primary_bps >= BASIS or remittance_bps > BASIS:
        raise ValueError("invalid public spending or bond auction controls")

    quarter = state.quarter + 1
    outstanding = []
    interest = dict.fromkeys(HOLDERS, 0)
    matured = dict.fromkeys(HOLDERS, 0)
    for bond in state.bonds:
        exact = bond.principal * bond.rate / 4 + bond.coupon_remainder
        coupon = int(exact)
        interest[bond.holder] += coupon
        if bond.maturity == quarter:
            matured[bond.holder] += bond.principal
        else:
            outstanding.append(replace(bond, coupon_remainder=exact - coupon))

    service = sum(interest.values()) + sum(matured.values())
    remittance = state.central_equity * remittance_bps // BASIS
    cash_before_auction = state.cash + revenue + remittance
    domestic = _funded_bid(domestic_bid, domestic_cash, annual_rate)
    foreign = _funded_bid(foreign_bid, foreign_cash, annual_rate)
    market = domestic + foreign

    # Central allotment cannot exceed its fraction of all successful bids.
    # Given market volume M, C <= (M+C)*share implies C <= M*share/(1-share).
    central_capacity = min(primary_limit, market * primary_bps // (BASIS - primary_bps))
    need = max(0, service + requested - cash_before_auction)
    issue = min(need, market + central_capacity)
    central = min(primary_limit, issue * primary_bps // BASIS)
    private = issue - central
    # Pro rata at the common coupon. Domestic takes an exact half-tick tie.
    issued_domestic = (2 * private * domestic + market) // (2 * market) if market else 0
    issued_foreign = private - issued_domestic

    available = cash_before_auction + issue
    if available < service:
        raise FundingError(f"{issuer} debt service cannot be settled from auction and cash")
    if available < service + mandatory:
        raise FundingError(f"{issuer} mandatory spending cannot be settled after debt service")
    spending = min(requested, available - service)

    for holder, principal in zip(HOLDERS, (issued_domestic, issued_foreign, central), strict=True):
        if principal:
            outstanding.append(Bond(holder, principal, annual_rate, quarter + maturity))
    ending = State(available - service - spending, quarter, tuple(outstanding),
                   state.central_equity - remittance + interest["central"])
    return Settlement(
        state=ending, spending=spending, unfunded=requested - spending,
        domestic_delta=matured["domestic"] + interest["domestic"] - issued_domestic,
        foreign_delta=matured["foreign"] + interest["foreign"] - issued_foreign,
        reserve_delta=central - matured["central"] - interest["central"] + remittance,
        issued_domestic=issued_domestic, issued_foreign=issued_foreign, issued_central=central,
        matured_domestic=matured["domestic"], matured_foreign=matured["foreign"],
        matured_central=matured["central"], interest_domestic=interest["domestic"],
        interest_foreign=interest["foreign"], interest_central=interest["central"],
        remittance=remittance, revenue=revenue,
    )
