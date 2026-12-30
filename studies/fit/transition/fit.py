"""Retrospective fiat calibration. Workers receive only training inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, fields, replace
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.growing.fit import measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior
from studies.fit.adaptive import conditions
from studies.fit.renewal import measurement
from studies.fit.continuity import fit as shared_fit
from studies.fit.formation import fit as previous_fit
from studies.fit.renewal.fit import adjusted, config
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws
from . import capital, finance, household, model

DRAWS = Draws(tuple(range(131001, 131033)), tuple(range(131033, 131065)))
END = 67


def inputs(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition):
    data, prices, investment, policy, basis, panel, foreign, distress = previous_fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation)
    funds = finance.load(transition / "finance")
    accounts = household.load(transition / "household", continuity / "savings")
    rates = capital.load(transition / "capital")
    fingerprints = {str(p.relative_to(transition)): sha256(p.read_bytes()).hexdigest()
                    for p in sorted((transition / "capital").glob("*.json")) if p.name != "capture.json"}
    evidence = dict(finance=finance.basis_dict(funds), finance_summary=finance.summary(funds),
                    household={k: accounts[k] for k in ("rule", "training_summary", "fingerprints",
                                                       "savings_fingerprints")},
                    rates=list(rates), capital_sha256=fingerprints)
    return (data, prices, investment, policy, dict(basis, draws=asdict(DRAWS), transition=evidence),
            panel, foreign, distress)


def design(policy, panel, basis):
    previous = previous_fit.design(policy, panel, basis)
    spec = basis["transition"]
    return model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                        cash_data=finance.basis_from_dict(spec["finance"]),
                        account_rule=household.HouseholdRule(**spec["household"]["rule"]),
                        wear_rates=tuple(spec["rates"]))


@cache
def tape(law, world):
    return innovations(world, END, law=law)


def batch(task):
    law, worlds, p, drift, labour, policy, signals = task
    supply = adjusted(labour, drift)
    results = []
    for world in worlds:
        result = model.simulate("F", tape(law, world), p, supply, policy, signals)
        sample = {} if result.failure else measures(result.rows, detail=False)
        results.append((world, sample, result.failure))
    return results


def search(law, pool, basis, labour, policy, signals, slope, jobs):
    return shared_fit.search(law, pool, basis, labour, policy, signals, slope, jobs,
                               draws_spec=DRAWS, engine_batch=batch)


def fit(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition, archive, jobs=1):
    outside_repository(archive)
    data, prices, _, policy, result, panel, foreign, _ = inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition)
    p = replace(Parameters(), conversion_growth=result["renewal"]["measurement"]["conversion_growth"])
    supply = measurement.path(data, p, horizon=END)
    plan = design(policy, panel, result)
    signals = conditions.signals(policy, prices, foreign, result["adaptive"]["external"], END)
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    result["fits"] = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in prior.LAWS:
            summary, full = search(law, pool, result, supply, plan, signals, policy.slope, jobs)
            result["fits"][law] = {"transition": summary}
            with (archive / f"{law}-transition.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def arguments(parser):
    for name in ("labour", "external", "network", "wds", "cpi", "adaptive", "shares", "renewal", "continuity", "formation", "transition", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
