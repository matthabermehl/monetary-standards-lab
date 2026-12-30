"""Illustrative adaptive beliefs using only completed-quarter CPI observations."""
from dataclasses import dataclass
from math import exp, isfinite


# These are explicit numerical support limits, not fitted economic estimates.
LOW = -.95
HIGH = 1.
GAIN = .35
CREDIBILITY_GAIN = .10
ERROR_SCALE = .02
PRESSURE_WEIGHT = .8


@dataclass(frozen=True, slots=True)
class Belief:
    anchor: float
    credibility: float
    experience: int
    learned: float
    error: float


def initial(anchor: float) -> Belief:
    """Initialize a prior without recording any synthetic observation."""
    if not isfinite(anchor) or anchor <= -1:
        raise ValueError('anchor must be finite with positive gross inflation')
    return Belief(anchor, .8, 0, anchor, 0.)


def forecast(belief: Belief, pressure: float, scarcity: float, inflation: float,
             *, adaptive: bool = True) -> float:
    """Annual-equivalent next-quarter CPI forecast, made before transactions.

    ``inflation`` is used only by the inherited static control. Adaptive beliefs
    read their dated state and previous-quarter reserve pressure instead.
    """
    if not adaptive:
        return .2 * inflation + .8 * (belief.anchor - scarcity * pressure)
    if not isfinite(pressure) or not isfinite(scarcity):
        raise ValueError('reserve pressure and scarcity must be finite')
    base = belief.credibility * belief.anchor + (1 - belief.credibility) * belief.learned
    expected = base - PRESSURE_WEIGHT * scarcity * pressure
    return min(HIGH, max(LOW, expected))


def update(belief: Belief, predicted: float, realized: float) -> Belief:
    """Observe completed-quarter CPI q/q decimal rate; return next dated state.

    The first realization initializes learned inflation directly. Later ones
    receive fixed recency gain. Forecast error and anchor miss both reduce the
    next credibility target; anchor-consistent observations restore credibility.
    """
    if not isfinite(predicted) or not isfinite(realized) or realized <= -1:
        raise ValueError('forecast and realized CPI must be finite; CPI gross must be positive')
    try:
        annual = (1 + realized) ** 4 - 1
    except OverflowError as error:
        raise ValueError('annualized CPI must be finite') from error
    if not isfinite(annual):
        raise ValueError('annualized CPI must be finite')
    error = annual - predicted
    if not isfinite(error):
        raise ValueError('annual forecast error must be finite')
    learned = annual if belief.experience == 0 else belief.learned + GAIN * (annual - belief.learned)
    target = exp(-(abs(annual - belief.anchor) + abs(error)) / ERROR_SCALE)
    credibility = belief.credibility + CREDIBILITY_GAIN * (target - belief.credibility)
    return Belief(belief.anchor, credibility, belief.experience + 1, learned, error)
