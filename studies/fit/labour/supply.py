"""Build a common path from revised, lagged Canadian reference periods."""
from dataclasses import dataclass, replace
from math import isfinite, prod
from statistics import fmean

from studies.fit.growing.model import _open, fisher


def quarter(i):
    return f"{1997 + i // 4}Q{1 + i % 4}"


def year_values(series, year):
    return tuple(series[f"{year}Q{q}"] for q in range(1, 5))


@dataclass(frozen=True, slots=True)
class Labour:
    workers: float  # employed people relative to the opening quarter
    hours: float    # normal aggregate hours relative to the opening quarter
    growth: float   # quarterly efficiency change per normal hour, before innovations
    investment_factor: float = 1.  # multiplier on planned investment, neutral in the original replay

    def __post_init__(self):
        if not all(isfinite(x) and x > 0 for x in (self.workers, self.hours, 1 + self.growth,
                                                   self.investment_factor)):
            raise ValueError("invalid supply input")


def workforce(data, date):
    population = data["population"][date]
    active = population * data["participation"][date] / 100
    workers = data["employment"][date]
    if not 0 < workers <= active <= population:
        raise ValueError(f"inconsistent labour force at {date}")
    # The three factors reconstruct employment. None adds workers on top of it.
    return population, active / population, workers / active


def contribution(data, year, method):
    """Gross annual contribution to output, excluding hours and installed capital."""
    def ratio(key):
        return data[key][str(year)] / data[key][str(year - 1)]

    hours = year_values(data["hours"], year)
    prior = year_values(data["hours"], year - 1)
    h = sum(hours) / sum(prior)
    if method == "mfp":
        # Compensation-weighted labour input already contains hours.
        return ratio("mfp") * (ratio("labour_input") / h) ** .75
    if method == "per_hour":
        def hourly(y, weights):
            return fmean(year_values(data["productivity"], y), weights=weights)
        gain = hourly(year, hours) / hourly(year - 1, prior)
        return gain / (ratio("capital_services") / h) ** .25
    raise ValueError("unknown productivity measure")


def path(data, p, method="mfp", timing="lagged", *, horizon=90):
    if horizon not in (67, 70, 90) or (method == "centred" and horizon < 70):
        raise ValueError("expected training or development horizon")
    if timing not in ("lagged", "current_hours", "smooth_hours"):
        raise ValueError("unknown hours convention")
    if method not in ("mfp", "per_hour", "centred"):
        raise ValueError("unknown supply specification")
    # Exclude approximate real output growth already booked by the two-price
    # Fisher index. Freeze the basket at opening for every world and regime.
    start = _open(p)
    conversion = fisher(start.produced, start.purchases, start.produced, start.purchases,
                        1 + p.conversion_growth)
    annual = {y: contribution(data, y, "per_hour" if method == "per_hour" else "mfp")
              for y in range(1995, 1996 + horizon // 4)}

    def level(date):
        workers = prod(workforce(data, date))
        return workers, workers * data["hours"][date] / data["jobs"][date]

    def levels(i):
        if timing == "current_hours":
            return level(quarter(i))
        if timing == "smooth_hours":
            trailing = [level(quarter(j)) for j in range(i - 4, i)]
            return tuple(prod(x) ** .25 for x in zip(*trailing, strict=True))
        return level(quarter(i - 1))

    w0, h0 = levels(0)
    rows = []
    for i in range(horizon + 1):
        workers, hours = levels(i)
        annual_gain = annual[1997 + i // 4 - 2]
        growth = (annual_gain ** .25 / conversion) ** (1 / .75) - 1
        rows.append(Labour(workers / w0, hours / h0, growth))
    if method == "centred":
        # One constant restores the geometric growth of total effective labour
        # in the *training* sample, without erasing the observed time pattern.
        realized = rows[70].hours * prod(1 + row.growth for row in rows[1:71])
        scale = (1 + p.trend) / realized ** (1 / 70)
        rows = [replace(row, growth=scale * (1 + row.growth) - 1) for row in rows]
    return tuple(rows)
