"""Run the frozen control, conditional paths and exploratory sensitivities."""
from dataclasses import replace
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from studies.fit.growing.development import simulated_moments
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.growing.replay import WORLDS, check, summaries
from . import capital, mfp, productivity, wages, workforce, metrics
from .model import compare
from .supply import Labour, path

SCENARIOS = ("legacy", "mfp", "per_hour", "centred", "no_residual", "one_price",
             "common_prior", "current_hours", "smooth_hours")
FROZEN = Path(__file__).resolve().parents[1] / "growing" / "report.json"


def inputs(directory):
    panel = {}
    fingerprints = {}
    for provider in (workforce, productivity, mfp, wages, capital):
        name = provider.__name__.split(".")[-1]
        folder = directory / name
        values = provider.load(folder)
        if panel.keys() & values.keys():
            raise ValueError("overlapping source columns")
        panel.update(values)
        fingerprints[name] = sha256((folder / "levels.json").read_bytes()).hexdigest()
    return panel, fingerprints


def settings(scenario, p, data):
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    if scenario == "legacy":
        return p, (Labour(1., 1., p.trend),) * 91
    if scenario == "no_residual":
        p = replace(p, technology_sd=0)
    if scenario == "one_price":
        p = replace(p, conversion_growth=0)
    method = scenario if scenario in ("per_hour", "centred") else "mfp"
    timing = scenario if scenario in ("current_hours", "smooth_hours") else "lagged"
    return p, path(data, p, method, timing)


def paired(records):
    return [{key: fixed[key] - fiat[key] for key in KEYS}
            for fiat, fixed in zip(records["F"], records["B"], strict=True)]


def evaluate(scenario, p, supply, tapes, actual, training, archive):
    rows = {"F": [], "B": []}
    paths, failures = [], []
    labour = supply[:71] if training else supply
    common = scenario in ("legacy", "common_prior")
    for world, tape in tapes.items():
        group = compare(tape, p, labour, common=common)
        missing = {arm: run.failure for arm, run in group.items() if run.failure}
        if missing:
            record = dict(world=world, failures=missing)
            failures.append(record)
            if archive is not None:
                archive.write(json.dumps(dict(scenario=scenario, **record)) + "\n")
            continue
        for arm in rows:
            history = group[arm].rows
            if training:
                values = measures(history, detail=False)
            else:
                values = simulated_moments(history)
                if scenario != "legacy":
                    values.update(metrics.simulated_benchmarks(history, labour))
                if arm == "F":
                    paths.append(metrics.trajectory(history))
            rows[arm].append(values)
            if archive is not None:
                archive.write(json.dumps(dict(scenario=scenario, world=world, arm=arm,
                                              metrics=values), allow_nan=False) + "\n")
    # compare() checks B and K including any failed prefixes. Only certify
    # equality over a full window if every history reached its endpoint.
    result = dict(worlds=len(tapes), failures=failures, fixed_twins_equal=None if failures else True)
    if failures:
        return result
    for arm in rows:
        result[arm] = summaries(rows[arm])
    result["B_minus_F"] = summaries(paired(rows))
    if training:
        result["checks"] = check(actual, result["F"], len(tapes))
    else:
        result["dated_errors"] = metrics.errors(paths, actual)
    return result


def verify_control(control, prior):
    reference = {"training": prior["replication"]["estimates"]["F"],
                 "development": prior["development"]["simulated"]}
    for window, expected in reference.items():
        if control[window]["failures"]:
            continue
        for key in KEYS:
            actual = control[window]["F"][key]["mean"]
            if not isclose(actual, expected[key]["mean"], rel_tol=0, abs_tol=1e-10):
                raise ArithmeticError(f"frozen {window} control changed for {key}")


def same_moments(current, reference):
    # Correlations and dispersions can differ by a last bit across Python builds.
    return current.keys() == reference.keys() and all(
        isclose(x, reference[key], rel_tol=0, abs_tol=1e-10) for key, x in current.items())


def run(directory, wds, cpi, archive=None):
    data, fingerprints = inputs(directory)
    train, development, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(train, reference["observations"]):
        raise ValueError("different training vintage")
    empirical = metrics.benchmarks(*(data[k] for k in
                                    ("real_wage", "productivity", "employment", "stock", "investment")))
    report = dict(scope="Revised conditional development replay. No policy ranking.",
                  levels_sha256=fingerprints, training=train, development=development,
                  benchmarks=empirical, matched_lag=metrics.matched_capital(data),
                  hours_log_points=metrics.decomposition(data),
                  specifications={})
    for law, prior in reference["specifications"].items():
        if not same_moments(development, prior["development"]["observed"]):
            raise ValueError("different development vintage")
        p = Parameters(**prior["parameters"])
        train_tapes = {w: innovations(w, 70, law=law) for w in WORLDS}
        later_tapes = {w: innovations(w, 90, study=2, law=law) for w in range(47001, 47129)}
        cases = {}
        for scenario in SCENARIOS:
            config, supply = settings(scenario, p, data)
            cases[scenario] = {}
            for window, tapes, targets in (("training", train_tapes, train),
                                            ("development", later_tapes, actual)):
                if archive is not None:
                    archive.write(json.dumps(dict(law=law, scenario=scenario, window=window)) + "\n")
                cases[scenario][window] = evaluate(scenario, config, supply, tapes, targets,
                                                    window == "training", archive)
        verify_control(cases["legacy"], prior)
        for window in ("training", "development"):
            principal = cases["mfp"][window]
            common = cases["common_prior"][window]
            if not (principal["failures"] or common["failures"]) and principal["F"] != common["F"]:
                raise ArithmeticError("fixed-base prior changed the fiat path")
        report["specifications"][law] = cases
    return report
