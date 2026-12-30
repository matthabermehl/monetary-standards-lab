"""Post-selection diagnostic. Restore the earlier shock sizes at the new drift."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path

from studies.fit.growing.model import innovations
from studies.fit.labour import metrics
from studies.fit.labour.wds import outside_repository
from studies.fit.network.replay import compatible
from studies.fit.renewal import fit as renewal_fit
from . import fit, replay

CASES = ("continuity", "prior_finance", "prior_trade_credit", "prior_production")
FIELDS = ("opening_growth", "opening_payroll_shortfall", "first_four_share", "remaining_gdp_sd",
          "production_change_sd", "C_mean", "Y_mean", "C_minus_Y_mean", "inflation_4q_mean",
          "I_2014_16", "shutdown_quarters", "replacement_installed", "expansion_installed")


def restore(selected, old):
    return dict(old, drift=selected["drift"])


def evaluate(task):
    law, name, case, actual = task
    tapes = {w: innovations(w, replay.HORIZON, study=2, law=law) for w in replay.DEVELOPMENT_WORLDS}
    results, rows, log = replay.evaluate(case, tapes, actual)
    summary = {key: results[key] for key in ("arm_worlds", "fixed_twins_equal", "failures", "base_effects")}
    for arm in results["complete_arms"]:
        summary[arm] = {key: results[arm][key] for key in FIELDS}
        summary[arm]["distinct_gdp_paths"] = len({
            tuple(entry["trajectory"]["Y"]) for entry in log if entry.get("arm") == arm})
    return law, name, summary, rows, log


def contrasts(rows, baseline, count):
    def subset(group):
        return {w: {key: row[key] for key in FIELDS} for w, row in group.items()}

    return {arm: replay.differences(subset(rows[arm]), subset(baseline[arm]))
            if len(rows[arm]) == len(baseline[arm]) == count else None for arm in replay.ARMS}


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity,
        archive, jobs, calibration):
    data, prices, _, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity)
    raw = calibration.read_bytes()
    prior = replay.RENEWAL_CALIBRATION.read_bytes()
    new, old = json.loads(raw), json.loads(prior)
    previous = {k: v for k, v in basis.items() if k != "continuity"}
    previous["draws"] = asdict(renewal_fit.DRAWS)
    for source, inputs in ((new, basis), (old, previous)):
        if not compatible({k: v for k, v in source.items() if k != "fits"}, inputs):
            raise ValueError("incompatible input or calibration")
    _, _, actual = metrics.history(wds, cpi)
    report = dict(scope="Post-selection shock sensitivity. No refitting or acceptance.",
                  calibration_sha256=sha256(raw).hexdigest(), renewal_calibration_sha256=sha256(prior).hexdigest(),
                  worlds=list(replay.DEVELOPMENT_WORLDS), specifications={})
    tasks = []
    for law in fit.prior.LAWS:
        original = old["fits"][law]["renewal"]["parameters"]
        values = restore(new["fits"][law]["continuity"]["parameters"], original)
        cases = replay.cases(data, prices, policy, basis, panel, foreign, values, original)
        report["specifications"][law] = dict(parameters=values)
        tasks.extend((law, name, cases[name], actual) for name in CASES)
    baselines = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law, name, summary, rows, log in pool.map(evaluate, tasks):
            for entry in log:
                archive.write(json.dumps(dict(law=law, scenario=name, **entry), allow_nan=False) + "\n")
            if name == "continuity":
                baselines[law] = rows
            else:
                summary["minus_continuity"] = contrasts(rows, baselines[law], len(replay.DEVELOPMENT_WORLDS))
            report["specifications"][law][name] = summary
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--calibration", type=Path, default=replay.HERE / "calibration.json")
    args = vars(parser.parse_args())
    path = args.pop("archive")
    outside_repository(path)
    with open(path, "x", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
        print(json.dumps(run(**args, archive=stream), indent=2, allow_nan=False))
