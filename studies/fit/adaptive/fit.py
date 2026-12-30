"""Retrospective fiat calibration. Workers receive only training inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.growing.fit import DESIGN, DOMAINS, measures, targets
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior, response
from studies.fit.labour.supply import path
from studies.fit.labour.wds import outside_repository
from studies.fit.network import fit as network_fit
from studies.fit.search import Draws, Structure, calibrate
from . import conditions, finance, insolvency, model, trade

DRAWS = Draws(tuple(range(91001, 91033)), tuple(range(91033, 91065)))
END = 67


def inputs(labour, external, network, wds, cpi, adaptive):
    data, prices, investment, policy, basis = network_fit.inputs(labour, external, network, wds, cpi)
    panel = finance.load(adaptive / "finance")
    foreign = trade.load(adaptive / "trade")
    distress = insolvency.load(adaptive / "insolvency")
    hashes = {name: sha256((adaptive / name).read_bytes()).hexdigest() for name in
              ("finance/levels.json", "trade/levels.json", "trade/fx_old.json",
               "trade/fx_new.json", "insolvency/source-slice.json")}
    new = dict(external=conditions.external_basis(foreign), levels_sha256=hashes,
               profiles=[asdict(f) for f in conditions.profiles(panel)])
    return (data, prices, investment, policy, dict(basis, draws=asdict(DRAWS), adaptive=new),
            panel, foreign, distress)


@cache
def tape(law, world):
    return innovations(world, END, law=law)


@cache
def adjusted(labour, drift):
    return response.adjust(labour, {}, 0., drift)


def batch(task):
    law, worlds, values, labour, policy, signals = task
    p = prior.config(values)
    supply = adjusted(labour, values["drift"])
    results = []
    for world in worlds:
        result = model.simulate("F", tape(law, world), p, supply, policy, signals)
        sample = {} if result.failure else measures(result.rows, detail=False)
        results.append((world, sample, result.failure))
    return results


def search(law, pool, observed, labour, policy, signals, slope):
    if len(labour) != END + 1 or len(signals) != END:
        raise ValueError("training input calendar mismatch")
    failures = []
    panels = {}

    def candidate(name, values, world):
        # The search requests a complete 32-world panel in ascending order.
        # Never prefetch a confirmation draw while evaluating a search draw.
        draws = DRAWS.search if world in DRAWS.search else DRAWS.replay
        key = (tuple(sorted(values.items())), draws)
        if key not in panels:
            chunks = [(law, draws[i:i+4], values, labour, policy, signals)
                      for i in range(0, len(draws), 4)]
            rows = {}
            for group in pool.map(batch, chunks):
                for seed, sample, reason in group:
                    rows[seed] = sample
                    if reason:
                        failures.append(dict(parameters=asdict(prior.config(values)),
                                             drift=values["drift"], world=seed, reason=reason))
            panels[key] = rows
        return panels[key][world]

    report = calibrate((Structure(law, prior.BOUNDS),), targets(observed), candidate, DRAWS,
                       alternate_domain_weights={d: 2 if d == "C" else 1 for d in DOMAINS},
                       config=DESIGN)
    paths = sum(map(len, panels.values()))
    try:
        return prior.summarize(report, slope, paths, failures)
    except ValueError as error:
        if str(error) != "no complete search candidate":
            raise
        return (dict(exposure=slope, paths=paths, failures=len(failures),
                     searched=len(report.candidates), parameters=None, diagnostic_only=True,
                     selection_failure=str(error)), dict(fit=asdict(report), failures=failures))


def fit(labour, external, network, wds, cpi, adaptive, archive, jobs=1):
    outside_repository(archive)
    data, prices, _, policy, result, panel, foreign, _ = inputs(
        labour, external, network, wds, cpi, adaptive)
    supply = tuple(path(data, Parameters(), horizon=END))
    design = conditions.design(policy, conditions.profiles(panel))
    signals = conditions.signals(policy, prices, foreign, result["adaptive"]["external"], END)
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    result["fits"] = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in prior.LAWS:
            summary, full = search(law, pool, result["training"], supply, design, signals, policy.slope)
            result["fits"][law] = {"adaptive": summary}
            with (archive / f"{law}-adaptive.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def arguments(parser):
    for name in ("labour", "external", "network", "wds", "cpi", "adaptive", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
