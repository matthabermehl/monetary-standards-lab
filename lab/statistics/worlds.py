"""Reduce independently supplied aggregate arm outcomes against a frozen world plan."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite
from statistics import mean


ARMS = ("BC", "BX", "FC", "FX")
STANDARDS = ("B", "F")
METRICS = {"S": "shortfall", "A": "access", "V": "value", "I": "breach"}
ENDPOINTS = tuple(METRICS)


def _finite(value: float) -> bool:
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _nonempty(value: str) -> bool:
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True)
class Support:
    lower: float
    upper: float

    def __post_init__(self):
        if not (_finite(self.lower) and _finite(self.upper) and _finite(self.width)):
            raise ValueError("bounds must have finite endpoints and width")
        if self.lower > self.upper:
            raise ValueError("lower endpoint exceeds upper endpoint")

    @property
    def width(self) -> float:
        return self.upper - self.lower


UNIT_SUPPORT = Support(0, 1)
DIFFERENCE_SUPPORT = Support(-1, 1)


@dataclass(frozen=True)
class LiquidityInvariant:
    standard: str
    evidence: str

    def __post_init__(self):
        if self.standard not in STANDARDS or not _nonempty(self.evidence):
            raise ValueError("liquidity invariant needs a standard and proof reference")


@dataclass(frozen=True)
class H1Design:
    training_mean_request: float
    investor_support: Support
    investor_support_basis: str
    liquidity_invariants: tuple[LiquidityInvariant, ...] = ()

    def __post_init__(self):
        if not _finite(self.training_mean_request) or self.training_mean_request <= 0:
            raise ValueError("training mean request must be finite and positive")
        if not isinstance(self.investor_support, Support) or not _nonempty(
            self.investor_support_basis
        ):
            raise ValueError("investor support needs finite bounds and an ex ante basis")
        if not isinstance(self.liquidity_invariants, tuple) or not all(
            isinstance(item, LiquidityInvariant) for item in self.liquidity_invariants
        ):
            raise ValueError("liquidity invariants must be a tuple of proof references")
        standards = [item.standard for item in self.liquidity_invariants]
        if len(standards) != len(set(standards)):
            raise ValueError("duplicate liquidity invariant")

    def has_liquidity_invariant(self, standard: str) -> bool:
        return any(item.standard == standard for item in self.liquidity_invariants)

    def support(self, endpoint: str) -> Support:
        if endpoint == "V":
            return self.investor_support
        if endpoint not in METRICS:
            raise ValueError(f"unknown endpoint {endpoint}")
        return DIFFERENCE_SUPPORT


@dataclass(frozen=True)
class WorldPlan:
    world_id: int
    cohort_id: str
    eligible_households: int

    def __post_init__(self):
        if type(self.world_id) is not int or self.world_id < 0:
            raise ValueError("world ID must be a nonnegative integer")
        if not _nonempty(self.cohort_id):
            raise ValueError("cohort ID must identify the frozen households, needs and people")
        if type(self.eligible_households) is not int or self.eligible_households < 1:
            raise ValueError("eligible household count must be a positive integer")


@dataclass(frozen=True)
class ArmOutcome:
    world_id: int
    arm: str
    cohort_id: str
    shortfall: float
    settled: int
    net_of_custody: float
    breach: bool


@dataclass(frozen=True)
class ArmFailure:
    world_id: int
    arm: str
    reason: str


@dataclass(frozen=True)
class ArmMeasures:
    shortfall: float
    access: float
    value: float
    breach: bool

    def metric(self, endpoint: str) -> float:
        if endpoint not in METRICS:
            raise ValueError(f"unknown endpoint {endpoint}")
        return getattr(self, METRICS[endpoint])


@dataclass(frozen=True)
class Contrasts:
    monetary: float
    bitcoin_contract: float
    fiat_contract: float
    interaction: float
    package: float


def _pair_offset(standard: str) -> int:
    if standard not in STANDARDS:
        raise ValueError(f"unknown monetary standard {standard}")
    return STANDARDS.index(standard) * 2


@dataclass(frozen=True)
class ReducedWorld:
    world_id: int
    arms: tuple[ArmMeasures | None, ...]

    def pair(self, standard: str) -> tuple[ArmMeasures | None, ArmMeasures | None]:
        offset = _pair_offset(standard)
        return self.arms[offset], self.arms[offset + 1]

    def contrasts(self, endpoint: str) -> Contrasts:
        """Exploratory contrasts use the original endpoint in all four arms."""
        if any(arm is None for arm in self.arms):
            raise MissingPaths(f"incomplete four-arm world {self.world_id}")
        bc, bx, fc, fx = (arm.metric(endpoint) for arm in self.arms)
        return Contrasts(bc - fc, bx - bc, fx - fc, (bx - bc) - (fx - fc), bx - fc)

    def interval(self, standard: str, endpoint: str, design: H1Design) -> Support:
        conventional, cap = self.pair(standard)
        if endpoint == "V":
            return design.investor_support if cap is None else Support(cap.value, cap.value)
        if endpoint not in METRICS:
            raise ValueError(f"unknown endpoint {endpoint}")
        if endpoint == "I" and design.has_liquidity_invariant(standard):
            return Support(0, 0)
        if endpoint == "S":
            conventional, cap = cap, conventional
        c = _arm_interval(conventional, endpoint)
        x = _arm_interval(cap, endpoint)
        return Support(x.lower - c.upper, x.upper - c.lower)


def _arm_interval(arm: ArmMeasures | None, endpoint: str) -> Support:
    if arm is None:
        return UNIT_SUPPORT
    value = float(arm.metric(endpoint))
    return Support(value, value)


class MissingPaths(ValueError):
    """At least one planned arm has no valid outcome."""


@dataclass(frozen=True)
class PairedSample:
    design: H1Design
    worlds: tuple[ReducedWorld, ...]
    issues: tuple[ArmFailure, ...]

    @property
    def world_ids(self) -> tuple[int, ...]:
        return tuple(world.world_id for world in self.worlds)

    def require_complete(self) -> None:
        if self.issues:
            first = self.issues[0]
            raise MissingPaths(
                f"{len(self.issues)} unavailable arms, first {first.world_id}/{first.arm}: "
                f"{first.reason}. See issues and missing_mean_bounds()."
            )

    def series(self, standard: str, endpoint: str) -> tuple[float, ...]:
        self.require_complete()
        offset = _pair_offset(standard)
        if endpoint not in METRICS:
            raise ValueError(f"unknown endpoint {endpoint}")
        if endpoint == "V":
            return tuple(world.arms[offset + 1].value for world in self.worlds)
        first, second = (offset, offset + 1) if endpoint == "S" else (offset + 1, offset)
        return tuple(
            world.arms[first].metric(endpoint) - world.arms[second].metric(endpoint)
            for world in self.worlds
        )

    def missing_mean_bounds(self) -> dict[str, dict[str, Support]]:
        """Possible sample means over every planned ID, without statistical coverage claims."""
        return {
            standard: {
                endpoint: self._possible_mean(standard, endpoint) for endpoint in ENDPOINTS
            }
            for standard in STANDARDS
        }

    def _possible_mean(self, standard: str, endpoint: str) -> Support:
        intervals = tuple(world.interval(standard, endpoint, self.design) for world in self.worlds)
        return Support(mean(item.lower for item in intervals),
                       mean(item.upper for item in intervals))


def _reduce_arm(plan: WorldPlan, outcome: ArmOutcome, design: H1Design) -> ArmMeasures:
    path = f"{outcome.world_id}/{outcome.arm}"
    count = plan.eligible_households
    if outcome.cohort_id != plan.cohort_id:
        raise ValueError(f"{path}: cohort differs from the frozen cohort")
    if not _finite(outcome.shortfall) or not 0 <= outcome.shortfall <= 1:
        raise ValueError(f"{path}: shortfall must be in [0, 1]")
    if type(outcome.settled) is not int or not 0 <= outcome.settled <= count:
        raise ValueError(f"{path}: invalid settled need count")
    if not _finite(outcome.net_of_custody):
        raise ValueError(f"{path}: net-of-custody flows must be finite")
    value = outcome.net_of_custody / count / design.training_mean_request
    if not design.investor_support.lower <= value <= design.investor_support.upper:
        raise ValueError(f"{path}: normalized V outside the stated investor support")
    if type(outcome.breach) is not bool:
        raise ValueError(f"{path}: breach must be a boolean")
    if outcome.breach and design.has_liquidity_invariant(outcome.arm[0]):
        raise ValueError(f"{path}: observed breach contradicts the liquidity invariant")
    return ArmMeasures(outcome.shortfall, outcome.settled / count, value, outcome.breach)


def reduce_worlds(
    plans: Iterable[WorldPlan], outcomes: Iterable[ArmOutcome | ArmFailure], design: H1Design
) -> PairedSample:
    """Pair sorted planned IDs, recording every missing or explicitly failed arm."""
    by_id = {}
    for plan in plans:
        if plan.world_id in by_id:
            raise ValueError(f"duplicate world {plan.world_id}")
        by_id[plan.world_id] = plan
    if not by_id:
        raise ValueError("at least one planned world is required")

    observed = {}
    for row in outcomes:
        if type(row.world_id) is not int or row.world_id not in by_id:
            raise ValueError(f"unplanned world {row.world_id}")
        if row.arm not in ARMS:
            raise ValueError(f"unknown arm {row.arm}")
        key = row.world_id, row.arm
        if key in observed:
            raise ValueError(f"duplicate arm {row.world_id}/{row.arm}")
        if isinstance(row, ArmFailure):
            if not _nonempty(row.reason):
                raise ValueError(f"{row.world_id}/{row.arm}: missing failure reason")
            observed[key] = row
        else:
            observed[key] = _reduce_arm(by_id[row.world_id], row, design)

    issues = []
    worlds = []
    for world_id in sorted(by_id):
        arms = []
        for arm in ARMS:
            outcome = observed.get((world_id, arm))
            if outcome is None or isinstance(outcome, ArmFailure):
                issues.append(outcome if outcome is not None else ArmFailure(world_id, arm, "missing"))
                arms.append(None)
            else:
                arms.append(outcome)
        worlds.append(ReducedWorld(world_id, tuple(arms)))
    return PairedSample(design, tuple(worlds), tuple(issues))
