"""Quarterly replacement and expansion plans in integer equipment lots."""
from dataclasses import dataclass
from math import isfinite


# Quantiles are ordered from the lowest to the highest annual return.
RETURN_OFFSET = (-.035, -.012, .010, .037)
DEADLINE = (3, 5, 6, 8)
WEIGHTS = (2, 3, 3, 2)
CANCEL_MARGIN = .04
PREPARATION_COST = (.012, .008)  # replacement, expansion; annual return-equivalent


@dataclass(frozen=True, slots=True)
class Vintages:
    phase: int


# Profiles are reused across paths. Firm phases rotate deadline and lot weights
# independently of the monetary arm and distinguish nearby return thresholds.
_PROFILES = tuple(Vintages(i) for i in range(10))


def opening_vintages(firm):
    if type(firm) is not int or firm < 0:
        raise ValueError("invalid firm index")
    return _PROFILES[firm % len(_PROFILES)]


@dataclass(frozen=True, slots=True)
class Cohort:
    created: int
    band: int
    edition: int
    deadline: int
    lots: int

    def __post_init__(self):
        if (not all(_lots(n) for n in (self.created, self.band, self.edition, self.deadline, self.lots))
                or self.band >= 4 or self.edition >= 4
                or not 3 <= self.deadline - self.created <= 8 or not self.lots):
            raise ValueError("invalid project cohort")


@dataclass(frozen=True, slots=True)
class Proposal:
    period: int
    vintages: Vintages
    pending: tuple
    replacement: int
    expansion: int
    wear: int
    maintenance_gap: int
    active: bool


@dataclass(frozen=True, slots=True)
class Decision:
    pending: tuple
    proposed: int
    cancelled: int
    expired: int
    deferred: int
    released: int
    requested: int
    backlog: int
    expected_return: float
    hurdle: float
    cancellation_cost: float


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
    cancellation_cost: float
    wear: int
    active: bool


@dataclass(frozen=True, slots=True)
class Execution:
    replacement: int
    expansion: int
    maintenance_gap: int


def _lots(value):
    return type(value) is int and value >= 0


