"""Recalibrate fiat under two industry rules using reference periods through 2013."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.canada.panel import acquire, training, periods, quarter as date_key
from studies.fit.cpi.archive import training_levels
from studies.fit.growing.development import moments, percent_change
from studies.fit.growing.fit import DESIGN, DOMAINS, measures, targets
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior, response
from studies.fit.labour import model as national
from studies.fit.labour.supply import path, quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws, Structure, calibrate
from . import history, suppliers, model

DRAWS = Draws(tuple(range(71001, 71033)), tuple(range(71033, 71065)))
END = 67  # 2013 Q4, with an opening observation at 1997 Q1
RULES = ("aggregate", "network")


def pre_event(growth, prices):
    c, y = (growth[k][:END] for k in ("C", "Y"))
    if len(c) != END or len(y) != END:
        raise ValueError("missing pre-2014 growth")
    levels = [prices[date_key(t)] for t in periods(count=END+1)]
    annual = [percent_change(levels[i], levels[i-4]) for i in range(4, END+1)]
    return moments(c, y, annual)


def inputs(labour, external, network, wds, cpi):
    data, sectors, prices, hashes = prior.sources(labour, external)
    panel = history.load(network / "history")
    weights = suppliers.purchases(network / "suppliers")
    for folder in ("history", "suppliers"):
        hashes[folder] = sha256((network / folder / "levels.json").read_bytes()).hexdigest()
    if (panel["extraction"] != sectors["extraction"]
            or any(sum(s[y] for s in panel.values()) != total for y, total in sectors["total"].items())):
        raise ValueError("inconsistent investment histories")
    for k, series in panel.items():
        if sum(weights[k].values()) != sum(series[str(y)] for y in range(1997, 2014)):
            raise ValueError("inconsistent buyer totals")
    growth, _, _ = acquire(wds)
    observed = pre_event(training(growth), training_levels(cpi))
    oil = response.estimate(sectors, prices)
    policy = model.estimate(panel, weights, oil["slope"])
    return data, prices, panel, policy, dict(
        through=quarter(END), training=observed, levels_sha256=hashes,
        policy=asdict(policy), order=model.KEYS, response=oil,
        draws=asdict(DRAWS), design=asdict(DESIGN), bounds=[asdict(b) for b in prior.BOUNDS])


def search(task):
    law, rule, observed, labour, prices, policy, exposure = task
    if len(labour) != END+1 or max(prices) != quarter(END-1):
        raise ValueError("training input calendar mismatch")
    failures = []
    aggregate = rule == "aggregate"
    oil = model.prepare(policy, prices, END)

    @cache
    def tape(world):
        return innovations(world, END, law=law)

    @cache
    def supply(drift):
        return response.adjust(labour, prices, exposure if aggregate else 0., drift)

    @cache
    def run(p, drift, world):
        args = ("F", tape(world), p, supply(drift))
        result = national.simulate(*args) if aggregate else model.simulate(*args, policy, oil)
        if result.failure:
            failures.append(dict(parameters=asdict(p), drift=drift, world=world, reason=result.failure))
            return {}
        return measures(result.rows, detail=False)

    def candidate(name, values, world):
        return run(prior.config(values), values["drift"], world)

    report = calibrate((Structure(law, prior.BOUNDS),), targets(observed), candidate, DRAWS,
                       alternate_domain_weights={d: 2 if d == "C" else 1 for d in DOMAINS},
                       config=DESIGN)
    return prior.summarize(report, exposure if aggregate else policy.slope, run.cache_info().misses, failures)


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
