"""Diagnose and separate overlapping wage signals on completed quarters."""
from dataclasses import dataclass
from math import log, sqrt
from statistics import fmean

from studies.fit.adaptive import attribution
from studies.fit.growing.model import LOTS, WAGE_SHARE
from studies.fit.labour.metrics import DATES

TRAINING = range(1, 68)
STEADY_SLOPE = .75 / .15
VARIANTS = ("raw", "structural", "orthogonal", "slack_only", "inventory_only")
TERMS = ("expected", "unit_cost", "slack", "inventory", "cost_shock_rounding")


@dataclass(frozen=True, slots=True)
class Signals:
    slack: float
    excess: float


def signals(old, prior):
    """Use the preceding close's live inventory and signed utilization gap."""
    stock = sum(lots for lots, active in zip(prior.inventory, prior.active, strict=True) if active)
    return Signals(old.produced / old.potential - 1, stock / old.potential - .2)


@dataclass(frozen=True, slots=True)
class WageSignal:
    slack: float
    inventory: float

    def apply(self, base_factor):
        # Keep the original left-to-right evaluation before rounding.
        return base_factor + self.slack + self.inventory


def adjustment(x, variant="raw", *, slope=STEADY_SLOPE):
    """Return the additive terms in the gross quarterly wage factor."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown price signal {variant!r}")
    stock = x.excess
    if variant == "structural":
        stock += STEADY_SLOPE * x.slack
    elif variant == "orthogonal":
        stock += slope * x.slack
    return WageSignal(.025 * x.slack if variant != "inventory_only" else 0.,
                      -.003 * stock if variant != "slack_only" else 0.)


class Projection:
    """Through-origin projection of excess stock on unused capacity."""

    def __init__(self):
        self._cross = 0.
        self._square = 0.
        self._last = 0

    @property
    def slope(self):
        return self._cross / self._square if self._square else STEADY_SLOPE

    def advance(self, t, x):
        """Return the pre-quote slope, then add this training observation."""
        if t <= self._last:
            raise ValueError("price signals must advance in quarter order")
        slope = self.slope
        self._last = t
        if t in TRAINING:
            unused = -x.slack
            self._cross += unused * x.excess
            self._square += unused**2
        return slope


def _price_equation(run, p, labour, t):
    old, q = run.rows[t-1:t+1]
    now = run.states[t]
    if hasattr(now, "expected"):
        prediction = now.expected
    else:
        pressure = old.book.loan / (4 * old.book.reserves) - 1
        prediction = .2 * q.inflation_signal + .8 * (
            run.rows[0].inflation_signal - p.scarcity_response * pressure)
    expected = (1 + prediction)**.25
    h = 1 + p.conversion_growth
    base = .7 * old.wage + .3 * old.quote * WAGE_SHARE * old.potential / (LOTS * labour[t-1].hours)
    productivity = q.potential / (LOTS * labour[t].hours)
    relative_cost = base / (old.quote * WAGE_SHARE * productivity)
    wage_factor = h * expected + labour[t].growth + .6 * q.productivity_shock

    def gross(signal):
        return (1 - p.repricing) * expected + p.repricing * relative_cost * signal.apply(wage_factor) / h

    return expected, gross


def price_steps(run, p, labour, t, *, signal=None):
    """Return the existing five CPI terms using the wage terms actually applied."""
    if signal is None or signal == adjustment(signals(run.rows[t-1], run.states[t-1])):
        return attribution.price_steps(run, p, labour, t)

    old, q = run.rows[t-1:t+1]
    expected, gross = _price_equation(run, p, labour, t)
    levels = (1., expected, gross(WageSignal(0., 0.)), gross(WageSignal(signal.slack, 0.)),
              gross(signal), q.price / old.price)
    return tuple(100 * log(b/a) for a, b in zip(levels[:-1], levels[1:], strict=True))


def price_attribution(run, p, labour, trace):
    """Aggregate the exact log attribution over the established rolling window."""
    steps = {t: price_steps(run, p, labour, t, signal=trace[t])
             for t in range(DATES.start-3, DATES.stop)}
    return {f"CPI_log_{name}": fmean(sum(steps[t-j][i] for j in range(4)) for t in DATES)
            for i, name in enumerate(TERMS)}


def _correlation(unused, excess):
    mean_u, mean_e = fmean(unused), fmean(excess)
    du = [u-mean_u for u in unused]
    de = [e-mean_e for e in excess]
    norm = sqrt(sum(u*u for u in du) * sum(e*e for e in de))
    return sum(u*e for u, e in zip(du, de, strict=True)) / norm if norm else None


def _window(rows):
    unused, excess, residual = zip(*(row[:3] for row in rows), strict=True)
    raw_energy = sum(e*e for e in excess)
    structural_energy = sum((e - STEADY_SLOPE*u)**2
                            for u, e in zip(unused, excess, strict=True))
    orthogonal_energy = sum(e*e for e in residual)
    result = dict(quarters=len(rows), unused_mean=fmean(unused), excess_mean=fmean(excess),
                  correlation=_correlation(unused, excess),
                  structural_residual_rms=sqrt(structural_energy / len(rows)),
                  orthogonal_residual_rms=sqrt(orthogonal_energy / len(rows)),
                  structural_stock_energy_removed=(1 - structural_energy / raw_energy
                                                   if raw_energy else None),
                  orthogonal_stock_energy_removed=(1 - orthogonal_energy / raw_energy
                                                   if raw_energy else None))
    for i, unit in enumerate(("wage_factor_pp", "price_log_pp"), 3):
        for key in (*VARIANTS, "structure_shared_inventory", "projection_shared_inventory"):
            result[f"{unit}_{key}"] = fmean(row[i][key] for row in rows)
    return result


def overlap(run, p, labour):
    """Summarize same-path signal overlap and report actual CPI attribution."""
    n = len(run.rows)
    if n not in (TRAINING.stop, DATES.stop) or len(run.states) != n:
        raise ValueError("expected a completed training or development calendar")
    projection = Projection()
    details = {}

    # Roll the estimator through all intervening quotes, with training updates
    # only. These within-path comparisons never replay feedback or re-fit p.
    for t in range(1, n):
        x = signals(run.rows[t-1], run.states[t-1])
        slope = projection.advance(t, x)
        if t not in TRAINING and t not in DATES:
            continue
        _, gross = _price_equation(run, p, labour, t)
        neutral = gross(WageSignal(0., 0.))
        choices = {key: adjustment(x, key, slope=slope) for key in VARIANTS}
        wages = {key: 100*(v.slack + v.inventory) for key, v in choices.items()}
        prices = {key: 100*log(gross(v)/neutral) for key, v in choices.items()}
        for scores in (wages, prices):
            scores["structure_shared_inventory"] = scores["raw"] - scores["structural"]
            scores["projection_shared_inventory"] = scores["raw"] - scores["orthogonal"]
        details[t] = (-x.slack, x.excess, x.excess + slope*x.slack, wages, prices)

    result = {"price_overlap_training_projection_slope": projection.slope}
    windows = (("training", TRAINING), ("development", DATES)) if n == DATES.stop else (
        ("training", TRAINING),)
    for label, dates in windows:
        result.update({f"price_overlap_{label}_{key}": value
                       for key, value in _window([details[t] for t in dates]).items()})

    if n == DATES.stop:
        trace = (None,)*n
        if hasattr(run, "details"):
            trace = (None, *(detail.wage_signal for detail in run.details[1:]))
        result.update(price_attribution(run, p, labour, trace))
    return result
