"""Exploratory firms-only fiat search on reference periods ending 2013 Q4."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import cache
from importlib import import_module
import json
from pathlib import Path

from studies.fit.growing.fit import DESIGN, DOMAINS, measures, targets
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior, response
from studies.fit.labour.supply import path, quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws, Structure, calibrate
from studies.fit.network import fit as network_fit, model as network_model

pre_event = network_fit.pre_event

DRAWS = Draws(tuple(range(81001, 81033)), tuple(range(81033, 81065)))
END = 67  # 2013 Q4, with an opening observation at 1997 Q1
RULES = ("firms",)


def inputs(labour, external, network, wds, cpi):
    data, prices, panel, policy, basis = network_fit.inputs(labour, external, network, wds, cpi)
    return data, prices, panel, policy, dict(basis, draws=asdict(DRAWS))


def search(task):
    model = import_module("studies.fit.firms.model")

    law, rule, observed, labour, prices, policy, exposure = task
    if rule != "firms":
        raise ValueError("only firms may be calibrated")
    if len(labour) != END+1 or max(prices) != quarter(END-1):
        raise ValueError("training input calendar mismatch")
    failures = []
    oil = network_model.prepare(policy, prices, END)

    @cache
    def tape(world):
        return innovations(world, END, law=law)

    @cache
    def supply(drift):
        return response.adjust(labour, prices, 0., drift)

    @cache
    def run(p, drift, world):
        args = ("F", tape(world), p, supply(drift))
        result = model.simulate(*args, policy, oil)
        if result.failure:
            failures.append(dict(parameters=asdict(p), drift=drift, world=world, reason=result.failure))
            return {}
        return measures(result.rows, detail=False)

    def candidate(name, values, world):
        return run(prior.config(values), values["drift"], world)

    report = calibrate((Structure(law, prior.BOUNDS),), targets(observed), candidate, DRAWS,
                       alternate_domain_weights={d: 2 if d == "C" else 1 for d in DOMAINS},
                       config=DESIGN)
    try:
        return prior.summarize(report, policy.slope, run.cache_info().misses, failures)
    except ValueError as error:
        if str(error) != "no complete search candidate":
            raise
        # An entirely failed search must still produce its archive, never a fitted setting.
        return (dict(exposure=policy.slope, paths=run.cache_info().misses,
                     failures=len(failures), searched=len(report.candidates), parameters=None,
                     diagnostic_only=True, selection_failure=str(error)),
                dict(fit=asdict(report), failures=failures))


def fit(labour, external, network, wds, cpi, archive, jobs=1):
    outside_repository(archive)
    data, prices, _, policy, result = inputs(labour, external, network, wds, cpi)
    supply = path(data, Parameters(), horizon=END)
    prior_prices = {k: v for k, v in prices.items() if k < quarter(END)}
    cases = [(law, rule) for law in prior.LAWS for rule in RULES]
    tasks = [(law, rule, result["training"], supply, prior_prices, policy, result["response"]["exposure"])
             for law, rule in cases]
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    result["fits"] = {law: {} for law in prior.LAWS}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (law, rule), (summary, full) in zip(cases, pool.map(search, tasks), strict=True):
            result["fits"][law][rule] = summary
            with (archive / f"{law}-{rule}.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def arguments(parser):
    for name in ("labour", "external", "network", "wds", "cpi", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
