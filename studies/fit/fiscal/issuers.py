"""Two exact nominal-tick treasuries sharing funded private auction cash.

Maturing owners can exchange eligible principal, with the two cash legs netted.
Coupons never supply a bid before settlement. No residual buyer is installed.
"""
from dataclasses import dataclass, fields
from fractions import Fraction

from studies.fit.public import bonds

BASIS = bonds.BASIS


@dataclass(frozen=True, slots=True)
class State:
    federal: bonds.State = bonds.State()
    provincial: bonds.State = bonds.State()

    def __post_init__(self):
        if not isinstance(self.federal, bonds.State) or not isinstance(self.provincial, bonds.State):
            raise ValueError('expected two bond states')
        if self.federal.quarter != self.provincial.quarter:
            raise ValueError('treasuries must close on the same quarter')
        if self.provincial.central_principal or self.provincial.central_equity:
            raise ValueError('provincial treasury cannot have central holdings or equity')

    @property
    def principal(self):
        return self.federal.principal + self.provincial.principal

    @property
    def central_principal(self):
        return self.federal.central_principal

    @property
    def central_equity(self):
        return self.federal.central_equity

    @property
    def reserve_counterpart(self):
        """Net reserves attributable to bond assets less retained coupon equity."""
        return self.central_principal - self.central_equity

    @property
    def cash(self):
        return self.federal.cash + self.provincial.cash

    @property
    def bonds(self):
        return self.federal.bonds + self.provincial.bonds

    @property
    def quarter(self):
        return self.federal.quarter


@dataclass(frozen=True, slots=True)
class Settlement(bonds.Settlement):
    federal: bonds.Settlement
    provincial: bonds.Settlement
    grant: int = 0


def coupons(rate, inflation, provincial_spread=.005):
    """Offered annual nominal coupons from the current policy and price outlook."""
    policy = bonds._rate(rate)
    expected = bonds._rate(inflation, allow_negative=True)
    spread = bonds._rate(provincial_spread)
    federal = max(policy + Fraction(5, 1000), expected + Fraction(1, 100), 0)
    return federal, federal + spread


def opening(*, federal_face, provincial_face, federal_coupon, provincial_coupon,
            federal_domestic_bps=6000, federal_central_bps=1000,
            provincial_domestic_bps=7000, quarters=20):
    """Spread each named opening holder stock across maturities 1..quarters.

    Rounding is per holder, with earlier maturities receiving residual ticks.
    Provincial non-domestic securities belong to foreign holders, never BoC.
    """
    bonds._check_ticks(federal_face, provincial_face, federal_domestic_bps,
                       federal_central_bps, provincial_domestic_bps, quarters)
    if not quarters or federal_domestic_bps + federal_central_bps > BASIS or provincial_domestic_bps > BASIS:
        raise ValueError('invalid opening holder shares or ladder')

    def ladder(face, coupon, domestic_bps, central_bps):
        rate = bonds._rate(coupon)
        domestic = face * domestic_bps // BASIS
        central = face * central_bps // BASIS
        holdings = (domestic, face-domestic-central, central)
        claims = []
        for holder, stock in zip(bonds.HOLDERS, holdings):
            each, extra = divmod(stock, quarters)
            for maturity in range(1, quarters+1):
                amount = each + (maturity <= extra)
                if amount:
                    claims.append(bonds.Bond(holder, amount, rate, maturity))
        return bonds.State(bonds=tuple(claims))

    return State(ladder(federal_face, federal_coupon, federal_domestic_bps, federal_central_bps),
                 ladder(provincial_face, provincial_coupon, provincial_domestic_bps, 0))


def _due(state):
    interest = 0
    matured = dict.fromkeys(bonds.HOLDERS, 0)
    for bond in state.bonds:
        # Exact floor without constructing a second chain of temporary fractions.
        numerator = bond.principal * bond.rate.numerator
        denominator = 4 * bond.rate.denominator
        remainder = bond.coupon_remainder
        interest += (numerator * remainder.denominator + remainder.numerator * denominator) // (denominator * remainder.denominator)
        if bond.maturity == state.quarter + 1:
            matured[bond.holder] += bond.principal
    return interest, matured


