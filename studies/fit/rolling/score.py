"""Separate staff-vintage forecasts from conditional, revised-input simulation."""
import argparse
from collections import defaultdict
import json
from math import isclose, isfinite, sqrt
from pathlib import Path
from statistics import fmean

import numpy as np

from . import bank, engine, targets
from .targets import quarter, DEVELOPMENT
from studies.fit.labour.wds import outside_repository

STAFF = {"Y": "GDP", "personal_proxy": "C", "H": "IRES", "business_proxy": "I",
         "government_proxy": "G", "X": "X", "M": "M", "CPI": "PCPI"}
KEYS = {key: bank.MEASURES[code][0] for key, code in STAFF.items()}
STEPS = (1, 2, 3, 4, 5, 8, 9, 12)
REAL = ("Y", "C", "B", "K", "H", "X", "M")


def history(panel, origin, names):
    try:
        return [{key: panel[quarter(t)][name] for key, name in names.items()}
                for t in range(1, origin+1)]
    except KeyError as exc:
        raise ValueError("incomplete pre-vintage history") from exc


def recurse(x, steps):
    regressors = np.column_stack((np.ones(len(x)-1), x[:-1]))
    coefficients, _, rank, _ = np.linalg.lstsq(regressors, x[1:], rcond=None)
    if rank < regressors.shape[1]:
        raise ValueError("unidentified autoregression")
    state = x[-1]
    path = []
    for _ in range(steps):
        state = np.r_[1., state] @ coefficients
        path.append(state)
    return np.asarray(path)


