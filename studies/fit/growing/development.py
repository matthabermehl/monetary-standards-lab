"""Compare 19 dated Canadian observations with full simulated continuations.

Growth is nonannualized quarter-on-quarter percent change; inflation uses
quarterly CPI levels four quarters apart. C minus Y is a difference in
percentage points. Standard deviations use the sample denominator, n - 1.
Opposite signs exclude zero. Pearson correlation is undefined for a constant
series. Quantiles linearly interpolate order statistics across whole histories.

The sample is short and consecutive inflation observations share quarters.
Simulation ranges describe the supplied worlds at fixed settings; they
provide neither confidence intervals nor a forecast evaluation. Observed
national aggregates and simulated volumes and prices have different coverage.
"""
import csv
import math
from pathlib import Path
import statistics

from studies.fit.canada.panel import DATES
from studies.fit.origins.score import COLUMNS, SERIES


PERIODS = tuple((i, f"{1997 + i // 4}-Q{1 + i % 4}") for i in range(68, 91))
DEVELOPMENT = PERIODS[4:]
FIRST = {quarter: DATES[i - 70] for i, quarter in DEVELOPMENT}
SNAPSHOT = DATES[-1]


def growth_vintages(path):
    # The archive capture records consecutive issue dates and adds one new
    # reference quarter per issue. Check against its calendar before calling a
    # row first-published, so a missing issue cannot be filled by a revision.
    values = {}
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(COLUMNS):
            raise ValueError("invalid growth CSV columns")
        for row in reader:
            if row.keys() != set(COLUMNS) or None in row.values():
                raise ValueError("invalid growth CSV row")
            series, quarter, release, value = (row[key] for key in COLUMNS)
            if quarter not in FIRST:
                continue
            if series not in SERIES or release not in DATES or release < FIRST[quarter]:
                raise ValueError(f"invalid growth release chronology for {series} {quarter}")
            key = series, quarter, release
            if key in values:
                raise ValueError(f"duplicate growth observation for {series} {quarter} {release}")
            values[key] = value

    def series_at(series, releases):
        growth = []
        for _, quarter in DEVELOPMENT:
            release = releases[quarter]
            value = values.get((series, quarter, release))
            if not value:
                raise ValueError(f"missing growth for {series} {quarter} on {release}")
            rate = float(value)
            if not math.isfinite(rate):
                raise ValueError(f"non-finite growth for {series} {quarter} on {release}")
            growth.append(rate)
        return growth

    return (
        [series_at(series, FIRST) for series in SERIES],
        [series_at(series, dict.fromkeys(FIRST, SNAPSHOT)) for series in SERIES],
    )


def percent_change(level, prior):
    level, prior = float(level), float(prior)
    if not all(math.isfinite(v) and v > 0 for v in (level, prior)):
        raise ValueError("growth and inflation require finite, positive levels")
    return 100 * (level / prior - 1)


def moments(c, y, inflation=None):
    paired = list(zip(c, y, strict=True))
    changes = {"C": c, "Y": y, "C_minus_Y": [a - b for a, b in paired]}
    if inflation is not None:
        changes["inflation_4q"] = inflation
    result = {}
    for name, series in changes.items():
        result[f"{name}_mean"] = statistics.mean(series)
        result[f"{name}_sd"] = statistics.stdev(series)
    result["opposite_sign_frequency"] = sum(a < 0 < b or b < 0 < a for a, b in paired) / len(paired)
    result["C_Y_correlation"] = (
        statistics.correlation(c, y) if result["C_sd"] and result["Y_sd"] else None
    )
    return result


def simulated_moments(history):
    if len(history) <= DEVELOPMENT[-1][0]:
        raise ValueError("simulation must include opening 1997-Q1 through 2019-Q3")
    indices = [i for i, _ in DEVELOPMENT]
    c = [percent_change(history[i].consumption, history[i - 1].consumption) for i in indices]
    y = [percent_change(history[i].output, history[i - 1].output) for i in indices]
    inflation = [percent_change(history[i].price, history[i - 4].price) for i in indices]
    return moments(c, y, inflation)


def summarize(values):
    if not values:
        return dict(mean=None, p05=None, p50=None, p95=None, min=None, max=None, count=0)
    quantiles = statistics.quantiles(values, n=20, method="inclusive") if len(values) > 1 else values * 19
    return dict(mean=statistics.mean(values), p05=quantiles[0], p50=quantiles[9],
                p95=quantiles[18], min=min(values), max=max(values), count=len(values))


def development(growth_path: Path, prices: dict[str, float], histories) -> dict:
    """Return retrospective moments and simulated distributions by statistic."""
    first, snapshot = growth_vintages(growth_path)
    try:
        levels = [prices[quarter] for _, quarter in PERIODS]
    except KeyError as exc:
        raise ValueError(f"missing CPI level for {exc.args[0]}") from exc
    inflation = [percent_change(level, lag) for level, lag in zip(levels[4:], levels[:-4], strict=True)]
    observed = moments(*first, inflation)
    simulation = [simulated_moments(history) for history in histories]
    if not simulation:
        raise ValueError("development comparison needs at least one simulation history")
    summaries = {
        name: summarize([path[name] for path in simulation if path[name] is not None])
        for name in observed
    }
    differences = {
        name: summary["mean"] - observed[name]
        if summary["mean"] is not None and observed[name] is not None else None
        for name, summary in summaries.items()
    }
    return dict(
        window=[DEVELOPMENT[0][1], DEVELOPMENT[-1][1]],
        quarters=len(DEVELOPMENT), histories=len(simulation),
        first_release_days=FIRST.copy(), snapshot_day=SNAPSHOT,
        observed=observed, observed_november_2019=moments(*snapshot),
        simulated=summaries, simulated_mean_minus_observed=differences,
        method="Retrospective 19-quarter moments with overlapping year-over-year inflation. "
               "Empirical simulation ranges summarize whole paths at fixed settings.",
    )
