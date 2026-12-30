"""Frozen pre-2014 exposure estimates and conditional external planning inputs."""
from dataclasses import dataclass
from math import exp, isfinite, log
from statistics import fmean

from studies.fit.labour.supply import quarter
from studies.fit.network.allocation import KEYS
from studies.fit.network.model import prepare
from .market import expand


@dataclass(frozen=True, slots=True)
class Balance:
    cash: float
    debt: float
    margin: float
    coverage: float

    def __post_init__(self):
        if any(x is None or not isfinite(x) or x <= 0
               for x in (self.cash, self.debt, self.margin, self.coverage)):
            raise ValueError("unsupported training ratios")


@dataclass(frozen=True, slots=True)
class Design:
    weights: tuple
    matrix: tuple
    initial_matrix: tuple
    sensitivity: tuple
    equipment: tuple
    funds: tuple
    heterogeneous: bool
    adaptive: bool
    measured: bool


def design(policy, funds, *, heterogeneous=True, adaptive=True, measured=True):
    if len(funds) != len(KEYS):
        raise ValueError("missing industry funding profile")
    w = tuple(amount * size for amount in policy.weights for size in (4, 1))
    sensitivity = tuple(x for x in policy.sensitivity for _ in range(2))
    equipment = tuple(row[2] / sum(row) for row in policy.matrix for _ in range(2))
    return Design(w, expand(policy.matrix, concentrated=heterogeneous), expand(policy.matrix), sensitivity,
                  equipment, funds, heterogeneous, adaptive, measured)


def profiles(panel):
    """Q4 stock divided by average quarterly flow, not annual revenue."""
    result = []
    for name in KEYS:
        record = panel["training_summary"][name if name != "other" else "nonfinancial"]
        if (record["first"], record["last"], record["years"]) != ("1999", "2013", 15):
            raise ValueError("unexpected financial window")
        m = record["median"]
        for field in ("cash_to_revenue", "borrowings_to_revenue", "operating_margin", "interest_coverage"):
            if m.get(field) is None:
                raise ValueError(f"missing training ratio {field} for {name}")
        result.append(Balance(4*m["cash_to_revenue"], 4*m["borrowings_to_revenue"],
                              m["operating_margin"], m["interest_coverage"]))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class Signal:
    impulse: float = 1.
    collateral: float = 1.
    demand: float = 1.
    equipment_change: float = 0.


def external_basis(trade):
    dates = [quarter(i) for i in range(68)]
    exports = trade["exports_real"]
    return dict(export_share=fmean(trade["export_share"][q] for q in dates),
                export_growth=fmean(log(exports[quarter(i)] / exports[quarter(i-4)])
                                    for i in range(68)))


def signals(policy, prices, trade, basis, horizon, *, exports=True, fx=True, equipment=True):
    """Translate WTI before applying the original slope. No spot Bitcoin series."""
    local = {k: v * trade["cad_per_usd"][k] if fx else v
             for k, v in prices.items() if k < quarter(horizon)}
    oil = prepare(policy, local, horizon)
    values, costs = trade["exports_real"], trade["equipment_relative_price"]
    output = []
    for t, crude in enumerate(oil, 1):
        now, year, previous = quarter(t-1), quarter(t-5), quarter(t-2)
        growth = log(values[now] / values[year])
        demand = exp(basis["export_share"] * (growth - basis["export_growth"]) / 4) if exports else 1.
        change = log(costs[now] / costs[previous]) if equipment else 0.
        output.append(Signal(crude.impulse, crude.collateral, demand, change))
    return tuple(output)
