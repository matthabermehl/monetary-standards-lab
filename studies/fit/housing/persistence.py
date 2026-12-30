"""How much depends on extrapolating the fitted efficiency drift past 2013?"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path

from studies.fit.formation.replay import contrast
from studies.fit.labour.wds import outside_repository
from studies.fit.renewal import measurement
from . import demography, fit, replay


def stop_drift(case, measured):
    if len(case.labour) != len(measured) or len(measured) != replay.HORIZON+1:
        raise ValueError("efficiency paths must cover the entire study")
    labour = tuple(row if i <= fit.END else replace(row, growth=measured[i].growth)
                   for i, row in enumerate(case.labour))
    return replace(case, labour=labour)


def experiment(task):
    law, name, case, actual = task
    sample, rows, log = replay.evaluate(case, replay.tapes(law, False), actual)
    return sample, rows, [dict(law=law, scenario=name, window="development", **x) for x in log]


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        transition, housing, archive, jobs, calibration):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        transition, housing)
    selection, checksum, _ = replay.calibration_choices(calibration, basis)
    people = demography.load(housing / "demography")
    _, actual = replay.old.observed(data, investment, wds, cpi, continuity)
    tasks = []
    for law, pair in selection.items():
        full = replay.cases(data, prices, policy, basis, panel, foreign, pair["housing"]["parameters"],
                            pair["transition"]["parameters"], people)["housing"]
        changed = stop_drift(full, measurement.path(data, full.p, horizon=replay.HORIZON))
        tasks.extend(((law, "housing", full, actual), (law, "stop_drift", changed, actual)))
    samples = {law: {} for law in selection}
    records = {law: {} for law in selection}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (sample, rows, log) in zip(tasks, pool.map(experiment, tasks), strict=True):
            samples[law][name] = sample
            records[law][name] = rows
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False)+"\n")
    return dict(
        scope="Additional diagnostic. Remove only fitted efficiency drift after 2013 Q4.",
        calibration_sha256=checksum, worlds=list(replay.DEVELOPMENT_WORLDS),
        samples=samples,
        stop_minus_housing={law: contrast(x["stop_drift"], x["housing"], len(replay.DEVELOPMENT_WORLDS))
                            for law, x in records.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--calibration", type=Path, default=replay.HERE / "calibration.json")
    args = vars(parser.parse_args())
    path = args.pop("archive")
    outside_repository(path)
    with open(path, "x", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
        print(json.dumps(run(**args, archive=stream), indent=2, allow_nan=False))