def _split(amount, federal_need, provincial_need, *, cap=True):
    total = federal_need + provincial_need
    if not total:
        return 0, 0
    if cap:
        amount = min(amount, total)
    federal = (2*amount*federal_need + total)//(2*total)
    return federal, amount-federal


def settle(state, *, federal_revenue, provincial_revenue, federal_requested,
           provincial_requested, domestic_cash, foreign_bid, rate, inflation,
           year, quarter, federal_mandatory=0, provincial_mandatory=0, grant=0,
           primary=True, foreign_bids=True, rollover_bps=BASIS,
           provincial_spread=.005, primary_limit=None, maturity=20):
    """Close federal then provincial claims using independently reserved bid cash.

    Revenue is already collected. Requests exclude the federal grant, which is
    added to mandatory federal spending and provincial receipts. Foreign bid is
    one common cash ceiling, excluding voluntary exchanges of maturing claims.
    """
    bonds._check_ticks(federal_revenue, provincial_revenue, federal_requested,
        provincial_requested, domestic_cash, foreign_bid, federal_mandatory,
        provincial_mandatory, grant, rollover_bps, maturity)
    if rollover_bps > BASIS or not maturity:
        raise ValueError('invalid rollover fraction or maturity')
    if federal_requested < federal_mandatory or provincial_requested < provincial_mandatory:
        raise ValueError('mandatory spending must be included in requested spending')
    if type(primary) is not bool or type(foreign_bids) is not bool:
        raise ValueError('auction switches must be boolean')
    if primary_limit is not None:
        bonds._check_ticks(primary_limit)
    offered = coupons(rate, inflation, provincial_spread)
    bps = bonds.primary_bps_for(year, quarter) if primary else 0
    revenue = (federal_revenue, provincial_revenue + grant)
    requested = (federal_requested + grant, provincial_requested)
    mandatory = (federal_mandatory + grant, provincial_mandatory)
    treasuries = (state.federal, state.provincial)
    due = tuple(_due(t) for t in treasuries)
    roll = []
    needs = []
    limits = []
    hurdle = max(bonds._rate(rate), bonds._rate(inflation, allow_negative=True)+Fraction(5,1000))
    for index, (treasury, (interest, matured), coupon) in enumerate(zip(treasuries, due, offered)):
        # Existing owners renew at the same observable hurdle as new savers;
        # conditional on eligibility, rollover_bps is their participation choice.
        willing = rollover_bps if coupon >= hurdle else 0
        d = matured['domestic'] * willing // BASIS
        f = matured['foreign'] * willing // BASIS if foreign_bids else 0
        roll.append((d, f))
        need = max(0, interest + sum(matured.values()) + requested[index]
                   - treasury.cash - revenue[index] - treasury.central_equity)
        cap = (need*bps//BASIS) if index == 0 else 0
        if primary_limit is not None:
            cap = min(cap, primary_limit)
        limits.append(cap)
        needs.append(max(0, need-cap-d-f))

    domestic_cash_split = _split(domestic_cash, *needs, cap=False)
    foreign_cash_split = _split(foreign_bid if foreign_bids else 0, *needs)
    results = []
    for index, treasury in enumerate(treasuries):
        new_domestic = bonds.market_bid(domestic_cash_split[index], rate=offered[index],
            inflation=inflation, outside_rate=rate).ticks
        d, f = roll[index]
        results.append(bonds.settle(treasury, revenue=revenue[index],
            requested=requested[index], mandatory=mandatory[index],
            domestic_cash=d+new_domestic, foreign_cash=f+foreign_cash_split[index],
            domestic_bid=bonds.Bid(d+new_domestic),
            foreign_bid=bonds.Bid(f+foreign_cash_split[index]), rate=offered[index],
            primary_bps=bps if index == 0 else 0, primary_limit=limits[index],
            maturity=maturity, issuer=("federal", "provincial")[index]))
    federal, provincial = results
    totals = {field.name: getattr(federal, field.name) + getattr(provincial, field.name)
              for field in fields(bonds.Settlement) if field.name != 'state'}
    totals['spending'] -= grant
    totals['revenue'] -= grant
    return Settlement(state=State(federal.state, provincial.state), **totals,
                      federal=federal, provincial=provincial, grant=grant)
