"""Retrospective, training-only diagnostic of the stationary fiat model."""
import argparse
from dataclasses import asdict
from functools import cache
import json
from pathlib import Path
from statistics import geometric_mean, mean, stdev

from benchmarks.independent.fiat import FiatConfig, simulate
from lab.draws import DrawAddress, draw
from studies.fit.search import Draws, Moment, Parameter, SearchConfig, Structure, calibrate
from .panel import acquire, training

DESIGN = SearchConfig(starts=3, search_steps=(.25, .125), profile_steps=(.25,),
                      profile_grid=(0., .25, .5, .75, 1.), jacobian_steps=(.04, .02, .01))
WORLDS = Draws(tuple(range(42001, 42005)), tuple(range(42005, 42009)))
PARAMETERS = (Parameter("amplitude", .002, .03), Parameter("wage_response", .1, .9))
STRUCTURES = tuple(Structure(mode, PARAMETERS) for mode in ("sticky", "flexible"))


def moments(growth):
    return tuple(Moment(f"{key}_{name}", key, "percentage points", statistic(growth[key]), .2, .1)
                 for key in ("C", "Y") for name, statistic in (("mean", mean), ("sd", stdev)))


def tape(world, amplitude, persistence):
    """Start from a stationary level of one. Slot 1 supplies quarterly training innovations."""
    path = [0.]
    for q in range(1, 71):
        u = draw(DrawAddress(1, world, 0, 0, q, 1, 1))[1]
        path.append(path[-1] * persistence + amplitude * (2 * u - 1))
    return tuple(path)


def sample(rows):
    if len(rows) < 3:
        raise ValueError("need at least two consecutive growth rates")
    summary = {}
    for key, measure in (("C", "consumption"), ("Y", "output")):
        levels = [getattr(q, measure) for q in rows]
        growth = [100 * float(b / a - 1) for a, b in zip(levels, levels[1:])]
        summary.update({key + "_mean": mean(growth), key + "_sd": stdev(growth)})
    return summary


def fit(training_growth):
    failures = []
    max_gap = 0.

    @cache
    def evaluate(mode, amplitude, wage_response, world):
        nonlocal max_gap
        config = FiatConfig(price_mode=mode, wage_response=wage_response)
        result = simulate(tape(world, amplitude, .8), config)
        if not result.survived:
            terminal = result.quarters[-1]
            failures.append(dict(structure=mode, amplitude=amplitude, wage_response=wage_response,
                                 world=world, quarter=terminal.quarter, reason=terminal.status))
            return {}
        max_gap = max(max_gap, max(float(abs(q.consumption-q.output)) for q in result.quarters))
        return sample(result.quarters)

    def run(mode, parameters, world):
        return evaluate(mode, parameters["amplitude"], parameters["wage_response"], world)

    report = calibrate(STRUCTURES, moments(training_growth), run, WORLDS,
                       alternate_domain_weights={"C": 2, "Y": 1}, config=DESIGN)
    return report, failures, evaluate.cache_info().misses, max_gap


def trend_sensitivity(growth, report, gap):
    """A post-fit accounting change for the same candidates, with no new estimation."""
    trend = geometric_mean(1 + g / 100 for g in growth["Y"])
    targets = {row.name: row for row in report.moments}
    counts = {structure.name: dict(search=0, replay=0, both=0) for structure in report.structures}
    for candidate in report.candidates:
        if candidate.replay is None:
            continue
        verdicts = []
        for batch in (candidate.search, candidate.replay):
            matches = True
            for name, target in targets.items():
                cell = batch.by_moment[name]
                if cell.simulated is None:
                    matches = False
                    break
                shifted = cell.simulated * trend + (100 * (trend - 1) if name.endswith("_mean") else 0)
                matches &= (abs(shifted - target.observed) <= target.tolerance and
                            cell.mcse * trend <= target.max_mcse)
            verdicts.append(matches)
        for label, passes in zip(("search", "replay", "both"), (*verdicts, all(verdicts)), strict=True):
            counts[candidate.structure][label] += int(passes)
    return {"common_volume_growth_pct": 100 * (trend - 1),
            "passing_counts": counts,
            "observed_growth_spread_sd_pp": stdev(c - y for c, y in zip(growth["C"], growth["Y"], strict=True)),
            "largest_completed_path_output_consumption_gap": gap}


def summary(report, failures, runs, sensitivity):
    best = {}
    for structure in report.structures:
        rows = [r for r in report.candidates if r.structure == structure.name]
        comparable = [r for r in rows if r.search.domain_equal is not None]
        best[structure.name] = {
            "searched": len(rows), "replayed": sum(r.replay is not None for r in rows),
            "minimum_search_loss": None if not comparable else asdict(
                min(comparable, key=lambda r: r.search.domain_equal)),
        }
    return {"trend_sensitivity": sensitivity, "status": report.status, "retained": len(report.retained), "unique_paths": runs,
            "failed_paths": len(failures), "structures": best,
            "moments": [asdict(m) for m in report.moments],
            "diagnostics": [asdict(d) for d in report.diagnostics]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    rows, _, sources = acquire(args.cache)
    history = training(rows)
    report, failures, runs, gap = fit(history)
    sensitivity = trend_sensitivity(history, report, gap)
    archive = dict(fit=asdict(report), failures=failures, sources=sources)
    (args.cache / "all-fits.json").write_text(json.dumps(archive, allow_nan=False, indent=2))
    print(json.dumps(summary(report, failures, runs, sensitivity), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
