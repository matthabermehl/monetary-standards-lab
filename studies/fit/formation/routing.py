"""Trace unfilled orders and compare a one-time shift to surviving suppliers."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
from pathlib import Path

from studies.fit.adaptive import conditions
from studies.fit.growing.model import innovations
from studies.fit.labour.metrics import DATES
from studies.fit.network.allocation import KEYS, split
from studies.fit.network.replay import development
from studies.fit.firms.replay import uncertainty
from .model import surviving_links
from studies.fit.renewal import measurement
from . import fit, replay


def missed(state, matrix):
    """Rebuild financed orders with the network allocator and audit each row."""
    counts = Counter(requested=0, limited=0, denied=0, delivered=0, unfilled=0,
                     inactive_construction=0, other_inactive=0, live=0)
    for i, weights in enumerate(matrix):
        requested = state.decisions[i].requested
        approved = requested - state.limited[i]
        order = list(split(approved, weights))
        if state.denied[i]:
            own, order[i] = order[i], 0
            order = list(split(approved - own - state.denied[i], tuple(order)))
            order[i] = own
        unfilled = 0
        for j, (funded, shipped) in enumerate(zip(order, state.shipments[i], strict=True)):
            if shipped > funded or (shipped and not state.active[j]):
                raise ArithmeticError("inconsistent supplier shipment")
            group = ("live" if state.active[j] else
                     "inactive_construction" if KEYS[j//2] == "construction" else "other_inactive")
            counts[group] += funded - shipped
            unfilled += funded - shipped
        if unfilled != state.unfilled[i] or sum(state.shipments[i]) != state.investment[i]:
            raise ArithmeticError("unfilled orders or installations differ from ledger")
        counts.update(requested=requested, limited=state.limited[i], denied=state.denied[i],
                      unfilled=unfilled, delivered=state.investment[i])
    return counts


def trace(task):
    law, name, case = task
    totals = {arm: Counter() for arm in replay.ARMS}
    failures = []
    observations = {arm: [] for arm in replay.ARMS}
    keys = ("C_mean", "Y_mean", "C_minus_Y_mean", "inflation_4q_mean", "I_2014_16")
    for world in replay.DEVELOPMENT_WORLDS:
        runs = case.run(innovations(world, replay.HORIZON, study=2, law=law))
        for arm, run in runs.items():
            if run.failure:
                failures.append(dict(arm=arm, world=world, reason=run.failure))
                continue
            matrix = case.policy.matrix
            if case.policy.redirect_at_split:
                matrix = surviving_links(matrix, run.states[0].active)
            for t in DATES:
                totals[arm].update(missed(run.states[t], matrix))
            values = development(run, case.labour)
            observations[arm].append({key: values[key] for key in keys})
    for entry in failures:
        totals[entry["arm"]] = None
    if totals["B"] != totals["K"]:
        raise ArithmeticError("fixed-stock delivery counts differ")
    summary = {arm: uncertainty(rows) for arm, rows in observations.items()
               if totals[arm] is not None}
    return law, name, dict(totals=totals, failures=failures, outcomes=summary)


def audit(paths, calibration, jobs):
    data, prices, _, policy, basis, panel, foreign, _ = fit.inputs(*paths)
    choices, checksum = replay.calibration_data(calibration, basis, "formation")
    design = fit.design(policy, panel, basis)
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], replay.HORIZON)
    tasks = []
    for law in fit.prior.LAWS:
        values = choices[law]["formation"]["parameters"]
        p = fit.config(values, basis)
        supply = fit.adjusted(measurement.path(data, p, horizon=replay.HORIZON), values["drift"])
        for name, changes in (("formation", {}), ("payroll_cash", dict(cash_basis="payroll")),
                              ("surviving_links", dict(redirect_at_split=True))):
            case = replay.Case(p, supply, replace(design, **changes), signals)
            tasks.append((law, name, case))
    results = {law: {} for law in fit.prior.LAWS}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law, name, record in pool.map(trace, tasks):
            results[law][name] = record
    return dict(calibration_sha256=checksum, worlds_per_arm=len(replay.DEVELOPMENT_WORLDS),
                quarters_per_world=len(DATES), units="Equipment lots summed over 2015 Q1–2019 Q3",
                specifications=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=10, type=Path)
    parser.add_argument("--calibration", type=Path, default=replay.HERE / "calibration.json")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    print(json.dumps(audit(args.paths, args.calibration, args.jobs), indent=2, allow_nan=False))