def propose(period, vintages, pending, expansion, wear, *, maintenance_gap=0, active=True):
    """Maintain a fresh wear claim and a bounded retry for uncovered wear."""
    if (not all(_lots(n) for n in (period, expansion, wear, maintenance_gap))
            or type(vintages) is not Vintages or not _lots(vintages.phase)
            or vintages.phase >= len(_PROFILES) or type(active) is not bool
            or type(pending) is not tuple or len(pending) != 2):
        raise ValueError("invalid project inputs")
    counts = []
    for queue in pending:
        if type(queue) is not tuple:
            raise ValueError("invalid project queue")
        previous = (-1, -1)
        total = 0
        for cohort in queue:
            if type(cohort) is not Cohort or cohort.created >= period:
                raise ValueError("invalid project cohort")
            key = (cohort.created, cohort.band)
            if key <= previous:
                raise ValueError("invalid project queue order")
            previous = key
            total += cohort.lots
        counts.append(total)
    if counts[0] > maintenance_gap:
        raise ValueError("replacement queue exceeds unmet wear")
    retry = min(maintenance_gap - counts[0], max(1, (wear + 3) // 4))
    return Proposal(period, vintages, pending, wear + retry if active else 0,
                    expansion if active else 0, wear, maintenance_gap, active)


def _screen(proposal, kind, proposed, common, hurdle, active):
    waiting = proposal.pending[kind]
    prep = PREPARATION_COST[kind]
    replacement = kind == 0
    expected = common + (.020 if replacement else 0.)
    if not active:
        cancelled = proposed + sum(c.lots for c in waiting)
        return Decision((), proposed, cancelled, 0, 0, 0, 0, 0, expected, hurdle, prep * cancelled)

    period = proposal.period
    phase = proposal.vintages.phase
    # Interleaved vintages shift the maturity and risk mix for new projects.
    edition = (period + phase) % 4
    shift = .001 * ((phase + period) % 10 - 4.5)
    base_margin = common - hurdle + shift
    cancelled = expired = deferred = released = requested = backlog = 0
    pending = []
    screened = 0
    margin_sum = 0.

    for cohort in waiting:
        if period > cohort.deadline:
            expired += cohort.lots
            continue
        margin = base_margin + RETURN_OFFSET[cohort.band] + .002 * (cohort.edition - 1.5)
        if replacement:
            age = period - cohort.created
            margin += .020 + .025 * age / (cohort.deadline - cohort.created)
        margin = round(margin, 12)
        screened += cohort.lots
        margin_sum += margin * cohort.lots
        if margin >= 0:
            released += cohort.lots
        elif margin < -(CANCEL_MARGIN + prep):
            cancelled += cohort.lots
        else:
            pending.append(cohort)
            backlog += cohort.lots

    # Weighted integer quantiles conserve the proposal exactly before screening.
    start = 0
    cumulative = 0
    for band in range(4) if proposed else ():
        cumulative += WEIGHTS[(band + edition) % 4]
        end = (proposed * cumulative + 5) // 10
        lots = end - start
        start = end
        if not lots:
            continue
        margin = base_margin + RETURN_OFFSET[band] + .002 * (edition - 1.5)
        if replacement:
            margin += .020
        margin = round(margin, 12)
        screened += lots
        margin_sum += margin * lots
        if margin >= 0:
            requested += lots
        elif margin < -(CANCEL_MARGIN + prep):
            cancelled += lots
        else:
            deadline = period + DEADLINE[(band + edition) % 4]
            pending.append(Cohort(period, band, edition, deadline, lots))
            deferred += lots

    if screened:
        expected = hurdle + margin_sum / screened
    return Decision(tuple(pending), proposed, cancelled, expired, deferred, released,
                    requested + released, backlog + deferred, expected, hurdle, prep * cancelled)


def approve(proposal, confidence, sensitivity, impulse, gap, *, active=True):
    """Screen returns without spending funds or installing equipment."""
    if (not all(isfinite(n) for n in (confidence, sensitivity, impulse, gap))
            or sensitivity < 0 or impulse <= 0 or type(active) is not bool):
        raise ValueError("invalid project return inputs")
    common = .08 + .10 * sensitivity * confidence + .10 * (impulse - 1)
    hurdle = .06 + gap
    if not isfinite(common) or not isfinite(hurdle) or not isfinite(common - hurdle):
        raise ValueError("nonfinite project return")
    active = active and proposal.active
    a = _screen(proposal, 0, proposal.replacement, common, hurdle, active)
    b = _screen(proposal, 1, proposal.expansion, common, hurdle, active)
    return Portfolio(a, b, (a.pending, b.pending), a.proposed + b.proposed,
                     a.cancelled + b.cancelled, a.expired + b.expired,
                     a.deferred + b.deferred, a.released + b.released,
                     a.requested + b.requested, a.backlog + b.backlog,
                     a.cancellation_cost + b.cancellation_cost, proposal.wear, active)


def validate(proposal, decision):
    """Reconcile opening, proposed and closing project lots independently."""
    a, b = decision.replacement, decision.expansion
    for opening, proposed, closing in zip(proposal.pending,
                                          (proposal.replacement, proposal.expansion), (a, b), strict=True):
        if (closing.proposed != proposed
                or closing.backlog != sum(c.lots for c in closing.pending)
                or sum(c.lots for c in opening) + proposed
                != closing.backlog + closing.requested + closing.cancelled + closing.expired):
            raise ArithmeticError("project queue does not balance")
    for field in ("proposed", "cancelled", "expired", "deferred", "released", "requested",
                  "backlog", "cancellation_cost"):
        if getattr(decision, field) != getattr(a, field) + getattr(b, field):
            raise ArithmeticError("project portfolio does not balance")
    if (decision.pending != (a.pending, b.pending) or decision.wear != proposal.wear
            or a.backlog + a.requested > proposal.maintenance_gap + proposal.wear):
        raise ArithmeticError("project maintenance exceeds physical need")


def execute(decision, installed, *, maintenance_gap=0):
    """Allocate completed purchases to replacement first against the physical need."""
    if (not _lots(installed) or not _lots(maintenance_gap) or installed > decision.requested
            or (not decision.active and installed)):
        raise ValueError("invalid project execution")
    if not decision.active:
        return Execution(0, 0, 0)
    replacement = min(installed, decision.replacement.requested)
    outstanding = maintenance_gap + decision.wear - replacement
    if outstanding < decision.replacement.backlog:
        raise ArithmeticError("executed replacement exceeds unmet wear")
    return Execution(replacement, installed - replacement, outstanding)


def portfolio(period, pending, proposed, wear, confidence, sensitivity, impulse, gap, active,
              *, vintages=None, maintenance_gap=0):
    """Plan expansion and independently replace physical wear."""
    offer = propose(period, _PROFILES[0] if vintages is None else vintages, pending, proposed, wear,
                    maintenance_gap=maintenance_gap, active=active)
    return approve(offer, confidence, sensitivity, impulse, gap, active=active)
