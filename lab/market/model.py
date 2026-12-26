"""Immutable application, commitment and clearing records for E02."""
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.quotes import Application, BorrowerPath, Ensemble, Funding, Offer, Segment

MAX_PROFILES = 4096
MAX_SWEEPS = 100


def require(condition, message):
    if not condition:
        raise ValueError(message)


def whole(value):
    return type(value) is int and value >= 0


def exact(value):
    return type(value) in (int, Fraction) and value >= 0


def segment_key(segment):
    return (segment.purpose, segment.geography, segment.leverage_band,
            segment.burden_band, segment.volatility_band)


@dataclass(frozen=True, slots=True)
class Need:
    actor_id: int
    slot: int
    application: Application
    forecast: BorrowerPath

    def __post_init__(self):
        require(whole(self.actor_id) and 0 < self.actor_id < 2**64
                and whole(self.slot) and self.slot < 2**64, "invalid permanent need address")
        require(isinstance(self.application, Application) and isinstance(self.forecast, BorrowerPath),
                "missing verified application or private forecast")


@dataclass(frozen=True, slots=True)
class Lender:
    lender_id: int
    funding_account: str
    funding: Funding
    training: tuple[Ensemble, ...]
    coupon_grid: tuple[int, ...]
    regional_share: Fraction = Fraction(1)
    existing_exposure: tuple[tuple[str, int], ...] = ()
    commitment_ticks: int | None = None

    def __post_init__(self):
        require(whole(self.lender_id) and 0 < self.lender_id < 2**64 and isinstance(self.funding_account, str)
                and self.funding_account.strip() and isinstance(self.funding, Funding),
                "missing lender or named funding")
        require(type(self.training) is tuple and all(isinstance(tape, Ensemble)
                and isinstance(tape.segment, Segment) and tape.role == "training" and all(not draw.future for draw in tape.scenarios)
                for tape in self.training), "market pricing needs dated standalone training tapes")
        require(len({tape.segment for tape in self.training}) == len(self.training),
                "duplicate lender training segment")
        require(type(self.coupon_grid) is tuple and bool(self.coupon_grid)
                and all(type(coupon) is int and coupon > -10_000 for coupon in self.coupon_grid)
                and self.coupon_grid == tuple(sorted(set(self.coupon_grid))),
                "coupon grid must be strictly increasing")
        require(exact(self.regional_share) and self.regional_share <= 1, "invalid regional share")
        require(type(self.existing_exposure) is tuple and all(type(row) is tuple and len(row) == 2
                and isinstance(row[0], str) and row[0].strip() and whole(row[1])
                for row in self.existing_exposure), "invalid regional exposure")
        require(len(dict(self.existing_exposure)) == len(self.existing_exposure), "duplicate region")
        require(self.commitment_ticks is None or whole(self.commitment_ticks), "invalid total commitment")

    @property
    def regional_limit_ticks(self):
        base = self.commitment_ticks
        if base is None:
            base = self.funding.subscription_ticks - self.funding.fixed_cost_ticks
        return int(self.regional_share * base)


@dataclass(frozen=True, slots=True)
class ReportingRule:
    """Audits correct the reported path and collect penalties from residual cash."""
    hidden_shares: tuple[Fraction, ...] = (Fraction(0),)
    audit_probability: Fraction = Fraction(0)
    concealment_cost_per_tick: Fraction = Fraction(0)
    penalty_per_tick: Fraction = Fraction(0)

    def __post_init__(self):
        require(type(self.hidden_shares) is tuple and bool(self.hidden_shares)
                and all(exact(share) and share < 1 for share in self.hidden_shares)
                and self.hidden_shares == tuple(sorted(set(self.hidden_shares)))
                and self.hidden_shares[0] == 0, "invalid reporting grid")
        require(exact(self.audit_probability) and self.audit_probability <= 1
                and exact(self.concealment_cost_per_tick) and exact(self.penalty_per_tick),
                "invalid audit or concealment cost")


@dataclass(frozen=True, slots=True)
class Post:
    lender_id: int
    segment: Segment
    coupon_bps: int


@dataclass(frozen=True, slots=True)
class Report:
    hidden_share: Fraction
    gross_savings_ticks: int
    concealment_cost_ticks: Fraction
    expected_correction_ticks: Fraction
    expected_penalty_ticks: Fraction
    surplus_ticks: Fraction

    @property
    def gain_ticks(self):
        return (self.gross_savings_ticks - self.concealment_cost_ticks
                - self.expected_correction_ticks - self.expected_penalty_ticks)


@dataclass(frozen=True, slots=True)
class FundingIntent:
    actor_id: int
    slot: int
    lender_id: int
    funding_account: str
    offer: Offer
    loan_cost_reserve_ticks: int
    expected_marginal_baskets: Fraction
    training_take_up: Fraction
    report: Report


@dataclass(frozen=True, slots=True)
class Attempt:
    lender_id: int
    coupon_bps: int
    lottery_rank: int
    reason: str


@dataclass(frozen=True, slots=True)
class Decision:
    actor_id: int
    slot: int
    need_id: str
    reason: str
    attempts: tuple[Attempt, ...]


@dataclass(frozen=True, slots=True)
class Portfolio:
    lender_id: int
    funding_account: str
    committed_ticks: int
    cash_reserved_ticks: int
    fixed_cost_reserve_ticks: int
    new_exposure: tuple[tuple[str, int], ...]
    marginal_baskets: Fraction
    participant_baskets: Fraction | None


@dataclass(frozen=True, slots=True)
class Clearing:
    posts: tuple[Post, ...]
    intents: tuple[FundingIntent, ...]
    decisions: tuple[Decision, ...]
    portfolios: tuple[Portfolio, ...]
    status: str

    @property
    def marginal_baskets_per_tick(self):
        principal = sum(intent.offer.principal_ticks for intent in self.intents)
        if principal:
            return sum((row.marginal_baskets for row in self.portfolios), Fraction(0)) / principal


@dataclass(frozen=True, slots=True)
class Sweep:
    number: int
    order: tuple[int, ...]
    clearing: Clearing


@dataclass(frozen=True, slots=True)
class Solution:
    status: str
    sweeps: tuple[Sweep, ...]
    cycle_period: int | None = None

    @property
    def clearing(self):
        result = self.sweeps[-1].clearing
        if self.status == "converged":
            return result
        reason = ("unresolved_allocation" if self.status in ("allocation_cycle", "allocation_limit")
                  else "unresolved_price")
        decisions = tuple(replace(row, reason=reason, attempts=()) for row in result.decisions)
        portfolios = tuple(replace(row, cash_reserved_ticks=0, fixed_cost_reserve_ticks=0, new_exposure=(),
                                   marginal_baskets=Fraction(0), participant_baskets=None)
                           for row in result.portfolios)
        return Clearing((), (), decisions, portfolios, self.status)

    @property
    def intents(self):
        """Unresolved allocations are diagnostics and have no settlement authority."""
        return self.sweeps[-1].clearing.intents if self.status == "converged" else ()
