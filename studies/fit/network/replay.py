"""Paired training checks, dated aggregate and annual industry comparisons."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean

from studies.fit.growing.development import percent_change, simulated_moments
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.growing.replay import check, summaries
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics, model as national
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.labour.supply import path, quarter, year_values
from . import fit, model
from .allocation import KEYS

HERE = Path(__file__).resolve().parent
YEARS = range(2014, 2019)


def flow_growth(current, previous):
    if not all(isfinite(x) and x >= 0 for x in (current, previous)):
        raise ValueError("invalid investment or loan level")
    if previous == 0:
        return None
    return percent_change(current, previous) if current else -100.


def changes(levels, prefix):
    result = {f"{prefix}_{y}": flow_growth(levels[y], levels[y-1]) for y in YEARS[1:]}
    result[f"{prefix}_2014_16"] = flow_growth(levels[2016], levels[2014])
    return result


def actuals(data, panel):
    result = changes({y: data["investment"][str(y)] / fmean(year_values(data["employment"], y))
                      for y in YEARS}, "I")
    for k in KEYS:
        result.update(changes({y: panel[k][str(y)] for y in YEARS}, k))
    result["extraction_share_2014"] = 100 * panel["extraction"]["2014"] / data["investment"]["2014"]
    return result


def denial_rate(proposed, backlog_change, denied):
    # New proposals minus postponements plus resubmissions reach the bank.
    requested = proposed - backlog_change
    if not 0 <= denied <= requested:
        raise ValueError("denied lots must be a subset of requested lots")
    return 100 * denied / requested if requested else None


def development(run, labour):
    out = simulated_moments(run.rows)
    ranges = {y: range(4*(y-1997), 4*(y-1996)) for y in YEARS}
    totals = {y: sum(run.rows[i].investment for i in span) for y, span in ranges.items()}
    out.update(changes({y: totals[y] / fmean(labour[i].workers for i in span)
                        for y, span in ranges.items()}, "I"))
    episode = run.rows[72:80]
    out.update(bank_rationing=float(any(q.funding.rationed for q in episode)),
               payroll_limited=float(any(q.short_production > 0 for q in episode)),
               lending_growth=flow_growth(run.rows[79].book.loan, run.rows[71].book.loan))
    if not isinstance(run, model.History):
        return out
    for j, k in enumerate(KEYS):
        amounts = {y: sum(run.states[i].investment[j] for i in span) for y, span in ranges.items()}
        out.update(changes(amounts, k))
        if j == 0:
            out["extraction_share_2014"] = 100 * amounts[2014] / totals[2014] if totals[2014] else None
    states = run.states[72:80]
    for key in ("proposed", "deferred", "released", "denied", "unfilled"):
        out[key] = sum(sum(getattr(q, key)) for q in states)
    out["backlog_change"] = sum(run.states[79].backlog) - sum(run.states[71].backlog)
    out["denial_frequency"] = float(out["denied"] > 0)
    out["outside_extraction_denied"] = sum(sum(q.denied[1:]) for q in states)
    out["investment_lots"] = totals[2015] + totals[2016]
    out["denial_pct"] = denial_rate(out["proposed"], out["backlog_change"], out["denied"])
    return out


@dataclass(frozen=True)
class Case:
    p: Parameters
    labour: tuple
    policy: model.Policy | None
    oil: tuple
    common: bool = False
    experiment: str | None = None

    def run(self, shocks):
        count = len(shocks)
        supply = self.labour[:count+1]
        if self.policy is None:
            return national.compare(shocks, self.p, supply, common=self.common)
        return model.compare(shocks, self.p, supply, self.policy, self.oil[:count], self.common, self.experiment)


def cases(data, prices, policy, selected, exposure):
    def make(rule, sector=None, timing="lagged", feed=prices):
        values = selected[rule]["parameters"]
        p = prior.config(values)
        labour = path(data, p, timing=timing)
        adjusted = response.adjust(labour, feed, exposure if sector is None else 0., values["drift"])
        return Case(p, adjusted, sector, model.prepare(sector, feed, 90) if sector else ())

    base = make("network", policy)
    flat = {k: prices[min(k, quarter(69))] for k in prices}
    return dict(aggregate=make("aggregate"), same_parameters=make("network"), network=base,
                no_suppliers=replace(base, policy=replace(policy, suppliers=False)),
                no_delay=replace(base, policy=replace(policy, delay=False)),
                no_credit=replace(base, policy=replace(policy, credit=False)),
                no_oil=replace(base, oil=(model.Oil(1., 1.),)*90),
                flat=make("network", policy, feed=flat),
                smooth_hours=make("network", policy, timing="smooth_hours"),
                common_prior=replace(base, common=True),
                pause_releases=replace(base, experiment="pause_releases"),
                exclude_releases=replace(base, experiment="exclude_releases"),
                episode_credit_off=replace(base, experiment="episode_credit_off"))


def evaluate(case, tapes, actual, training):
    records = {"F": {}, "B": {}}
    dated, log, failures, extended = [], [], [], []
    for world, tape in tapes.items():
        group = case.run(tape)
        missing = {arm: r.failure for arm, r in group.items() if r.failure}
        if missing:
            failure = dict(world=world, failures=missing)
            log.append(failure)
            failures.append(failure)
            continue
        for arm in records:
            run = group[arm]
            entry = dict(world=world, arm=arm)
            if training is not None:
                values = measures(run.rows[:fit.END+1], detail=False)
                if arm == "F":
                    entry["through_2014q3"] = measures(run.rows, detail=False)
                    extended.append(entry["through_2014q3"])
            else:
                values = development(run, case.labour)
                if arm == "F":
                    dated.append(metrics.trajectory(run.rows))
            records[arm][world] = values
            log.append(dict(**entry, metrics=values))
    result = dict(worlds=len(tapes), failures=failures, fixed_twins_equal=None if failures else True)
    if failures:
        return result, None, log
    for arm in records:
        result[arm] = summaries(list(records[arm].values()))
    result["B_minus_F"] = differences(records["B"], records["F"])
    if training is None:
        result["dated_errors"] = metrics.errors(dated, actual)
    else:
        result["checks"] = check(training, result["F"], len(tapes))
        longer = summaries(extended)
        result["through_2014q3"] = dict(F=longer, checks=check(actual, longer, len(tapes)))
    return result, records, log


def contrast(a, b):
    if a is None or b is None:
        return None
    paired = {}
    for arm in ("F", "B"):
        left, right = a[arm], b[arm]
        if left.keys() != right.keys():
            raise ValueError("different matched histories")
        # Exclude industry outcomes absent in the aggregate benchmark.
        subset = {w: {k: values[k] for k in right[w]} for w, values in left.items()}
        paired[arm] = differences(subset, right)
    return paired


def replay(task):
    law, configs, training, longer, actual = task
    early = {w: innovations(w, 70, law=law) for w in range(72001, 72129)}
    late = {w: innovations(w, 90, study=2, law=law) for w in range(73001, 73129)}
    results, records, log = {}, {}, []
    for name, case in configs.items():
        results[name] = {}
        for window, draws, target, train in (("training", early, longer, training),
                                              ("development", late, actual, None)):
            if train is not None and name not in fit.RULES:
                continue
            cell, rows, entries = evaluate(case, draws, target, train)
            log.append(dict(law=law, scenario=name, window=window))
            log.extend(entries)
            results[name][window] = cell
            if train is None:
                records[name] = rows
    base, common = records["network"], records["common_prior"]
    if base and common and base["F"] != common["F"]:
        raise ArithmeticError("fixed-base prior changed fiat")
    pairs = {key: contrast(base, control) for key, control in records.items() if key != "network"}
    return results, pairs, log


def compatible(saved, current):
    if isinstance(current, dict):
        return saved.keys() == current.keys() and all(compatible(saved[k], v) for k,v in current.items())
    if isinstance(current, (tuple, list)):
        return len(saved) == len(current) and all(compatible(a,b) for a,b in zip(saved, current))
    if isinstance(current, float):
        return isclose(saved, current, rel_tol=0., abs_tol=1e-10)
    return saved == current


def run(labour, external, network, wds, cpi, archive, jobs=1, calibration=HERE / "calibration.json"):
    data, prices, panel, policy, basis = fit.inputs(labour, external, network, wds, cpi)
    raw = calibration.read_bytes()
    fitted = json.loads(raw)
    selected = fitted.pop("fits")
    if not compatible(fitted, basis):
        raise ValueError("changed calibration data or design")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, panel))
    report = dict(scope="Retrospective paired industry diagnostic. No policy ranking.",
                  training=basis["training"], through_2014q3=longer, development=later,
                  calibration_sha256=sha256(raw).hexdigest(), specifications={}, paired={})
    tasks = []
    for law in prior.LAWS:
        for rule, key in (("aggregate", "exposure"), ("network", "slope")):
            if selected[law][rule]["exposure"] != fitted["response"][key]:
                raise ValueError("changed exposure")
        configs = cases(data, prices, policy, selected[law], fitted["response"]["exposure"])
        tasks.append((law, configs, basis["training"], longer, actual))
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for law, (cells, paired, log) in zip(prior.LAWS, pool.map(replay, tasks), strict=True):
            report["specifications"][law] = cells
            report["paired"][law] = paired
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")
    return report
