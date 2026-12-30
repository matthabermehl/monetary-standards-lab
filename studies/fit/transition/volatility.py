"""Where does training volatility arise at the selected fiat settings?"""
import argparse
from dataclasses import replace
import json
from math import isclose, prod
from pathlib import Path
from statistics import correlation, covariance, fmean, stdev, variance

from studies.fit.adaptive import conditions
from studies.fit.canada.panel import acquire, training
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Shock
from studies.fit.labour.supply import quarter
from studies.fit.renewal import measurement
from . import fit, model, replay


def decompose(paths):
    """Split average within-path sample variance into common and residual parts."""
    centre = tuple(map(fmean, zip(*paths, strict=True)))
    common = variance(centre)
    total = fmean(map(variance, paths))
    remainder = fmean(variance(v - mean for v, mean in zip(path, centre, strict=True))
                      for path in paths)
    if not isclose(common + remainder, total, abs_tol=1e-12):
        raise ArithmeticError("variance decomposition failed")
    return dict(mean_path_sd=stdev(centre), mean_sd=fmean(map(stdev, paths)),
                mean_variance=total, common_variance=common, residual_variance=remainder,
                common_fraction=common/total if total else None)


def household_path(run, labour):
    """Allocate each real growth change exactly to the two purchase baskets."""
    rows = run.rows
    if run.failure or len(rows) != fit.END + 1:
        raise ValueError("expected a complete training replay")
    low, high, consumption, gdp = [], [], [], []
    indexed_hours, indexed_efficiency = [], []
    exhausted = 0
    for t, q in enumerate(rows[1:], 1):
        a = rows[t-1]
        low.append(100*(q.low*q.conversion - a.low*a.conversion)/a.consumption)
        high.append(100*(q.high*q.conversion - a.high*a.conversion)/a.consumption)
        consumption.append(100*(q.consumption/a.consumption-1))
        gdp.append(100*(q.output/a.output-1))
        if abs(low[-1]+high[-1]-consumption[-1]) > 1e-10:
            raise ArithmeticError("group purchases do not add up")
        # Isolate the direct factor in the two unrounded order formulas.
        # Assign the hours-efficiency product equally to the two inputs.
        hours = labour[t].hours/labour[t-1].hours-1
        growth = labour[t].growth
        scale = 100*(q.conversion/a.conversion)**.5 * (.84*a.low+.88*a.high)/a.purchases
        indexed_hours.append(scale*hours*(1+growth/2))
        indexed_efficiency.append(scale*growth*(1+hours/2))
        exhausted += q.book.low - run.states[t].low_savings.locked < q.quote
    return dict(C=consumption, Y=gdp, low=low, high=high, exhausted=exhausted,
                indexed_hours=indexed_hours, indexed_efficiency=indexed_efficiency)


def statistics(paths):
    result = {name: decompose([row[name] for row in paths]) for name in ("C", "Y")}
    result["C_Y_correlation"] = fmean(correlation(row["C"], row["Y"]) for row in paths)
    for name in ("low", "high", "indexed_hours", "indexed_efficiency"):
        result[name+"_covariance"] = fmean(covariance(row[name], row["C"]) for row in paths)
    total = result["C"]["mean_variance"]
    result["indexed_fraction"] = ((result["indexed_hours_covariance"] +
                                   result["indexed_efficiency_covariance"])/total if total else None)
    result["low_cash_quarters"] = fmean(row["exhausted"] for row in paths)
    return result


def trace(case, law):
    paths, failures = [], {}
    for world, shocks in replay.tapes(law, True).items():
        run = model.simulate("F", shocks, case.p, case.labour, case.policy, case.oil)
        if run.failure:
            failures[world] = run.failure
        else:
            paths.append(household_path(run, case.labour))
    if failures:
        return dict(failures=failures, completed=len(paths))
    return dict(completed=len(paths), **statistics(paths))


def smooth(supply, *, hours=False, efficiency=False):
    """Retrospective paths preserving cumulative changes, for attribution only."""
    n = len(supply)-1
    step = prod(1+q.growth for q in supply[1:])**(1/n) - 1
    ratio = supply[-1].hours/supply[0].hours
    return (supply[0], *(replace(q, hours=supply[0].hours * ratio**(t/n) if hours else q.hours,
                                growth=step if efficiency else q.growth)
                         for t, q in enumerate(supply[1:], 1)))


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity,
        formation, transition, calibration):
    data, prices, _, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity,
        formation, transition)
    selections, sha, _ = replay.calibration_choices(calibration, basis)
    oil = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], fit.END)
    plan = fit.design(policy, panel, basis)
    observations, *_ = acquire(wds)
    historical = training(observations)
    c, y = (historical[k][:fit.END] for k in ("C", "Y"))
    if not all(isclose(stdev(path), basis["training"][key], abs_tol=1e-10)
               for key, path in (("C_sd", c), ("Y_sd", y))):
        raise ValueError("training volatility reference changed")
    out = dict(calibration_sha256=sha, first=quarter(1), last=quarter(fit.END),
               observed=dict(C_sd=stdev(c), Y_sd=stdev(y), C_Y_correlation=correlation(c, y)))
    for law, choices in selections.items():
        values = choices["transition"]["parameters"]
        p = fit.config(values, basis)
        supply = fit.adjusted(measurement.path(data, p, horizon=fit.END), values["drift"])
        case = replay.Case(p, supply, plan, oil)
        result = dict(full=trace(case, law))
        probes = dict(zero_shocks=(supply, plan),
                      zero_shocks_smooth_hours=(smooth(supply, hours=True), plan),
                      zero_shocks_smooth_efficiency=(smooth(supply, efficiency=True), plan),
                      zero_shocks_smooth_both=(smooth(supply, hours=True, efficiency=True), plan),
                      zero_shocks_no_fund=(supply, replace(plan, mortgage=False)))
        for key, (labour_path, policy_case) in probes.items():
            history = model.simulate("F", (Shock(),)*fit.END, p, labour_path, policy_case, oil)
            result[key] = (dict(failure=history.failure) if history.failure
                           else measures(history.rows, detail=False))
        out[law] = result
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labour", "external", "network", "wds", "cpi", "adaptive", "shares",
                 "renewal", "continuity", "formation", "transition", "calibration"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), indent=2, allow_nan=False))
