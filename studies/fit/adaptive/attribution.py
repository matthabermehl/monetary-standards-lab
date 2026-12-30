"""Within-path accounting of the development discrepancies. No fitted coefficients."""
from math import log
from statistics import fmean

from studies.fit.growing.model import LOTS, WAGE_SHARE
from studies.fit.labour.metrics import DATES
from studies.fit.labour.supply import year_values
from studies.fit.network.allocation import KEYS


def contributions(opening, ending, workers_ratio):
    """Add industry changes per initial total, then include the denominator."""
    total = sum(opening)
    result = {"I_contribution_" + name: 100 * workers_ratio * (b-a) / total if total else None
              for name, a, b in zip(KEYS, opening, ending, strict=True)}
    result["I_contribution_workers"] = 100 * (workers_ratio - 1) if total else None
    return result


def observed(data, investment):
    def levels(year):
        return tuple(investment[k][str(year)] for k in KEYS)

    jobs = data["employment"]
    return contributions(levels(2014), levels(2016),
                         fmean(year_values(jobs, 2014)) / fmean(year_values(jobs, 2016)))


def price_steps(run, p, labour, t):
    """Rebuild CPI in log steps, adding unused capacity then materials on hand."""
    old, q = run.rows[t-1:t+1]
    before, now = run.states[t-1:t+1]
    if hasattr(now, "expected"):
        prediction = now.expected
    else:
        pressure = old.book.loan / (4 * old.book.reserves) - 1
        prediction = .2 * q.inflation_signal + .8 * (run.rows[0].inflation_signal - p.scarcity_response * pressure)
    expected = (1 + prediction) ** .25
    h = 1 + p.conversion_growth
    base = .7 * old.wage + .3 * old.quote * WAGE_SHARE * old.potential / (LOTS * labour[t-1].hours)
    productivity = q.potential / (LOTS * labour[t].hours)
    relative_cost = base / (old.quote * WAGE_SHARE * productivity)
    gap = old.produced / old.potential - 1
    excess = sum(n for n, active in zip(before.inventory, before.active, strict=True)
                 if active) / old.potential - .2

    def gross(utilization, stock):
        wage_factor = (h * expected + labour[t].growth + .6 * q.productivity_shock
                       + .025 * utilization - .003 * stock)
        return (1 - p.repricing) * expected + p.repricing * relative_cost * wage_factor / h

    levels = (1., expected, gross(0., 0.), gross(gap, 0.), gross(gap, excess), q.price / old.price)
    return tuple(100 * log(b/a) for a, b in zip(levels[:-1], levels[1:], strict=True))


def explain(run, p, labour):
    """Quarterly growth and rolling annual CPI, measured in 100 × log changes."""
    start, stop = DATES.start - 1, DATES.stop - 1
    a, b = run.rows[start], run.rows[stop]

    def growth(x, y):
        return 100 * log(y/x) / len(DATES)

    hours = .75 * growth(labour[start].hours, labour[stop].hours)
    efficiency = .75 * growth(a.efficiency, b.efficiency)
    fisher = growth(a.output/a.produced, b.output/b.produced)
    result = dict(Y_log_hours=hours, Y_log_efficiency=efficiency,
                  Y_log_capital_mix=growth(a.potential, b.potential) - hours - efficiency,
                  Y_log_utilization=growth(a.produced/a.potential, b.produced/b.potential),
                  Y_log_fisher=fisher,
                  gap_log_purchase_share=growth(a.purchases/a.produced, b.purchases/b.produced),
                  gap_log_conversion=growth(a.conversion, b.conversion), gap_log_fisher=-fisher)
    steps = {t: price_steps(run, p, labour, t) for t in range(DATES.start-3, DATES.stop)}
    for i, name in enumerate(("expected", "unit_cost", "slack", "inventory", "cost_shock_rounding")):
        result["CPI_log_" + name] = fmean(sum(steps[t-j][i] for j in range(4)) for t in DATES)

    def group(index):
        states = run.states[index:index+4]
        width = len(states[0].investment) // len(KEYS)
        return tuple(sum(sum(s.investment[j*width:(j+1)*width]) for s in states)
                     for j in range(len(KEYS)))

    jobs = fmean(q.workers for q in labour[68:72]) / fmean(q.workers for q in labour[76:80])
    result.update(contributions(group(68), group(76), jobs))
    return result
