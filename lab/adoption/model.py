"""Inputs and accounting records for a closed synthetic adoption path."""
from dataclasses import dataclass
from fractions import Fraction

from lab.regions.fx import FXOrder, FXResult
from lab.state import Stamp, Unit


def require(condition, message):
    if not condition:
        raise ValueError(message)


def whole(value, minimum=0):
    return type(value) is int and value >= minimum


def name(value):
    return type(value) is str and bool(value.strip())


def exact(value):
    return type(value) in (int, Fraction)


@dataclass(frozen=True, slots=True)
class Wallet:
    account: str
    legacy: int
    adopted: int

    def __post_init__(self):
        require(name(self.account) and whole(self.legacy) and whole(self.adopted), "invalid opening wallet")


@dataclass(frozen=True, slots=True)
class Household:
    account: str
    birth: int
    people: int
    cohort: str
    need_per_person: int
    max_iou_cost: Fraction = Fraction(0)

    def __post_init__(self):
        require(name(self.account) and name(self.cohort) and whole(self.birth) and whole(self.people, 1)
                and whole(self.need_per_person, 1) and exact(self.max_iou_cost) and self.max_iou_cost >= 0,
                "invalid household roster")


@dataclass(frozen=True, slots=True)
class Policy:
    notice: int
    adoption: int
    dual_through: int
    reserve: str
    redemption_rate: Fraction
    reserve_floor: int = 0
    exit_rule: str = "continue"
    stress_share: Fraction = Fraction(1, 2)
    switch_payer: str | None = None
    switch_provider: str | None = None
    switch_cost: int = 0

    def __post_init__(self):
        require(whole(self.notice) and whole(self.adoption) and type(self.dual_through) is int
                and self.notice <= self.adoption and self.dual_through >= self.adoption - 1
                and name(self.reserve) and exact(self.redemption_rate) and self.redemption_rate > 0
                and whole(self.reserve_floor), "invalid adoption or reserve policy")
        require(self.exit_rule in ("continue", "vote") and exact(self.stress_share) and 0 < self.stress_share <= 1,
                "invalid exit decision rule")
        require(whole(self.switch_cost) and ((name(self.switch_payer) and name(self.switch_provider)
                and self.switch_payer != self.switch_provider) if self.switch_cost else
                self.switch_payer is None and self.switch_provider is None), "switch cost requires named counterparties")


@dataclass(frozen=True, slots=True)
class IOURule:
    acceptance_fraction: Fraction
    credit_limit: int
    maturity: int
    grace: int

    def __post_init__(self):
        require(exact(self.acceptance_fraction) and 0 < self.acceptance_fraction <= 1
                and whole(self.credit_limit, 1) and whole(self.maturity, 1) and whole(self.grace),
                "invalid private IOU terms")


@dataclass(frozen=True, slots=True)
class Debt:
    debt_id: str
    borrower: str
    creditor: str
    kind: str
    face: int
    due: int
    writeoff: int | None = None
    haircut: Fraction = Fraction(0)

    def __post_init__(self):
        require(all(name(value) for value in (self.debt_id, self.borrower, self.creditor))
                and self.borrower != self.creditor and self.kind in ("legacy", "converted", "indexed")
                and whole(self.face, 1) and whole(self.due)
                and (self.writeoff is None or whole(self.writeoff, self.due)), "invalid inherited obligation")
        require(exact(self.haircut) and 0 <= self.haircut <= 1 and (self.kind == "converted" or self.haircut == 0),
                "invalid conversion haircut")


@dataclass(frozen=True, slots=True)
class Transfer:
    transfer_id: str
    source: str
    destination: str
    currency: str
    ticks: int
    kind: str
    after_exit: bool = False

    def __post_init__(self):
        require(all(name(value) for value in (self.transfer_id, self.source, self.destination))
                and self.source != self.destination and self.currency in ("legacy", "adopted")
                and whole(self.ticks, 1) and self.kind in ("inheritance", "wage", "benefit", "tax")
                and type(self.after_exit) is bool, "invalid funded transfer")


@dataclass(frozen=True, slots=True)
class PortfolioOrder:
    order: FXOrder
    requires_notice: bool = False

    def __post_init__(self):
        require(isinstance(self.order, FXOrder) and type(self.requires_notice) is bool, "invalid FX intent")


