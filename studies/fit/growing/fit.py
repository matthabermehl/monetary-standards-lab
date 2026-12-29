"""Retrospective aggregate search. Only the F arm is fitted."""
from dataclasses import asdict
from functools import cache
from statistics import correlation, fmean, stdev

from studies.fit.canada.panel import periods, quarter, training
from studies.fit.growing.development import moments, percent_change
from studies.fit.growing.model import Parameters, innovations, simulate
from studies.fit.search import Draws, Moment, Parameter, SearchConfig, Structure, calibrate

DOMAINS = ("C", "Y", "C_minus_Y", "inflation_4q")
KEYS = tuple(f"{domain}_{stat}" for domain in DOMAINS for stat in ("mean", "sd"))
PARAMETERS = (
    Parameter("trend", .0025, .0065),
    Parameter("technology_sd", .005, .012),
    Parameter("demand_sd", .001, .005),
    Parameter("cost_sd", .004, .010),
)
STRUCTURES = tuple(Structure(name, PARAMETERS) for name in ("uniform", "downturn"))
DRAWS = Draws(tuple(range(45001, 45033)), tuple(range(45033, 45065)))
DESIGN = SearchConfig(starts=3, search_steps=(.25, .125, .0625), profile_steps=(.25,),
                      profile_grid=(0., .5, 1.), jacobian_steps=(.04, .02, .01))


def describe(c, y, inflation):
    if len(c) != 70 or len(y) != 70 or len(inflation) != 67:
        raise ValueError("expected 70 quarterly and 67 annual changes")
    result = moments(c, y, inflation)
    for name, values in (("C", c), ("Y", y), ("inflation_4q", inflation)):
        for lag in ((1, 4) if name == "inflation_4q" else (1,)):
            x, z = values[:-lag], values[lag:]
            result[f"{name}_lag{lag}"] = correlation(x, z) if stdev(x) and stdev(z) else None
    return result


def observed(growth, prices):
    series = training(growth)
    dates = [quarter(day) for day in periods(count=71)]
    if set(dates) != prices.keys():
        raise ValueError("CPI must cover exactly 1997Q1 through 2014Q3")
    inflation = [percent_change(prices[t], prices[s]) for t, s in zip(dates[4:], dates[:-4], strict=True)]
    return describe(series["C"], series["Y"], inflation)


def measures(rows, detail=True):
    def changes(name, lag):
        return [percent_change(getattr(rows[i], name), getattr(rows[i - lag], name))
                for i in range(lag, len(rows))]

    panels = (changes("consumption", 1), changes("output", 1), changes("price", 4))
    if detail:
        return describe(*panels)
    c, y, pi = panels
    gap = [a - b for a, b in zip(c, y, strict=True)]
    return {f"{name}_{stat}": fn(values)
            for name, values in zip(DOMAINS, (c, y, gap, pi), strict=True)
            for stat, fn in (("mean", fmean), ("sd", stdev))}


def targets(data):
    return tuple(Moment(key, key.rsplit("_", 1)[0], "percentage points", data[key], .20, .10)
                 for key in KEYS)


def fit(data):
    failures = []

    @cache
    def tape(law, world):
        return innovations(world, 70, law=law)

    @cache
    def run(law, params, world):
        path = simulate("F", tape(law, world), params)
        if path.failure:
            failures.append(dict(law=law, world=world, parameters=asdict(params), reason=path.failure))
            return {}
        return measures(path.rows, detail=False)

    def evaluate(law, values, world):
        return run(law, Parameters(**values), world)

    report = calibrate(STRUCTURES, targets(data), evaluate, DRAWS,
                       alternate_domain_weights={k: 2 if k == "C" else 1 for k in DOMAINS},
                       config=DESIGN)
    return report, failures, run.cache_info().misses


def choose(candidates):
    # Fresh worlds can reject the minimum, never rank alternative settings.
    return min((row for row in candidates if row.search.admissible and row.replay
                and row.replay.admissible), key=lambda row: row.search.domain_equal, default=None)
