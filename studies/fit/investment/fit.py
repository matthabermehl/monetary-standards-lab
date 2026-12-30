"""Fit four fiat specifications on training observations and archive every proposal."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.canada.panel import acquire
from studies.fit.cpi.archive import training_levels
from studies.fit.growing.fit import DESIGN, DOMAINS, choose, measures, observed, targets
from studies.fit.growing.model import Parameters, innovations
from studies.fit.labour.model import simulate
from studies.fit.labour.replay import inputs
from studies.fit.labour.supply import path, quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.search import Draws, Parameter, Structure, calibrate
from . import oil, sectors
from .response import adjust, estimate

DRAWS = Draws(tuple(range(61001, 61033)), tuple(range(61033, 61065)))
BOUNDS = (Parameter("drift", -.002, .006), Parameter("technology_sd", 0., .012),
          Parameter("demand_sd", 0., .006), Parameter("cost_sd", 0., .012))
LAWS = ("uniform", "downturn")
CHANNELS = ("without_oil", "with_oil")


def sources(labour, external):
    data, hashes = inputs(labour)
    industry = sectors.load(external / "sectors")
    if data["investment"] != industry["total"]:
        raise ValueError("industry total differs from original investment series")
    prices = oil.load(external / "oil")["oil"]
    for name, filename in (("sectors", "levels.json"), ("oil", "levels.csv")):
        hashes[name] = sha256((external / name / filename).read_bytes()).hexdigest()
    return data, industry, prices, hashes


def select(candidates):
    accepted = choose(candidates)
    if accepted is not None:
        return accepted
    # Preserve an unsuccessful model as a diagnostic. Never rank on the replay.
    valid = [item for item in candidates if item.search.domain_equal is not None]
    if not valid:
        raise ValueError("no complete search candidate")
    return min(valid, key=lambda item: item.search.domain_equal)


def config(values):
    if (values.keys() != {b.name for b in BOUNDS}
            or not all(b.lower <= values[b.name] <= b.upper for b in BOUNDS)):
        raise ValueError("parameters outside investment search design")
    return replace(Parameters(), **{k: v for k, v in values.items() if k != "drift"})


def fit(job):
    law, exposure, outcomes, labour, prices = job
    if len(labour) != 71:
        raise ValueError("training requires exactly 70 transitions")
    failures = []

    @cache
    def tape(world):
        return innovations(world, 70, law=law)

    @cache
    def supply(drift):
        return adjust(labour, prices, exposure, drift)

    @cache
    def run(p, drift, world):
        history = simulate("F", tape(world), p, supply(drift))
        if history.failure:
            failures.append(dict(parameters=asdict(p), drift=drift, world=world, reason=history.failure))
            return {}
        return measures(history.rows, detail=False)

    def simulate_candidate(name, values, world):
        return run(config(values), values["drift"], world)

    report = calibrate((Structure(law, BOUNDS),), targets(outcomes), simulate_candidate, DRAWS,
                       alternate_domain_weights={d: 2 if d == "C" else 1 for d in DOMAINS},
                       config=DESIGN)
    return summarize(report, exposure, run.cache_info().misses, failures)


def summarize(report, exposure, paths, failures):
    chosen = select(report.candidates)
    summary = dict(exposure=exposure, paths=paths, failures=len(failures),
                   searched=len(report.candidates), recheck_status=report.status,
                   recheck_limits=report.identification_limits,
                   selected_passes_search=chosen.search.admissible,
                   selected_passes_recheck=chosen.replay.admissible,
                   diagnostic_only=not (chosen.search.admissible and chosen.replay.admissible),
                   admissible=sum(bool(c.search.admissible and c.replay and c.replay.admissible)
                                  for c in report.candidates),
                   parameters=chosen.parameters, search_loss=chosen.search.domain_equal,
                   recheck_loss=chosen.replay.domain_equal,
                   diagnostics=[asdict(item) for item in report.diagnostics])
    return summary, dict(fit=asdict(report), failures=failures)


def calibrations(labour, external, wds, cpi, archive, jobs=1, hours="lagged"):
    outside_repository(archive)
    data, industry, prices, hashes = sources(labour, external)
    growth, _, _ = acquire(wds)
    observed_training = observed(growth, training_levels(cpi))
    response = estimate(industry, prices)
    history = path(data, Parameters(), timing=hours, horizon=70)
    # Send no later price, labour, industry or aggregate observations to the optimizer.
    prior = {k: v for k, v in prices.items() if k <= quarter(69)}
    settings = [(law, label) for law in LAWS for label in CHANNELS]
    tasks = [(law, response["exposure"] if label == "with_oil" else 0., observed_training,
              history, prior) for law, label in settings]
    result = dict(hours=hours, levels_sha256=hashes, training=observed_training, response=response,
                  draws=asdict(DRAWS), design=asdict(DESIGN), bounds=[asdict(b) for b in BOUNDS],
                  fits={law: {} for law in LAWS})
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (law, label), (summary, full) in zip(settings, pool.map(fit, tasks), strict=True):
            result["fits"][law][label] = summary
            with (archive / f"{law}-{label}.json").open("x") as out:
                json.dump(full, out, allow_nan=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labour", "external", "wds", "cpi", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--hours", choices=("lagged", "smooth_hours"), default="lagged")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    print(json.dumps(calibrations(**vars(parser.parse_args())), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
