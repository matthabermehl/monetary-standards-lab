"""Shared replay and private logging for supplementary housing experiments."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

from studies.fit.labour.wds import outside_repository
from . import demography, fit, replay


def experiment(task):
    law, name, case, actual = task
    sample, rows, log = replay.evaluate(case, replay.tapes(law, False), actual)
    return sample, rows, [dict(law=law, scenario=name, window="development", **x) for x in log]


def evaluate(make_cases, labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
             transition, housing, archive, jobs, calibration):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        transition, housing)
    selection, checksum, _ = replay.calibration_choices(calibration, basis)
    people = demography.load(housing / "demography")
    _, actual = replay.old.observed(data, investment, wds, cpi, continuity)
    tasks = []
    for law, pair in selection.items():
        cases = replay.cases(data, prices, policy, basis, panel, foreign, pair["housing"]["parameters"],
                             pair["transition"]["parameters"], people)
        tasks.extend((law, name, case, actual) for name, case in make_cases(data, cases).items())
    samples = {law: {} for law in selection}
    records = {law: {} for law in selection}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (sample, rows, log) in zip(tasks, pool.map(experiment, tasks), strict=True):
            samples[law][name] = sample
            records[law][name] = rows
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False)+"\n")
    return checksum, samples, records


def main(description, run):
    parser = argparse.ArgumentParser(description=description)
    fit.arguments(parser)
    parser.add_argument("--calibration", type=Path, default=replay.HERE / "calibration.json")
    args = vars(parser.parse_args())
    path = args.pop("archive")
    outside_repository(path)
    with open(path, "x", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
        print(json.dumps(run(**args, archive=stream), indent=2, allow_nan=False))