@dataclass(frozen=True, slots=True)
class Redemption:
    order_id: str
    seller: str
    adopted_ticks: int

    def __post_init__(self):
        require(name(self.order_id) and name(self.seller) and whole(self.adopted_ticks, 1),
                "invalid reserve request")


@dataclass(frozen=True, slots=True)
class Quarter:
    legacy_price: int
    adopted_price: int
    service_stock: int
    prices: tuple[Fraction, ...] = ()
    orders: tuple[PortfolioOrder, ...] = ()
    redemptions: tuple[Redemption, ...] = ()
    transfers: tuple[Transfer, ...] = ()
    accepts_iou: bool = False

    def __post_init__(self):
        require(whole(self.legacy_price, 1) and whole(self.adopted_price, 1) and whole(self.service_stock)
                and type(self.accepts_iou) is bool, "invalid posted prices or physical service supply")
        require(type(self.prices) is tuple and all(exact(rate) and rate > 0 for rate in self.prices),
                "invalid FX grid")
        for rows, kind in ((self.orders, PortfolioOrder), (self.redemptions, Redemption), (self.transfers, Transfer)):
            require(type(rows) is tuple and all(isinstance(row, kind) for row in rows), "invalid dated tape")
        require(not self.orders or self.prices, "FX intents need a price grid")


@dataclass(frozen=True, slots=True)
class Scenario:
    legacy: Unit
    adopted: Unit
    wallets: tuple[Wallet, ...]
    households: tuple[Household, ...]
    policy: Policy
    quarters: tuple[Quarter, ...]
    merchant: str
    debts: tuple[Debt, ...] = ()
    iou: IOURule | None = None
    opening_rate: Fraction = Fraction(1)
    tick_multiple: int = 1


@dataclass(frozen=True, slots=True)
class CashLeg:
    currency: str
    source: str
    destination: str
    ticks: int


@dataclass(frozen=True, slots=True)
class Entry:
    when: Stamp
    kind: str
    reference: str
    moves: tuple[CashLeg, ...]


@dataclass(frozen=True, slots=True)
class ClaimPosition:
    debt_id: str
    borrower: str
    creditor: str
    denomination: str
    face: Fraction
    kind: str


@dataclass(frozen=True, slots=True)
class ClaimEvent:
    claim: ClaimPosition
    action: str
    settlement_currency: str
    paid_ticks: int
    written_down_baskets: Fraction
    rounding_ticks: Fraction = Fraction(0)
    successor: ClaimPosition | None = None


@dataclass(frozen=True, slots=True)
class ReserveResult:
    requested: int
    eligible: int
    filled: int
    legacy_budget: int
    state: str
    fx: FXResult | None
    requests: tuple[Redemption, ...]


@dataclass(frozen=True, slots=True)
class ExitDecision:
    status: str
    votes: int
    eligible_people: int
    cost_due: int
    cost_paid: int


@dataclass(frozen=True, slots=True)
class Welfare:
    account: str
    cohort: str
    initial_group: str
    people: int
    needed: int
    delivered: int
    delivered_on_iou: int
    shortfall: Fraction
    net_worth_baskets: Fraction


@dataclass(frozen=True, slots=True)
class Ownership:
    base_ticks: int
    top_share: Fraction | None
    concentration: Fraction | None
    shares: tuple[tuple[str, Fraction], ...]


@dataclass(frozen=True, slots=True)
class QuarterResult:
    quarter: int
    regime: str
    balances: tuple[Wallet, ...]
    claims: tuple[ClaimPosition, ...]
    journal: tuple[Entry, ...]
    exchange: FXResult
    inactive_fx: tuple[tuple[str, str], ...]
    reserve: ReserveResult
    exit: ExitDecision
    welfare: tuple[Welfare, ...]
    ownership: Ownership
    transfers: tuple[tuple[str, int, int, str], ...]
    claim_events: tuple[ClaimEvent, ...]
    unused_service: int
    fx_mark: Fraction
    fx_stale: bool


@dataclass(frozen=True, slots=True)
class Result:
    opening_ownership: Ownership
    stocks: tuple[int, int]
    quarters: tuple[QuarterResult, ...]
    exited_at: int | None
    opening_balances: tuple[Wallet, ...]
    opening_claims: tuple[ClaimPosition, ...]
    legacy: Unit
    adopted: Unit
    tick_multiple: int
