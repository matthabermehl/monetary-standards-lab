"""Dated inputs and outputs for the synthetic venture pipeline."""
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.pool import Entry
from lab.state import Unit

from .finance import Claim, Equity, Waterfall, account, exact, require, whole


RESEARCH = ("skilled_hours", "materials", "equipment")


@dataclass(frozen=True, slots=True)
class Milestone:
    quarters: int
    capital_ticks: int
    inputs: tuple[tuple[str, int], ...]
    probability: Fraction

    def __post_init__(self):
        require(whole(self.quarters, 1) and whole(self.capital_ticks) and exact(self.probability)
                and 0 <= self.probability <= 1, "invalid milestone duration, capital or probability")
        require(type(self.inputs) is tuple and bool(self.inputs) and all(
            type(pair) is tuple and len(pair) == 2 and pair[0] in RESEARCH and whole(pair[1], 1)
            for pair in self.inputs),
            "milestone needs positive research resource quantities")
        require(len(dict(self.inputs)) == len(self.inputs), "duplicate milestone input")


@dataclass(frozen=True, slots=True)
class Technology:
    baseline_service_per_lot: int
    service_per_lot: int
    diffusion_lag: int

    def __post_init__(self):
        require(whole(self.baseline_service_per_lot, 1) and whole(self.service_per_lot, 1)
                and whole(self.diffusion_lag, 1), "invalid service technology")


@dataclass(frozen=True, slots=True)
class Proposal:
    project_id: int
    founder: str
    cash_account: str
    opens: int
    deadline: int
    milestones: tuple[Milestone, ...]
    technology: Technology
    minimum_founder_share: Fraction = Fraction(0)
    founder_discount: Fraction = Fraction(0)
    outside_ticks: int = 0

    def __post_init__(self):
        require(whole(self.project_id, 1) and account(self.founder) and account(self.cash_account)
                and self.founder != self.cash_account, "invalid named proposal accounts")
        require(whole(self.opens) and whole(self.deadline) and self.deadline >= self.opens,
                "invalid proposal dates")
        require(type(self.milestones) is tuple and bool(self.milestones)
                and all(isinstance(row, Milestone) for row in self.milestones)
                and isinstance(self.technology, Technology), "missing milestones or technology")
        require(exact(self.minimum_founder_share) and 0 <= self.minimum_founder_share <= 1
                and exact(self.founder_discount) and self.founder_discount >= 0
                and whole(self.outside_ticks), "invalid founder constraints")


@dataclass(frozen=True, slots=True)
class Forecast:
    project_id: int
    milestone: int
    known_at: int
    exit_at: int
    cases: tuple[tuple[Fraction, int], ...]

    def __post_init__(self):
        require(whole(self.project_id, 1) and whole(self.milestone) and whole(self.known_at)
                and whole(self.exit_at) and self.exit_at > self.known_at, "invalid forecast dates")
        require(type(self.cases) is tuple and bool(self.cases) and all(
            type(pair) is tuple and len(pair) == 2 and exact(pair[0]) and pair[0] > 0 and whole(pair[1])
            for pair in self.cases),
            "forecast requires positive exact weights and integer exit cash")


@dataclass(frozen=True, slots=True)
class Offer:
    offer_id: int
    project_id: int
    milestone: int
    opens: int
    expires: int
    payer: str
    kind: str
    ticks: int
    share: Fraction | None = None
    term_quarters: int | None = None
    quarterly_rate: Fraction = Fraction(0)
    discount: Fraction = Fraction(0)
    premium_ticks: int = 0

    def __post_init__(self):
        require(whole(self.offer_id, 1) and whole(self.project_id, 1) and whole(self.milestone)
                and whole(self.opens) and whole(self.expires) and self.expires >= self.opens
                and account(self.payer) and whole(self.ticks, 1), "invalid funding offer")
        require(self.kind in ("founder", "loan", "common", "preferred"), "unknown funding type")
        require((type(self.share) is Fraction and 0 < self.share < 1) if self.kind in ("common", "preferred")
                else self.share is None, "invalid post-money stake")
        require(whole(self.term_quarters, 1) if self.kind == "loan" else self.term_quarters is None,
                "invalid loan term")
        require(exact(self.quarterly_rate) and self.quarterly_rate >= 0
                and (self.kind == "loan" or self.quarterly_rate == 0)
                and exact(self.discount) and self.discount >= 0 and whole(self.premium_ticks),
                "invalid investor return terms")


