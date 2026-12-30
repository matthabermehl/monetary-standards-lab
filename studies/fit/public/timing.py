"""Business supply uses lagged hours. The reporting denominator uses the same year as I."""
from dataclasses import replace
from math import isfinite
from statistics import fmean

from studies.fit.continuity.assets import COMPONENTS
from studies.fit.labour.supply import quarter
from studies.fit.network.replay import YEARS, changes


def labour_path(data, inherited):
    hours = data["hours"]
    return tuple(replace(x, hours=hours[quarter(i-1)] / hours["1996Q4"])
                 for i, x in enumerate(inherited))


def annual_investment(allocations, employment):
    """Sum the quarter's realized installations. No current LFS value enters decisions."""
    levels = {key: {} for key in ("I", *("asset_" + k for k in COMPONENTS))}
    for year in YEARS:
        start = (year-1997)*4
        times = range(start, start+4)
        employment_levels = [employment[quarter(i)] for i in times]
        if any(not isfinite(n) or n <= 0 for n in employment_levels):
            raise ValueError("non-positive employment")
        workers = fmean(employment_levels)
        quarters = [allocations[i] for i in times]
        if any(not isfinite(lots) or lots < 0 for row in quarters for lots in row):
            raise ValueError("nonfinite or negative gross investment")
        quantities = [sum(values) for values in zip(*quarters, strict=True)]
        for key, lots in zip(COMPONENTS, quantities, strict=True):
            levels["asset_" + key][year] = lots / workers
        levels["I"][year] = sum(quantities) / workers
    return {k: v for name, series in levels.items() for k, v in changes(series, name).items()}
