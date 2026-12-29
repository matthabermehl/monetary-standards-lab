"""Fit the shared model and independently replay each selected specification."""
import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from studies.fit.canada.panel import acquire, training
from studies.fit.cpi.archive import development_levels, training_levels
from studies.fit.origins.score import COLUMNS
from studies.fit.shares.nominal import summary
from .development import development
from .fit import choose, fit, observed
from .model import Parameters
from .replay import bridge, continuations, long_runs, paired


def evaluate(config, law, data, growth, cpi):
    replication = paired(law, config, data)
    result = dict(parameters=asdict(config), replication=replication, long_runs=long_runs(config))
    histories, failures = continuations(law, config)
    if failures:
        result["development_failures"] = failures
    else:
        result["development"] = development(growth, development_levels(cpi), histories)
    return result


def run(wds, cpi, nominal, archive):
    if archive.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("use an archive outside the repository")
    rows, _, sources = acquire(wds)
    data = observed(rows, training_levels(cpi))
    expenditures = summary(nominal)
    accounts = {k: expenditures[k] for k in ("opening", "mean", "closing")}
    report, failures, n = fit(data)
    record = dict(fit=asdict(report), failures=failures, sources=sources, shares=expenditures)
    with archive.open("x") as output:
        json.dump(record, output, allow_nan=False, indent=2)
    result = dict(scope="Retrospective G01 aggregate diagnostics. No policy ranking.",
                  observations=data, current_price_shares=accounts,
                  relative_prices=bridge(training(rows), accounts),
                  search_paths=n, failures=len(failures), status=report.status,
                  limits=report.identification_limits, specifications={})
    with TemporaryDirectory() as directory:
        # Rebuild from the verified vintage responses, including all first releases.
        path = Path(directory) / "growth.csv"
        with path.open("w", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(COLUMNS)
            writer.writerows(rows)
        for law in (s.name for s in report.structures):
            candidates = [r for r in report.candidates if r.structure == law]
            chosen = choose(candidates)
            summary_row = dict(searched=len(candidates),
                               replayed=sum(r.replay is not None for r in candidates),
                               both=sum(bool(r.search.admissible and r.replay and r.replay.admissible)
                                        for r in candidates),
                               rank=[[j.rank for j in d.jacobian] for d in report.diagnostics
                                     if d.structure == law])
            if chosen:
                summary_row.update(evaluate(Parameters(**chosen.parameters), law, data, path, cpi))
            result["specifications"][law] = summary_row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("wds", "cpi", "nominal", "archive"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.archive.exists():
        parser.error("choose a fresh path for the complete search")
    print(json.dumps(run(**vars(args)), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
