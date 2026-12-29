"""Training association for an oil-sensitive investment planning rule."""
from dataclasses import replace
from math import exp, log
from statistics import fmean, linear_regression

from studies.fit.labour.supply import quarter


def signal(prices, i):
    """Log geometric mean of the four preceding quarterly WTI observations."""
    return fmean(log(prices[quarter(t)]) for t in range(i - 4, i))


def estimate(sectors, prices):
    """Fixed-share approximation to an investment response, conditional on proxies."""
    ratios, exposure, shares = [], [], []
    years = range(1997, 2014)
    for year in years:
        key = str(year)
        x, other = sectors["extraction"][key], sectors["other"][key]
        shares.append(x / sectors["total"][key])
        ratios.append(log(x / other))
        exposure.append(fmean(signal(prices, (year - 1997)*4 + q) for q in range(4)))

    def changes(levels):
        return [b-a for a, b in zip(levels, levels[1:])]

    dx, dy = changes(exposure), changes(ratios)
    if max(dx) == min(dx):
        raise ValueError("unidentified price response")
    slope, intercept = linear_regression(dx, dy)
    share = fmean(shares)
    omitted = {str(y): linear_regression(dx[:i] + dx[i+1:], dy[:i] + dy[i+1:]).slope
               for i, y in enumerate(years[1:])}
    return dict(first_change=1998, last_change=2013, n=len(dx), slope=slope, intercept=intercept,
                share=share, exposure=share * slope, omit_year=omitted)


def adjust(labour, prices, exposure, drift):
    """Planning signal only. All investment must still be produced and paid for."""
    if not exposure and not drift:
        return labour
    rows = [labour[0]]
    previous = signal(prices, 0) if exposure else 0.
    for i, row in enumerate(labour[1:], 1):
        current = signal(prices, i) if exposure else 0.
        rows.append(replace(row, growth=row.growth + (1 + row.growth) * drift,
                            investment_factor=exp(exposure * (current - previous))))
        previous = current
    return tuple(rows)
