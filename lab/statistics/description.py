"""World-level descriptive uncertainty, separate from the adverse bounds."""

from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import sqrt
from random import Random
from statistics import mean, stdev
from types import MappingProxyType

from .worlds import PairedSample, Support, _finite


BOOTSTRAP_RESAMPLES = 2000


def _quantile(sorted_values: Sequence[float], probability: float) -> float:
    index = (len(sorted_values) - 1) * probability
    lower = int(index)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = index - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


def _sensitivity(means: Mapping[str, float] | None) -> tuple[tuple[str, float], ...]:
    if means is None:
        return ()
    for label, value in means.items():
        if not isinstance(label, str) or not label.strip() or not _finite(value):
            raise ValueError("sensitivity means require nonempty labels and finite values")
    return tuple(sorted(means.items()))


def _bootstrap(
    values: tuple[float, ...], probabilities: tuple[float, ...], seed: int
) -> Mapping[float, Support]:
    rng = Random(seed)
    draws = {p: [] for p in probabilities}
    for _ in range(BOOTSTRAP_RESAMPLES):
        # Each entry is already computed from one complete matched world.
        draw = sorted(rng.choices(values, k=len(values)))
        for p in probabilities:
            draws[p].append(_quantile(draw, p))
    intervals = {}
    for p, estimates in draws.items():
        ordered = sorted(estimates)
        intervals[p] = Support(_quantile(ordered, .025), _quantile(ordered, .975))
    return MappingProxyType(intervals)


@dataclass(frozen=True)
class UncertaintySummary:
    n: int
    mean: float
    monte_carlo_se: float
    fraction_harmed: float
    quantiles: Mapping[float, float]
    tail_rank_counts: Mapping[float, int]
    pointwise_intervals: Mapping[float, Support] | None
    vintage_means: tuple[tuple[str, float], ...]
    recalibrated_means: tuple[tuple[str, float], ...]
    structure_means: tuple[tuple[str, float], ...]


def describe(
    sample: PairedSample,
    standard: str,
    endpoint: str,
    *,
    probabilities: tuple[float, ...] = (.05, .5, .95),
    bootstrap_seed: int | None = None,
    vintages: Mapping[str, float] | None = None,
    recalibrations: Mapping[str, float] | None = None,
    structures: Mapping[str, float] | None = None,
) -> UncertaintySummary:
    """Summarize one paired series and report externally estimated sensitivities by source."""
    values = sample.series(standard, endpoint)
    n = len(values)
    if n < 2:
        raise ValueError("at least two complete worlds are required")
    if (not probabilities or not all(_finite(p) and 0 <= p <= 1 for p in probabilities)
            or len(set(probabilities)) != len(probabilities)):
        raise ValueError("quantile probabilities must be distinct and in [0, 1]")
    if bootstrap_seed is not None and type(bootstrap_seed) is not int:
        raise ValueError("bootstrap seed must be an integer")

    ordered = sorted(values)
    quantiles = {p: _quantile(ordered, p) for p in probabilities}
    tail_counts = {p: min(bisect_left(ordered, estimate), n - bisect_right(ordered, estimate))
                   for p, estimate in quantiles.items()}
    harmed = (sum(value > 0 for value in values) if endpoint == "I"
              else sum(value < 0 for value in values))
    vintage_means = _sensitivity(vintages)
    recalibrated_means = _sensitivity(recalibrations)
    structure_means = _sensitivity(structures)
    intervals = (None if bootstrap_seed is None
                 else _bootstrap(values, probabilities, bootstrap_seed))
    return UncertaintySummary(
        n, mean(values), stdev(values) / sqrt(n), harmed / n,
        MappingProxyType(quantiles), MappingProxyType(tail_counts),
        intervals, vintage_means, recalibrated_means, structure_means,
    )
