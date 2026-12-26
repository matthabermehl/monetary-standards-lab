"""The draft H1 one-sided bounds and the development-world sizing rule."""

from dataclasses import dataclass
from math import exp, expm1, fsum, log, sqrt
from statistics import mean, stdev
from types import MappingProxyType
from typing import Mapping

from .worlds import ENDPOINTS, STANDARDS, PairedSample, Support, _finite


FAMILY_ALPHA = .05
TAIL = FAMILY_ALPHA / (len(STANDARDS) * len(ENDPOINTS))
PILOT_WORLDS = 32
MARGINS = MappingProxyType({"S": .0025, "A": -.01, "V": 0, "I": .005})
PRECISION = MappingProxyType({"S": .00125, "A": .005, "V": .0025, "I": .0025})


def empirical_bernstein_radius(n: int, sigma: float, support: Support) -> float:
    """One-sided radius; sigma is the sample SD or a declared planning SD."""
    if type(n) is not int or n < 2:
        raise ValueError("at least two complete worlds are required")
    if not _finite(sigma) or sigma < 0:
        raise ValueError("standard deviation must be finite and nonnegative")
    factor = log(2 / TAIL)
    return sqrt(2 * factor / n) * sigma + (7 * factor / (3 * (n - 1))) * support.width


def _binomial_tails(k: int, n: int, p: float, tolerance: float) -> tuple[float, float]:
    """Return P(X <= k) and P(X > k), normalized from mass 1 at the mode."""
    if p == 0:
        return 1.0, 0.0
    if p == 1:
        return (1.0, 0.0) if k == n else (0.0, 1.0)

    q = 1 - p
    mode = min(int((n + 1) * p), n)
    left, right = [], []
    (left if mode <= k else right).append(1.0)
    for step, end in ((-1, 0), (1, n)):
        j, weight = mode, 1.0
        while j != end:
            if step == 1:
                ratio = ((n - j) * p) / ((j + 1) * q)
            else:
                ratio = (j * q) / ((n - j + 1) * p)
            j += step
            weight *= ratio
            (left if j <= k else right).append(weight)
            # Ratios decrease away from the mode and bound the omitted mass.
            if weight == 0 or weight <= tolerance * (1 - ratio):
                break
    below, above = fsum(left), fsum(right)
    total = below + above
    return below / total, above / total


def _check_binomial(k: int, n: int, tail: float) -> None:
    if type(k) is not int or type(n) is not int or not 0 <= k <= n or n < 1:
        raise ValueError("binomial counts require integer 0 <= k <= n and n >= 1")
    if not _finite(tail) or not 0 < tail < 1:
        raise ValueError("binomial tail must lie strictly between zero and one")


def _invert_binomial(k: int, n: int, tail: float, *, upper: bool) -> float:
    low, high = 0.0, 1.0
    tolerance = min(tail, 1 - tail) * 1e-15
    while low < high:
        mid = low + (high - low) / 2
        if mid == low or mid == high:
            break
        below, above = _binomial_tails(k if upper else k - 1, n, mid, tolerance)
        if (below >= tail if upper else above < tail):
            low = mid
        else:
            high = mid
    return high if upper else low


def binomial_lower(k: int, n: int, tail: float) -> float:
    """Clopper–Pearson one-sided lower limit for k successes in n trials."""
    _check_binomial(k, n, tail)
    if k == 0:
        return 0.0
    if k == n:
        return exp(log(tail) / n)
    return _invert_binomial(k, n, tail, upper=False)


def binomial_upper(k: int, n: int, tail: float) -> float:
    """Clopper–Pearson one-sided upper limit for k successes in n trials."""
    _check_binomial(k, n, tail)
    if k == n:
        return 1.0
    if k == 0:
        return -expm1(log(tail) / n)
    return _invert_binomial(k, n, tail, upper=True)


@dataclass(frozen=True)
class LiquidityTable:
    neither: int
    x_only: int
    c_only: int
    both: int

    def __post_init__(self):
        counts = self.neither, self.x_only, self.c_only, self.both
        if any(type(k) is not int or k < 0 for k in counts) or not self.n:
            raise ValueError("liquidity table needs nonnegative integer counts and n > 0")

    @property
    def n(self) -> int:
        return self.neither + self.x_only + self.c_only + self.both

    @property
    def absolute_risks(self) -> tuple[float, float]:
        """Absolute pool risks in the order C, X."""
        return (self.c_only + self.both) / self.n, (self.x_only + self.both) / self.n

    @property
    def estimate(self) -> float:
        return (self.x_only - self.c_only) / self.n

    @property
    def upper(self) -> float:
        return (binomial_upper(self.x_only, self.n, TAIL / 2)
                - binomial_lower(self.c_only, self.n, TAIL / 2))