def predict(inputs, keys, steps):
    data = np.array([[row[k] for k in keys] for row in inputs], dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("invalid forecast history")
    univariate = np.column_stack([recurse(data[:, [i]], steps) for i in range(len(keys))])
    vector = recurse(data, steps)
    output = {}
    for n in range(steps):
        values = dict(persistence=data[-1], mean=data.mean(axis=0), ar1=univariate[n], var1=vector[n])
        output[n+1] = {name: dict(zip(keys, map(float, row), strict=True)) for name, row in values.items()}
    return output


def loss(errors):
    if not errors or not all(map(isfinite, errors)):
        raise ValueError("no finite common sample")
    return dict(n=len(errors), bias=fmean(errors), mae=fmean(map(abs, errors)),
                rmse=sqrt(fmean(e*e for e in errors)))


def check_cell(cell, worlds):
    labels = {engine.label(i): i for i in range(71,91)}
    origin, step = labels[cell["origin"]], cell["horizon"]
    key = (origin, step, cell["law"], cell["case"])
    n = cell["completed"]
    mean = cell["means"]
    if (origin not in engine.ORIGINS or step not in engine.HORIZONS
            or labels[cell["target"]] != origin+step or not 0 <= n <= worlds
            or worlds != cell["worlds"] or (mean is None) != (n < worlds)
            or sum(cell["failures"].values()) != worlds-n):
        raise ValueError("inconsistent forecast timing or completion")
    if mean is not None and (set(mean) != set(engine.OUTCOMES) or not all(map(isfinite, mean.values()))
                             or not isclose(mean["C"]-mean["Y"], mean["gap"], abs_tol=1.e-10)):
        raise ValueError("inconsistent simulated growth")
    return key


def simulation(data):
    draws = data["metadata"]["worlds"]
    if not draws or len(draws) != len(set(draws)):
        raise ValueError("missing or repeated worlds")
    expected = {(t, h, law, name) for law in ("uniform", "downturn") for name in engine.CASES
                for t in engine.ORIGINS for h in engine.HORIZONS if t+h in DEVELOPMENT}
    grid = {check_cell(r, len(draws)): r for r in data["rows"]}
    if grid.keys() != expected or len(data["rows"]) != len(expected):
        raise ValueError("missing, unknown or repeated simulation cells")
    return grid


def records(staff, accounts, actual, grid):
    for origin in engine.ORIGINS:
        vintage = quarter(origin+1)
        snapshot = staff[vintage]
        n = min(12, 90-origin)
        past = history(snapshot, origin, KEYS)
        bank_models = predict(past, tuple(KEYS), n)
        canadian = predict([accounts[origin][i] for i in range(1, origin+1)], REAL, n)
        for h in STEPS:
            t = origin+h
            if t not in DEVELOPMENT:
                continue
            published = snapshot.get(quarter(t), {})
            predictions = {name: dict(row, gap=row["C"]-row["Y"]) for name, row in canadian[h].items()}
            forecasts = {}
            if published:
                forecasts = {"staff": {k: published[key] for k, key in KEYS.items()},
                             **bank_models[h], "target_2": {"CPI": 2.}}
            sims = {f"{law}_{name}": grid[origin, h, law, name]["means"]
                    for law in ("uniform", "downturn") for name in engine.CASES
                    if h in engine.HORIZONS}
            yield dict(origin=quarter(origin), release=targets.release(origin), staff_vintage=vintage,
                       steps=h, staff_lead=h-1, target=quarter(t), actual_release=targets.release(t),
                       observed=actual[t], staff_panel=forecasts, first_release=predictions, model=sims)


def compare(rows, names):
    """Common origin-target samples for each series."""
    pairs = defaultdict(list)
    for row in rows:
        for name in names:
            for model, forecast in row[name].items():
                if forecast is None:
                    continue
                for key, value in forecast.items():
                    pairs[key, model].append(value-row["observed"][key])
    result = defaultdict(dict)
    for (key, model), values in pairs.items():
        if len(values) != len(rows):
            raise ValueError("unpaired results in comparison")
        result[key][model] = loss(values)
    return result


def summarize(rows):
    output = {}
    for step in STEPS:
        group = [r for r in rows if r["steps"] == step]
        common = [r for r in group if r["staff_panel"]]
        if len(group) != 20-step:
            raise ValueError("missing development targets")
        output[step] = dict(pairs=len(group), staff_pairs=len(common), staff_lead=step-1,
                            staff_panel=compare(common, ("staff_panel",)),
                            canadian=compare(group, ("model", "first_release")),
                            simulation_at_staff_targets=compare(common, ("model",)))
    return output


def signatures(rows):
    """Count directional matches in the first releases, without compounding vintages."""
    near = [r for r in rows if r["steps"] == 1]
    if any(not {"ar1", "staff"} <= r["staff_panel"].keys() for r in near):
        raise ValueError("missing paired staff nowcast or AR(1) benchmark")

    def counts(group):
        nested = {}
        for key_set in (("B", "H"), ("B", "H", "M"), ("B", "H", "M", "K")):
            nested["_".join(key_set)] = sum(all((r["observed"][key] > 0 if key == "H"
                                                 else r["observed"][key] < 0)
                                                 for key in key_set) for r in group)
        for h in ("ar1", "staff"):
            subset = [r for r in group if r["staff_panel"][h]["business_proxy"] > r["observed"]["business_proxy"]
                      and r["staff_panel"][h]["H"] < r["observed"]["H"]]
            nested[h+"_investment_errors"] = len(subset)
            nested[h+"_also_imports_over"] = sum(
                r["staff_panel"][h]["M"] > r["observed"]["M"] for r in subset)
        return dict(n=len(group), **nested)
    return {"2015": counts(near[:4]), "after_2015": counts(near[4:])}


# Economically restricted VAR(1). Use only columns available in the same
# vintage. Each equation also includes an intercept and its own lag.
LINKS = {"Y": ("business_proxy", "H", "X", "M"), "personal_proxy": ("Y", "CPI"),
         "business_proxy": ("X", "Y"), "H": ("personal_proxy", "Y"),
         "M": ("business_proxy", "X", "personal_proxy"), "X": (),
         "government_proxy": (), "CPI": ("Y", "M")}


def linked(inputs, steps):
    """Project a common state simultaneously. No realized intermediate changes."""
    columns = tuple(LINKS)
    x = np.array([[row[k] for k in columns] for row in inputs], dtype=float)
    if not np.isfinite(x).all() or steps < 1:
        raise ValueError("invalid linked forecast")
    design = np.column_stack((np.ones(len(x)-1), x[:-1]))
    coefficients = np.zeros((len(columns)+1, len(columns)))
    for i, key in enumerate(columns):
        indices = [0, i+1] + [1+columns.index(k) for k in LINKS[key]]
        beta, _, rank, _ = np.linalg.lstsq(design[:, indices], x[1:, i], rcond=None)
        if rank != len(indices):
            raise ValueError("unidentified linked regression")
        coefficients[indices, i] = beta
    state = x[-1]
    for _ in range(steps):
        state = np.r_[1., state] @ coefficients
    return dict(zip(columns, map(float, state), strict=True))


def triple(error, minimum=0.):
    return error["business_proxy"] > minimum and error["H"] < -minimum and error["M"] > minimum


def lead_study(staff, actual):
    """Hold 19 target quarters fixed. Earlier staff vintages supply longer leads."""
    rows = []
    for t in DEVELOPMENT:
        for lead in (0, 1, 2, 4, 8):
            vintage = quarter(t-lead)
            snapshot = staff[vintage]
            start = history(snapshot, t-lead-1, KEYS)
            models = predict(start, tuple(KEYS), lead+1)[lead+1]
            models["linked"] = linked(start, lead+1)
            models["staff"] = {k: snapshot[quarter(t)][key] for k, key in KEYS.items()}
            rows.append(dict(target=quarter(t), vintage=vintage, lead=lead,
                             narrow_business={m: p["business_proxy"]-actual[t]["B"]
                                              for m, p in models.items()},
                             errors={m: {k: v-actual[t][k] for k, v in prediction.items()}
                                     for m, prediction in models.items()}))
    result = {}
    for lead in (0, 1, 2, 4, 8):
        group = [r for r in rows if r["lead"] == lead]
        result[lead] = {}
        for name, subset in (("2015", group[:4]), ("later", group[4:]), ("all", group)):
            stats = {}
            for m in group[0]["errors"]:
                errors = [r["errors"][m] for r in subset]
                joint = [e for e in errors if e["business_proxy"] > 0 and e["H"] < 0]
                stats[m] = dict(n=len(errors), joint=len(joint),
                                with_imports=sum(map(triple, errors)),
                                above_tenth=sum(triple(e, .1) for e in errors),
                                excluding_ip=sum(triple(r["errors"][m] | {
                                    "business_proxy": r["narrow_business"][m]}) for r in subset),
                                with_gdp=sum(e["Y"]>0 for e in joint),
                                scores={k: loss([e[k] for e in errors]) for k in KEYS})
            result[lead][name] = stats
    return result, rows


def revision_check(rows, actual, last_snapshot):
    """Keep projections frozen. Change only the target release for the three signs."""
    index = {quarter(t): t for t in DEVELOPMENT}
    result = {}
    for lead in (0, 1, 2, 4, 8):
        group = [r for r in rows if r["lead"] == lead]
        result[lead] = {}
        for name, subset in (("2015", group[:4]), ("later", group[4:])):
            errors = []
            for r in subset:
                t = index[r["target"]]
                errors.append({k: r["errors"]["staff"][k] + actual[t][k] - last_snapshot[t][k]
                               for k in ("business_proxy", "H", "M")})
            result[lead][name] = dict(n=len(errors), with_imports=sum(map(triple, errors)),
                                      above_tenth=sum(triple(e, .1) for e in errors))
    return result


def run(bank_folder, releases, cpi, forecasts, archive):
    outside_repository(archive)
    data = json.loads(forecasts.read_text())
    grid = simulation(data)
    accounts = targets.load(releases)
    staff = bank.load(bank_folder)
    actual = targets.actuals(accounts, cpi)
    rows = list(records(staff, accounts, actual, grid))
    result = dict(scores=summarize(rows), signs=signatures(rows), draws=len(data["metadata"]["worlds"]),
                  groups=len(grid), failed_entries=sum(r["worlds"]-r["completed"] for r in grid.values()),
                  missing_groups=sum(r["means"] is None for r in grid.values()))
    result["leads"], fixed = lead_study(staff, actual)
    result["staff_rescored_2019Q3"] = revision_check(fixed, actual, accounts[90])
    with archive.open("x") as stream:
        json.dump(dict(origins=rows, common_targets=fixed), stream, allow_nan=False, indent=2)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("bank_folder", "releases", "cpi", "forecasts", "archive"):
        parser.add_argument(field, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), allow_nan=False, indent=2))
