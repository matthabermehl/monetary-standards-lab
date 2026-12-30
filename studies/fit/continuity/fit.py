"""Retrospective fiat calibration. Workers receive only training inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, fields, replace
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.growing.fit import DESIGN, DOMAINS, measures, targets
from studies.fit.growing.model import Parameters, innovations
from studies.fit.investment import fit as prior
from studies.fit.adaptive import conditions
from studies.fit.renewal import fit as renewal_fit, measurement
from studies.fit.renewal.fit import adjusted, config
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws, Structure, calibrate
from . import assets, model, savings, survey

DRAWS = Draws(tuple(range(111001, 111033)), tuple(range(111033, 111065)))
END = 67


def inputs(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity):
    data, prices, investment, policy, basis, panel, foreign, distress = renewal_fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal)
    deposits = savings.load(continuity / "savings")
    calibration = survey.calibrate_from_capture(continuity / "survey")
    opening = assets.opening_summary(assets.load_opening(continuity / "assets"))
    parts = [opening["opening_nominal"][key] for key in assets.COMPONENTS]
    fingerprints = {str(p.relative_to(continuity)): sha256(p.read_bytes()).hexdigest()
                    for folder in ("survey", "assets/opening")
                    for p in sorted((continuity / folder).glob("*.json")) if p.name != "capture.json"}
    evidence = dict(
        survey=dict(gain=calibration.gain, credibility=calibration.credibility,
                    **asdict(calibration)),
        savings={k: deposits[k] for k in ("rule", "sample", "training_summary", "fingerprints")},
        opening=opening, components=assets.COMPONENTS, weights=tuple(n/sum(parts) for n in parts),
        sources_sha256=fingerprints)
    return (data, prices, investment, policy, dict(basis, draws=asdict(DRAWS), continuity=evidence),
            panel, foreign, distress)


def design(policy, panel, basis):
    previous = renewal_fit.design(policy, panel, basis)
    spec = basis["continuity"]
    return model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                        gain=spec["survey"]["gain"], credibility=spec["survey"]["credibility"],
                        savings_rule=savings.SavingsRule(**spec["savings"]["rule"]),
                        asset_weights=tuple(spec["weights"]))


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


def search(law, pool, basis, labour, policy, signals, slope, jobs, *,
           draws_spec=DRAWS, engine_batch=batch):
    if len(labour) != END + 1 or len(signals) != END:
        raise ValueError("training input calendar mismatch")
    failures = []
    panels = {}

    def candidate(name, values, world):
        # The search requests a complete 32-world panel in ascending order.
        # Never prefetch a confirmation draw while evaluating a search draw.
        draws = draws_spec.search if world in draws_spec.search else draws_spec.replay
        key = (tuple(sorted(values.items())), draws)
        if key not in panels:
            p = config(values, basis)
            chunks = [(law, draws[len(draws)*i//jobs:len(draws)*(i+1)//jobs],
                       p, values["drift"], labour, policy, signals) for i in range(jobs)]
            rows = {}
            for group in pool.map(engine_batch, chunks):
                for seed, sample, reason in group:
                    rows[seed] = sample
                    if reason:
                        failures.append(dict(parameters=asdict(p),
                                             drift=values["drift"], world=seed, reason=reason))
            panels[key] = rows
        return panels[key][world]

    report = calibrate((Structure(law, prior.BOUNDS),), targets(basis["training"]), candidate, draws_spec,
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


def fit(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, archive, jobs=1):
    outside_repository(archive)
    data, prices, _, policy, result, panel, foreign, _ = inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity)
    p = replace(Parameters(), conversion_growth=result["renewal"]["measurement"]["conversion_growth"])
    supply = measurement.path(data, p, horizon=END)
    plan = design(policy, panel, result)
    signals = conditions.signals(policy, prices, foreign, result["adaptive"]["external"], END)
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    result["fits"] = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in prior.LAWS:
            summary, full = search(law, pool, result, supply, plan, signals, policy.slope, jobs)
            result["fits"][law] = {"continuity": summary}
            with (archive / f"{law}-continuity.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def arguments(parser):
    for name in ("labour", "external", "network", "wds", "cpi", "adaptive", "shares", "renewal", "continuity", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