def liquidity_table(sample: PairedSample, standard: str) -> LiquidityTable:
    sample.require_complete()
    counts = [0, 0, 0, 0]
    for world in sample.worlds:
        conventional, cap = world.pair(standard)
        counts[2 * conventional.breach + cap.breach] += 1
    return LiquidityTable(*counts)


@dataclass(frozen=True)
class AdverseBound:
    endpoint: str
    estimate: float
    bound: float
    distance: float
    method: str
    tail: float = TAIL

    @property
    def margin(self) -> float:
        return MARGINS[self.endpoint]

    @property
    def precision(self) -> float:
        return PRECISION[self.endpoint]

    @property
    def meets_margin(self) -> bool:
        if self.endpoint == "I":
            return self.bound <= self.margin
        if self.endpoint == "S":
            return self.bound > self.margin
        return self.bound >= self.margin

    @property
    def meets_precision(self) -> bool:
        return self.distance <= self.precision


@dataclass(frozen=True)
class StandardBounds:
    bounds: Mapping[str, AdverseBound]
    liquidity: LiquidityTable


def analyze(sample: PairedSample) -> dict[str, StandardBounds]:
    """Compute endpoint bounds and their numerical criteria for synthetic/development inputs."""
    sample.require_complete()
    n = len(sample.worlds)
    if n < 2:
        raise ValueError("at least two complete worlds are required")
    result = {}
    for standard in STANDARDS:
        bounds = {}
        for endpoint in ("S", "A", "V"):
            values = sample.series(standard, endpoint)
            estimate = mean(values)
            distance = empirical_bernstein_radius(n, stdev(values), sample.design.support(endpoint))
            bounds[endpoint] = AdverseBound(
                endpoint, estimate, estimate - distance, distance, "empirical_bernstein"
            )
        table = liquidity_table(sample, standard)
        if sample.design.has_liquidity_invariant(standard):
            bounds["I"] = AdverseBound("I", 0, 0, 0, "mechanical", tail=0)
        else:
            upper = table.upper
            bounds["I"] = AdverseBound("I", table.estimate, upper,
                                       upper - table.estimate, "binomial_discordance")
        result[standard] = StandardBounds(MappingProxyType(bounds), table)
    return result


def projected_liquidity_distance(table: LiquidityTable, n: int) -> float:
    """Projected precision from an actual or sensitivity 32-world pilot table."""
    if table.n != PILOT_WORLDS:
        raise ValueError("liquidity projection requires 32 development worlds")
    if type(n) is not int or n < PILOT_WORLDS:
        raise ValueError("projected world count must be an integer at least 32")
    # Add half a count to each pilot cell. Compute the projected floors exactly.
    denominator = 2 * table.n + 4
    x_only = n * (2 * table.x_only + 1) // denominator
    c_only = n * (2 * table.c_only + 1) // denominator
    upper = binomial_upper(x_only, n, TAIL / 2) - binomial_lower(c_only, n, TAIL / 2)
    return upper - (x_only - c_only) / n


@dataclass(frozen=True)
class PlanningStep:
    worlds: int
    distances: Mapping[str, Mapping[str, float]]


@dataclass(frozen=True)
class WorldCountPlan:
    selected_worlds: int | None
    steps: tuple[PlanningStep, ...]


def plan_worlds(sample: PairedSample, *, max_worlds: int) -> WorldCountPlan:
    """Find the first power of two fitting both standards and the caller's ceiling."""
    sample.require_complete()
    if len(sample.worlds) != PILOT_WORLDS:
        raise ValueError("planning requires exactly 32 development worlds")
    if type(max_worlds) is not int or max_worlds < 0:
        raise ValueError("max_worlds must be a nonnegative integer")

    doubled_sigmas = {
        standard: {endpoint: 2 * stdev(sample.series(standard, endpoint))
                   for endpoint in ("S", "A", "V")}
        for standard in STANDARDS
    }
    tables = {standard: liquidity_table(sample, standard) for standard in STANDARDS}
    steps = []
    n = PILOT_WORLDS
    while n <= max_worlds:
        distances = {}
        feasible = True
        for standard in STANDARDS:
            current = {
                endpoint: empirical_bernstein_radius(n, sigma, sample.design.support(endpoint))
                for endpoint, sigma in doubled_sigmas[standard].items()
            }
            current["I"] = (0.0 if sample.design.has_liquidity_invariant(standard)
                            else projected_liquidity_distance(tables[standard], n))
            distances[standard] = MappingProxyType(current)
            feasible = feasible and all(distance <= PRECISION[endpoint]
                                        for endpoint, distance in current.items())
        steps.append(PlanningStep(n, MappingProxyType(distances)))
        if feasible:
            return WorldCountPlan(n, tuple(steps))
        n *= 2
    return WorldCountPlan(None, tuple(steps))
