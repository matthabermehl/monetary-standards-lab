"""Dated first-release comparisons and supplementary development benchmarks."""
from math import log, sqrt
from statistics import fmean

from studies.fit.canada.panel import acquire
from studies.fit.cpi.archive import training_levels, development_levels
from studies.fit.growing.development import (
    FIRST, PERIODS, moments, percent_change as change,
)
from studies.fit.growing.fit import observed, DOMAINS
from .supply import quarter, workforce, year_values

DATES = range(72, 91)
YEARS = range(2014, 2019)


def series(c, y, pi):
    gap = [a - b for a, b in zip(c, y, strict=True)]
    if len(c) != len(DATES) or len(pi) != len(DATES):
        raise ValueError("incomplete development sample")
    return dict(zip(DOMAINS, (c, y, gap, pi), strict=True))


def history(wds, cpi):
    rows, _, _ = acquire(wds)
    train = observed(rows, training_levels(cpi))
    initial = {(name, date): float(value) for name, date, vintage, value in rows
               if date in FIRST and vintage == FIRST[date]}
    if len(initial) != 2 * len(DATES):
        raise ValueError("incomplete first-release growth")
    c, y = ([initial[name, q] for q in FIRST] for name in ("C", "Y"))
    prices = development_levels(cpi)
    levels = [prices[date] for _, date in PERIODS]
    pi = [change(levels[i], levels[i - 4]) for i in range(4, len(levels))]
    return train, moments(c, y, pi), series(c, y, pi)


def trajectory(rows):
    def rates(key, lag):
        return [change(getattr(rows[i], key), getattr(rows[i - lag], key)) for i in DATES]
    return series(rates("consumption", 1), rates("output", 1), rates("price", 4))


def errors(paths, actual):
    result = {}
    for key in DOMAINS:
        predicted = [fmean(values) for values in zip(*(p[key] for p in paths), strict=True)]
        residuals = [a - b for a, b in zip(predicted, actual[key], strict=True)]
        result[key] = dict(quarterly_mean_path=predicted, bias=fmean(residuals),
                           mae=fmean(map(abs, residuals)), rmse=sqrt(fmean(x*x for x in residuals)))
    return result


def benchmarks(real_wage, productivity, employment, stock, investment):
    """Mean of year-over-year changes. Annual flow and year-end stock stay distinct."""
    def annual_quarterly(values):
        return fmean(change(values[quarter(i)], values[quarter(i-4)]) for i in DATES)

    def annual_per_worker(values):
        ratios = [values[str(y)] / fmean(year_values(employment, y)) for y in YEARS]
        return fmean(change(b, a) for a, b in zip(ratios, ratios[1:]))

    return dict(real_hourly_pay=annual_quarterly(real_wage),
                output_per_hour=annual_quarterly(productivity),
                stock_per_worker=annual_per_worker(stock),
                investment_per_worker=annual_per_worker(investment))


def matched_capital(data):
    """Move only the Canadian employment denominator to the model's reference lag."""
    lagged = {quarter(i): data["employment"][quarter(i-1)] for i in range(68, 88)}
    values = benchmarks(data["real_wage"], data["productivity"], lagged,
                        data["stock"], data["investment"])
    return {key: values[key] for key in ("stock_per_worker", "investment_per_worker")}


def simulated_benchmarks(rows, labour):
    wages, output, workers, stock, investment = {}, {}, {}, {}, {}
    for i in range(68, 91):
        row = rows[i]
        wages[quarter(i)] = row.wage / row.price
        # Hours used vary with actual production relative to capacity.
        used = labour[i].hours * row.produced / row.potential
        output[quarter(i)] = row.output / used
        workers[quarter(i)] = labour[i].workers
        if i % 4 == 3:
            year = str(1997 + i // 4)
            stock[year] = row.capital
            investment[year] = sum(r.investment for r in rows[i-3:i+1])
    return benchmarks(wages, output, workers, stock, investment)


def decomposition(data):
    """Approximate annualized log contributions to changes in normal hours."""

    def components(i):
        q = quarter(i - 1)
        return (*workforce(data, q), data["hours"][q] / data["jobs"][q])

    result = {}
    for window, a, b in (("training", 0, 70), ("development", 71, 90)):
        keys = ("population", "participation", "employment_share", "hours_per_job")
        result[window] = {k: 400 * log(y / x) / (b - a)
                          for k, x, y in zip(keys, components(a), components(b), strict=True)}
    return result
