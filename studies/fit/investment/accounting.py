"""Exact model accounting for annual investment per worker, in percentage points."""
from math import isclose, log, log1p
from statistics import fmean


def contributions(history, labour, year, drift):
    """Change capacity first at last year's shares, then change investment intensity."""
    start = 4 * (year - 1997)
    now = range(start, start+4)
    workers = fmean(labour[i].workers for i in now)
    prior = fmean(labour[i-4].workers for i in now)
    opening = sum(history[i-4].investment for i in now) / prior
    result = dict(supply=0., drift=0., residual=0., hours=0., capital=0., share=0.)
    for i in now:
        a, b = history[i-4], history[i]
        sa, sb = a.investment / a.potential, b.investment / b.potential
        pa, pb = a.potential / prior, b.potential / workers
        # A logarithmic mean converts log factor changes to level contributions.
        weight = sa * (pa if pa == pb else (pb-pa) / log1p((pb-pa)/pa))
        normal = sum(log1p(labour[t].growth) for t in range(i-3, i+1))
        result["supply"] += weight * .75 * (normal - 4 * log1p(drift))
        result["drift"] += weight * .75 * 4 * log1p(drift)
        result["residual"] += weight * .75 * (log(b.efficiency / a.efficiency) - normal)
        result["hours"] += weight * .75 * log((labour[i].hours / labour[i-4].hours) * prior / workers)
        result["capital"] += weight * .25 * log((history[i-1].capital / history[i-5].capital) * prior / workers)
        result["share"] += pb * (sb-sa)
    closing = sum(history[i].investment for i in now) / workers
    if not isclose(sum(result.values()) / opening, closing / opening - 1, abs_tol=1e-10):
        raise ArithmeticError("annual investment contributions do not reconcile")
    return {key: 100 * value / opening for key, value in result.items()}