def post_money_share(invested_ticks, pre_money_ticks):
    require(whole(invested_ticks, 1) and whole(pre_money_ticks, 1), "positive investment and pre-money required")
    return Fraction(invested_ticks, invested_ticks + pre_money_ticks)


def stake_grid(offer, first_offer_id):
    """Return binding 5–95% equity alternatives at the same amount and dates."""
    require(offer.kind in ("common", "preferred") and whole(first_offer_id, 1), "equity template required")
    return tuple(replace(offer, offer_id=first_offer_id + step - 1, share=Fraction(step, 20))
                 for step in range(1, 20))


@dataclass(frozen=True, slots=True)
class Supply:
    supply_id: int
    quarter: int
    supplier: str
    kind: str
    quantity: int
    unit_ticks: int

    def __post_init__(self):
        require(whole(self.supply_id, 1) and whole(self.quarter) and account(self.supplier)
                and self.kind in (*RESEARCH, "operation") and whole(self.quantity, 1)
                and whole(self.unit_ticks, 1), "invalid dated resource lot")


@dataclass(frozen=True, slots=True)
class Deployment:
    order_id: int
    project_id: int
    quarter: int
    adopter: str
    lots: int
    licence_ticks: int
    spillover: bool = False

    def __post_init__(self):
        require(whole(self.order_id, 1) and whole(self.project_id, 1) and whole(self.quarter)
                and account(self.adopter) and whole(self.lots, 1) and whole(self.licence_ticks)
                and type(self.spillover) is bool, "invalid funded deployment order")
        require(not self.spillover or self.licence_ticks == 0, "spillover does not pay a licence")


@dataclass(frozen=True, slots=True)
class Bid:
    bid_id: int
    project_id: int
    quarter: int
    buyer: str
    ticks: int
    liquidation: bool = False

    def __post_init__(self):
        require(whole(self.bid_id, 1) and whole(self.project_id, 1) and whole(self.quarter)
                and account(self.buyer) and whole(self.ticks, 1) and type(self.liquidation) is bool,
                "invalid acquisition or liquidation bid")


@dataclass(frozen=True, slots=True)
class Event:
    project_id: int
    quarter: int
    kind: str
    reference: int | None = None
    detail: str = ""
    founder_value: Fraction | None = None
    investor_value: Fraction | None = None


@dataclass(frozen=True, slots=True)
class ResourceUse:
    project_id: int
    quarter: int
    supply_id: int
    kind: str
    quantity: int
    ticks: int


@dataclass(frozen=True, slots=True)
class Service:
    project_id: int
    quarter: int
    order_id: int
    adopter: str
    spillover: bool
    input_lots: int
    baseline_units: int
    delivered_units: int


@dataclass(frozen=True, slots=True)
class Exit:
    project_id: int
    quarter: int
    kind: str
    buyer: str | None
    sale_ticks: int
    estate_ticks: int
    payout: Waterfall
    terminal_rounding_ticks: tuple[tuple[int, Fraction], ...] = ()


@dataclass(frozen=True, slots=True)
class ProjectResult:
    project_id: int
    status: str
    funded_at: int | None
    verified_milestones: tuple[int, ...]
    technical_at: int | None
    commercial_at: int | None
    rights_owner: str
    equity: tuple[Equity, ...]
    open_claims: tuple[Claim, ...]
    equity_controller: str | None


@dataclass(frozen=True, slots=True)
class Result:
    unit: Unit
    opening_cash: tuple[tuple[str, int], ...]
    closing_cash: tuple[tuple[str, int], ...]
    projects: tuple[ProjectResult, ...]
    journal: tuple[Entry, ...]
    events: tuple[Event, ...]
    resources: tuple[ResourceUse, ...]
    remaining_supply: tuple[tuple[int, int], ...]
    services: tuple[Service, ...]
    exits: tuple[Exit, ...]
