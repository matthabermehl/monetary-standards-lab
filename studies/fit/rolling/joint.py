"""Refit funded imported production with US expenditure and terms-of-trade channels."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path
from hashlib import sha256

from studies.fit.fiscal import fit, replay
from studies.fit.labour import metrics
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as prior
from . import foreign, foreign_data, production, production_volume


METHOD = "funded-inputs-market-net-opening-v1"


class Case(fit.Case):
    engine = production
    measure = staticmethod(production_volume.measure)


def amend(base, panel):
    case = foreign.prepare(base, panel, specification="components", border_prices=True,
                           investment_income=True)
    design = production.Design(**prior.model.items(case.policy), business_imports=True,
                               net_fiscal_basis=True)
    return Case(design, case.signals, case.labour, case.conversion)


def calibration(paths, international, archive, jobs):
    outside_repository(archive)
    base, observed, signature = fit.prepare(paths)
    panel = foreign_data.load(international, paths[-2]/"trade", paths[5]/"trade")
    case = amend(base, panel)
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        fits = {law: prior.search(pool, case, observed, archive, law,
                                  search_draws=fit.SEARCH, confirm_draws=fit.CONFIRM)
                for law in fit.LAWS}
    return dict(method=METHOD, training=observed,
                training_sha256=prior.fingerprint([METHOD, signature, asdict(case)]),
                grid=fit.grid(), fits=fits, search=[fit.SEARCH[0], fit.SEARCH[-1]],
                confirmation=[fit.CONFIRM[0], fit.CONFIRM[-1]])


def development(job):
    from . import production_replay as checks

    case, law, params, world, employment = job
    run = case.run(prior.tape(law, world, 90, 2), params)
    if run.failure:
        return dict(world=world, failure=run.failure, completed=len(run.rows)-1)
    checks.verify_postings(run)
    series = case.measure(run.rows, run.details)
    outcomes, path = checks.measures_development(run, series, employment)
    return dict(world=world, sample=outcomes, trajectory=path)


def evaluate(calibration, paths, international, archive, jobs):
    outside_repository(archive)
    base, observed, signature = fit.prepare(paths)
    panel = foreign_data.load(international, paths[-2]/"trade", paths[5]/"trade")
    early = amend(base, panel)
    fingerprint = prior.fingerprint([METHOD, signature, asdict(early)])
    raw = calibration.read_bytes()
    frozen = json.loads(raw)
    if frozen.get("method") != METHOD:
        raise ValueError("wrong joint calibration method")
    selected = replay.selection(fit, frozen, fingerprint, observed)
    later, data, *_ = fit.prepare(paths, development=True)
    case = amend(later, panel)
    replay.check_prefix(early, case)
    _, _, actual = metrics.history(paths[3], paths[4])
    results = {}
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law, params in selected.items():
            training = [row for rows in pool.map(prior.batch, [
                (early, law, params, replay.TRAINING[i:i+4]) for i in range(0, len(replay.TRAINING), 4)])
                        for row in rows]
            dev = list(pool.map(development, [(case, law, params, w, data["employment"])
                                              for w in replay.DEVELOPMENT], chunksize=4))
            for name, entries, draws in (("training", training, replay.TRAINING),
                                         ("development", dev, replay.DEVELOPMENT)):
                if tuple(r["world"] for r in entries) != draws:
                    raise ArithmeticError("missing or duplicated replay draw")
                (archive/f"{law}-{name}.json").write_text(json.dumps(entries, allow_nan=False))
            record = dict(parameters=params, training=prior.assess(training, observed))
            failures = [r["failure"] for r in dev if "failure" in r]
            if failures:
                record.update(interruptions=len(failures), reasons=sorted(set(failures)))
            else:
                record["development"] = prior.summaries([r["sample"] for r in dev])
                for metric in record["development"].values():
                    if metric["n"] != len(dev):
                        metric.update(mean=None, mcse=None)
                errors = metrics.errors([r["trajectory"] for r in dev], actual)
                record["errors"] = {k: {m: v[m] for m in ("bias", "mae", "rmse")} for k, v in errors.items()}
            results[law] = record
    return dict(method=METHOD, training_sha256=fingerprint, calibration_sha256=sha256(raw).hexdigest(),
                training_draws=len(replay.TRAINING),
                development_draws=len(replay.DEVELOPMENT), results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--international", type=Path, required=True)
    parser.add_argument("--calibration", type=Path)
    args = vars(parser.parse_args())
    selected = args.pop("calibration")
    result = calibration(**args) if selected is None else evaluate(selected, **args)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
