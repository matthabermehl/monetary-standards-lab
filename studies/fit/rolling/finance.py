"""Funded debt and asset policy controls for the existing two fiscal issuers."""

from dataclasses import dataclass, replace
from fractions import Fraction

from studies.fit.fiscal import issuers
from studies.fit.public import bonds


@dataclass(frozen=True)
class Rule:
    """One issuer's fixed coupon and liquidity policy.

    Maturities count quarters. Maturity terms apply to newly issued bonds.
    Asset and issue targets are nominal ticks for this auction.
    """
    maturity: int = 20
    asset_purchase: int = 0
    gross_issuance_goal: int = 0

    def __post_init__(self):
        bonds._check_ticks(self.maturity, self.asset_purchase, self.gross_issuance_goal)
        if not self.maturity:
            raise ValueError("maturity must be at least one quarter")


@dataclass(frozen=True)
class Close:
    auction: bonds.Settlement
    operating_paid: int
    asset_purchase: int
    unmet_gross_goal: int

    @property
    def state(self):
        return self.auction.state


@dataclass(frozen=True)
class Pair:
    federal: Close
    provincial: Close

    @property
    def state(self):
        return issuers.State(self.federal.state, self.provincial.state)


def opening(basis, gdp, *, ladders=(20, 20), covered_interest=False):
    """Apply a wider interest bill as a rate sensitivity on unchanged opening face."""
    rates = (basis.federal_coupon, basis.provincial_coupon)
    if covered_interest:
        rates = tuple(value * coverage for value, coverage in zip(rates, covered_interest, strict=True))
    result = []
    for i, term in enumerate(ladders):
        pair = issuers.opening(federal_face=round(gdp * basis.federal_ratio),
                               provincial_face=round(gdp * basis.provincial_ratio),
                               federal_coupon=rates[0], provincial_coupon=rates[1],
                               federal_domestic_bps=9500 - basis.federal_foreign,
                               federal_central_bps=500, provincial_domestic_bps=8000, quarters=term)
        result.append(pair.federal if i == 0 else pair.provincial)
    return issuers.State(*result)


def settle(state, rules, operations_paid, *, federal_revenue, provincial_revenue,
           federal_requested, provincial_requested, domestic_cash, foreign_bid, rate, inflation,
           year, quarter, grant=0, primary=True, foreign_bids=True, rollover_bps=bonds.BASIS):
    """Pay with the existing issuer auction and finite, shared bid cash.

    On a replay, operating allotments above what the economy spent are
    returned to the issuer. Asset purchases are paid after operations and never
    become government consumption or fixed capital. Extra gross issuance, up to
    a funding ceiling, stays in treasury cash.
    """
    claims = (state.federal, state.provincial)
    revenue = (federal_revenue, provincial_revenue + grant)
    requests = (federal_requested + grant, provincial_requested)
    mandatory = (grant, 0)
    bonds._check_ticks(*operations_paid, *requests, *revenue, grant, domestic_cash, foreign_bid, rollover_bps)
    if not grant <= operations_paid[0] <= requests[0] or operations_paid[1] > requests[1]:
        raise ValueError("operating payments exceed requested authority")
    if rollover_bps > bonds.BASIS:
        raise ValueError("invalid share of private holders renewing")
    coupons = issuers.coupons(rate, inflation)
    primary_share = bonds.primary_bps_for(year, quarter) if primary else 0
    hurdle = max(bonds._rate(rate), bonds._rate(inflation, allow_negative=True) + Fraction(5, 1000))
    private_needs, limits, roll, requests_total = [], [], [], []
    for i, (claim, rule) in enumerate(zip(claims, rules, strict=True)):
        interest, matured = issuers._due(claim)
        eligible = rollover_bps if coupons[i] >= hurdle else 0
        roll.append((matured["domestic"] * eligible // bonds.BASIS,
                     matured["foreign"] * eligible // bonds.BASIS if foreign_bids else 0))
        prior_cash = claim.cash + revenue[i] + claim.central_equity
        need = interest + sum(matured.values()) + requests[i] + rule.asset_purchase - prior_cash
        parking = max(0, rule.gross_issuance_goal - max(0, need))
        # A goal of zero must not manufacture a request by consuming idle cash.
        if parking:
            parking += max(0, -need)
        requested = requests[i] + rule.asset_purchase + parking
        requests_total.append(requested)
        total_need = max(0, need + parking)
        limit = total_need * primary_share // bonds.BASIS if i == 0 else 0
        limits.append(limit)
        private_needs.append(max(0, total_need - limit - sum(roll[-1])))
    domestic_split = issuers._split(domestic_cash, *private_needs, cap=False)
    foreign_split = issuers._split(foreign_bid if foreign_bids else 0, *private_needs)

    closed = []
    for i, (claim, rule) in enumerate(zip(claims, rules, strict=True)):
        domestic = bonds.market_bid(domestic_split[i], rate=coupons[i], inflation=inflation,
                                    outside_rate=rate).ticks + roll[i][0]
        foreign = foreign_split[i] + roll[i][1]
        auction = bonds.settle(claim, revenue=revenue[i], requested=requests_total[i],
                               domestic_cash=domestic, foreign_cash=foreign,
                               domestic_bid=bonds.Bid(domestic), foreign_bid=bonds.Bid(foreign),
                               rate=coupons[i], primary_bps=primary_share if i == 0 else 0,
                               primary_limit=limits[i], maturity=rule.maturity, mandatory=mandatory[i],
                               issuer=ISSUER_NAMES[i])
        operating = min(auction.spending, operations_paid[i])
        assets = min(rule.asset_purchase, max(0, auction.spending - requests[i]))
        returned = auction.spending - operating - assets
        ending = replace(auction.state, cash=auction.state.cash + returned)
        if (ending.principal - claim.principal != auction.issued - auction.matured
                or ending.cash - claim.cash != revenue[i] + auction.remittance + auction.issued
                - auction.matured - auction.interest - operating - assets):
            raise ArithmeticError("fiscal cash and bond identities failed")
        closed.append(Close(replace(auction, state=ending, spending=operating + assets,
                                    unfunded=requests[i] + rule.asset_purchase - operating - assets),
                            operating, assets, max(0, rule.gross_issuance_goal - auction.issued)))
    return Pair(*closed)


ISSUER_NAMES = ("federal", "provincial")
