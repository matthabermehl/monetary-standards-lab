"""Disjoint public budgets. Prices, claims and taxes settle in integer ticks."""
from dataclasses import dataclass, replace
from fractions import Fraction

from studies.fit.network.allocation import split
from studies.fit.public import services
from . import issuers

BPS = 10_000
OPEN = "1997-Q1"


@dataclass(frozen=True, slots=True)
class Basis:
    federal_ratio: Fraction
    provincial_ratio: Fraction
    federal_coupon: Fraction
    provincial_coupon: Fraction
    grant_ratio: Fraction
    federal_income: int
    federal_indirect: int
    federal_pension: int
    federal_capital: int
    federal_foreign: int


def anchors(panel, government):
    """Ratios at the close of 1997Q1. SAAR flows already divided by four."""
    def get(name):
        return Fraction(panel[name][OPEN])

    def gov(name):
        return Fraction(government[name][OPEN])

    def share(name):
        x = get("federal_"+name)
        return round(BPS*x/(x+get("provincial_"+name)))

    def coupon(level):
        return 4*get(level+"_interest")/get(level+"_total_liabilities_book")

    y = gov("gdp_nominal")
    return Basis(get("federal_bonds_book")/y, get("provincial_bonds_book")/y,
                 coupon("federal"), coupon("provincial"),
                 get("federal_provincial_grants_paid")/y,
                 share("income_taxes"), share("production_taxes"),
                 round(BPS*gov("government_oas")/sum(gov("government_"+k) for k in ("oas", "cpp", "qpp"))),
                 round(BPS*get("federal_fixed_capital")/gov("government_investment_nominal")),
                 round(BPS*91_300_000_000/get("federal_bonds_book")))


def rules(prior, basis):
    first, *others = prior.sectors
    shares = split(BPS-basis.federal_capital, tuple(x.capital_bps for x in others))
    sectors = (replace(first, capital_bps=basis.federal_capital),
               *(replace(x, capital_bps=n) for x, n in zip(others, shares, strict=True)))
    return replace(prior, sectors=sectors)


def opening(basis, gdp, inherited=True):
    if not inherited:
        return issuers.State()
    return issuers.opening(federal_face=round(gdp*basis.federal_ratio),
                           provincial_face=round(gdp*basis.provincial_ratio),
                           federal_coupon=basis.federal_coupon, provincial_coupon=basis.provincial_coupon,
                           federal_domestic_bps=BPS-500-basis.federal_foreign, federal_central_bps=500,
                           provincial_domestic_bps=8000)


@dataclass(frozen=True, slots=True)
class Allocation:
    federal: services.Plan
    provincial: services.Plan
    grant: int
    levy: int


def allocate(plan, basis, opening_gdp, levy):
    """Withholding is netted within each payroll, before the cash auction."""
    if tuple(x.name for x in plan.sectors) != ("federal", "provincial", "education", "municipal"):
        raise ValueError("unexpected issuer mapping")
    grant = round(opening_gdp*basis.grant_ratio*plan.population*plan.price /
                  (services.POPULATION_UNIT*plan.prior.basis.price))
    t = plan.transfers
    fed_pension = t.pension_ticks*basis.federal_pension//BPS
    payments = (replace(t, pension_ticks=fed_pension),
                services.Transfers(0, t.pension_ticks-fed_pension, 0))
    groups = (slice(0, 1), slice(1, None))
    lots = split(plan.planned_goods_lots, tuple(
        sum(x.procurement_lots+x.capital_due_lots for x in plan.sectors[s]) for s in groups))
    wages = plan.business_tax_ticks*basis.federal_income//BPS + levy*basis.federal_indirect//BPS
    dividends = plan.nonlabour_tax_ticks*basis.federal_income//BPS
    plans = []
    for i, s in enumerate(groups):
        previous = plan.prior
        state = replace(previous, sectors=previous.sectors[s],
                        basis=replace(previous.basis, sectors=previous.basis.sectors[s]))
        plans.append(replace(plan, prior=state, sectors=plan.sectors[s], transfers=payments[i],
                             business_tax_ticks=plan.business_tax_ticks+levy-wages if i else wages,
                             nonlabour_tax_ticks=plan.nonlabour_tax_ticks-dividends if i else dividends,
                             planned_goods_lots=lots[i]))
    if (sum(x.spending_ticks for x in plans) != plan.spending_ticks
            or sum(x.tax_ticks for x in plans) != plan.tax_ticks+levy):
        raise ArithmeticError("budget partition does not reconcile")
    return Allocation(*plans, grant, levy)


def close(plan, allocation, issue, *, joint):
    """Pay from each envelope. Return unused cash to its issuer."""
    paid, end = [], []
    for sub, auction, grant in ((allocation.federal, issue.federal, allocation.grant),
                                (allocation.provincial, issue.provincial, 0)):
        authorized = auction.spending-grant
        result = services.close(sub.prior, sub, authorized_budget=authorized,
                                available_goods_lots=sub.planned_goods_lots, joint_appropriation=joint)
        refund = authorized-result.spending_ticks
        if refund < 0:
            raise ArithmeticError("issuer overspent appropriation")
        end.append(replace(auction.state, cash=auction.state.cash+refund))
        paid.append(result)
    fed, regional = paid
    transfers = replace(fed.state.transfers, pension_ticks=fed.state.transfers.pension_ticks
                       + regional.state.transfers.pension_ticks)
    result = services.snapshot(services.State(plan.prior.period+1, plan.prior.basis, plan.population,
                               plan.price, plan.wage, fed.sectors+regional.sectors, transfers,
                               fed.unpaid_transfer_ticks+regional.unpaid_transfer_ticks))
    if result.spending_ticks != fed.spending_ticks+regional.spending_ticks:
        raise ArithmeticError("consolidated spending differs from issuer books")
    return result, issuers.State(*end), tuple(paid)
