"""Retrospective fiat calibration. Workers receive only training inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, fields, replace
from functools import cache
import json
from pathlib import Path

from studies.fit.growing.fit import measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior
from studies.fit.adaptive import conditions
from studies.fit.renewal import measurement
from studies.fit.continuity import fit as shared_fit
from studies.fit.transition import fit as previous_fit, household, model as engine
from studies.fit.renewal.fit import adjusted, config
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws
from . import demography, model, observed, volume

DRAWS = Draws(tuple(range(141001, 141033)), tuple(range(141033, 141065)))
END = 67


def inputs(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity,
           formation, transition, housing):
    data, prices, investment, policy, basis, panel, foreign, distress = previous_fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition)
    opening = household.load(transition / "household", continuity / "savings")["quarterly"]["1997-Q1"]
    cities = observed.load(housing / "observed")["training"]["markets"]
    census = demography.load(housing / "demography")
    spec = dict(population=[asdict(point) for point in census[:END+1]],
                vacancy=[cities[key]["opening_vacancy_rate"] for key in ("vancouver", "toronto", "canada")],
                land_ratio=opening["land_under_dwellings"]/opening["dwellings"],
                quarterly_spending_CAD=opening["spending"]*1_000_000)
    return (data, prices, investment, policy, dict(basis, housing=spec, draws=asdict(DRAWS)),
            panel, foreign, distress)


def design(policy, panel, basis, *, development=None):
    previous = previous_fit.design(policy, panel, basis)
    spec = basis["housing"]
    census = tuple(demography.Population(**x) for x in spec["population"])
    if development is not None:
        if development[:END+1] != census or len(development) != 91:
            raise ValueError("changed population panel")
        census = development
    # Opening spending scale in physical lots. Annual tuition divided over four
    # quarters, with a domestic living-services allowance of half the fee.
    return model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                        census=census, vacancy=tuple(spec["vacancy"]), land_ratio=spec["land_ratio"],
                        education_scale=580_000*1.5/(4*spec["quarterly_spending_CAD"]))


@cache
def tape(law, world):
    return innovations(world, END, law=law)


def batch(task):
    law, worlds, p, drift, labour, policy, signals = task
    supply = adjusted(labour, drift)
    results = []
    for world in worlds:
        result = engine.simulate("F", tape(law, world), p, supply, policy, signals, extension=model)
        sample = {} if result.failure else measures(volume.measure(result.rows, result.details), detail=False)
        results.append((world, sample, result.failure))
    return results


def search(law, pool, basis, labour, policy, signals, slope, jobs):
    return shared_fit.search(law, pool, basis, labour, policy, signals, slope, jobs,
                               draws_spec=DRAWS, engine_batch=batch)


def fit(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition, housing, archive, jobs=1):
    outside_repository(archive)
    data, prices, _, policy, result, panel, foreign, _ = inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition, housing)
    p = replace(Parameters(), conversion_growth=result["renewal"]["measurement"]["conversion_growth"])
    supply = measurement.path(data, p, horizon=END)
    plan = design(policy, panel, result)
    signals = conditions.signals(policy, prices, foreign, result["adaptive"]["external"], END)
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    result["fits"] = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in prior.LAWS:
            summary, full = search(law, pool, result, supply, plan, signals, policy.slope, jobs)
            result["fits"][law] = {"housing": summary}
            with (archive / f"{law}-housing.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def arguments(parser):
    for name in ("labour", "external", "network", "wds", "cpi", "adaptive", "shares", "renewal", "continuity", "formation", "transition", "housing", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
