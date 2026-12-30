"""Immutable, quarterly firm project intentions with illustrative return screening.

All monetary arms use the same rule. Returns and financing gaps are annual
decimal rates; confidence is the caller's lagged smoothed log volume gap.
The caller supplies an oil multiplier only for extraction, and 1 otherwise.
"""
from dataclasses import dataclass
from math import exp, isfinite


LIFESPAN = 8  # quarters, including the quarter in which the project is proposed
CANCEL_MARGIN = .04  # annual percentage-point shortfall below the hurdle


@dataclass(frozen=True, slots=True)
class Cohort:
    created: int
    lots: int

    def __post_init__(self):
        if type(self.created) is not int or self.created < 0 or type(self.lots) is not int or self.lots <= 0:
            raise ValueError("invalid project cohort")


@dataclass(frozen=True, slots=True)
class Decision:
    pending: tuple[Cohort, ...]
    proposed: int
    cancelled: int
    expired: int
    deferred: int
    released: int
    requested: int
    backlog: int
    expected_return: float
    hurdle: float


def plan(period: int, pending: tuple[Cohort, ...], proposed: int,
         confidence: float, sensitivity: float, impulse: float,
         producer_gap: float, *, active: bool = True, replacement: bool = False,
         keep_waiting: bool = False) -> Decision:
    """Screen new and waiting lots, then remove all requested lots from intentions.

    Expected annual net financial return = .08 + .10*sensitivity*confidence
    + .10*(impulse-1). The annual hurdle = .06 + producer_gap, where the
    caller computes producer_gap as real financing rate-.01 + loan spread-.015.
    These are illustrative proxies, not estimates from cash-flow microdata.
    A return shortfall strictly greater than .04 cancels all live intentions;
    a smaller shortfall holds them. Expiry precedes return screening, while
    default cancels everything, including new proposals. Neither disposition
    is reconsidered. Market credit denials and unfilled requested lots belong
    to the caller's separate unfilled accounting, never back in this queue.
    """
    if (type(period) is not int or period < 0 or type(proposed) is not int or proposed < 0
            or type(active) is not bool or type(pending) is not tuple
            or any(not isinstance(c, Cohort) or c.created >= period for c in pending)
            or any(a.created >= b.created for a, b in zip(pending, pending[1:]))
            or not all(isfinite(x) for x in (confidence, sensitivity, impulse, producer_gap))
            or sensitivity < 0 or impulse <= 0):
        raise ValueError("invalid project inputs or chronology")
    expected_return = .08 + .10 * sensitivity * confidence + .10 * (impulse - 1)
    hurdle = .06 + producer_gap
    if replacement:
        expected_return += .04  # illustrative avoided interruption cost
    if not isfinite(expected_return) or not isfinite(hurdle):
        raise ValueError("nonfinite project return")
    total = sum(c.lots for c in pending) + proposed
    if not active:
        return Decision((), proposed, total, 0, 0, 0, 0, 0, expected_return, hurdle)
    expired = 0 if keep_waiting else sum(c.lots for c in pending if period - c.created >= LIFESPAN)
    live = pending if not expired else tuple(c for c in pending if period - c.created < LIFESPAN)
    # Compare at the precision of the annual credit quote.
    margin = round(expected_return - hurdle, 12)
    if not keep_waiting and margin < -CANCEL_MARGIN:
        return Decision((), proposed, total-expired, expired, 0, 0, 0, 0,
                        expected_return, hurdle)
    profitable = margin >= 0
    deferred = (round(proposed * (1-exp(sensitivity*confidence)))
                if profitable and confidence < 0 else (0 if profitable else proposed))
    old_lots = sum(c.lots for c in live)
    released = (old_lots+3)//4 if profitable and confidence >= 0 else 0
    remaining = released
    closing = []
    for cohort in live:
        taken = min(remaining, cohort.lots)
        remaining -= taken
        if taken < cohort.lots:
            closing.append(Cohort(cohort.created, cohort.lots-taken))
    if deferred:
        closing.append(Cohort(period, deferred))
    requested = proposed-deferred+released
    return Decision(tuple(closing), proposed, 0, expired, deferred, released,
                    requested, old_lots-released+deferred, expected_return, hurdle)


@dataclass(frozen=True, slots=True)
class Portfolio:
    replacement: Decision
    expansion: Decision
    pending: tuple
    proposed: int
    cancelled: int
    expired: int
    deferred: int
    released: int
    requested: int
    backlog: int


def portfolio(period, pending, proposed, wear, confidence, sensitivity, impulse, gap, active, experiment=None):
    """The first lots up to current wear avoid downtime. Retain type on deferral."""
    args = confidence, sensitivity, impulse, gap
    repair = 0 if experiment == 'single_return' else min(proposed, wear)
    wait = experiment == 'keep_waiting'
    a = plan(period, pending[0], repair, *args, active=active, replacement=True, keep_waiting=wait)
    b = plan(period, pending[1], proposed-repair, *args, active=active, keep_waiting=wait)
    return Portfolio(a, b, (a.pending, b.pending), proposed, a.cancelled + b.cancelled,
                     a.expired + b.expired, a.deferred + b.deferred, a.released + b.released,
                     a.requested + b.requested, a.backlog + b.backlog)
