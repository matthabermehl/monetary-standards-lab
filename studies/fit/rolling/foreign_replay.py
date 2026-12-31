"""Replay distinct trade shocks against Canadian fiat on matched worlds."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from math import log, sqrt
from pathlib import Path
from statistics import fmean

from studies.fit.fiscal import fit, replay
from studies.fit.growing.fit import measures
from studies.fit.growing.replay import check
from studies.fit.labour import metrics
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as public, timing, volume
from studies.fit.transition import replay as historical

from . import foreign, foreign_data

HERE = Path(__file__).resolve().parent
SCENARIOS = {
    "reference": dict(specification="legacy"),
    "fitted_us_gdp": dict(specification="gdp"),
    "us_components": dict(specification="components"),
    "import_prices": dict(specification="legacy", border_prices=True),
    "investment_income": dict(specification="legacy", investment_income=True),
    "combined": dict(specification="components", border_prices=True, investment_income=True),
}


def trade_growth(run, series, t):
    """Measure real trade volumes, relative prices, and a first-order income proxy."""
    q0, q1 = run.details[t-1].trade, run.details[t].trade
    x0, x1 = sum(q0.exports), sum(q1.exports)
    m0, m1 = sum(q0.imports), sum(q1.imports)
    p_x = run.rows[t].quote / run.rows[t-1].quote
    p_m = q1.import_quote / q0.import_quote
    c0, c1 = series[t-1], series[t]
    p_d = c1.price/c0.price
    export_share = (c0.nominal.exports/c0.nominal.output + c1.nominal.exports/c1.nominal.output)/2
    import_share = (-c0.nominal.imports/c0.nominal.output - c1.nominal.imports/c1.nominal.output)/2
    # The consumption deflator is the domestic benchmark and excludes some
    # absorption components. There are no model national-income flow accounts.
    gain = 100*(export_share*log(p_x/p_d)-import_share*log(p_m/p_d))
    return {
        "exports": 100*(x1/x0-1) if x0 else None,
        "imports": 100*(m1/m0-1) if m0 else None,
        "terms_of_trade": 100*(p_x/p_m-1),
        "income_gain_proxy": gain,
        "inventory_contribution": 100*c1.contribution.inventory,
    }


def simulate(task):
    label, case, law, parameters, worlds, employment, training = task
    horizon = public.END if training else 90
    result = []
    for world in worlds:
        run = case.run(public.tape(law, world, horizon, 1 if training else 2), parameters)
        if run.failure:
            result.append(dict(world=world, failure=run.failure, completed=len(run.rows)-1))
            continue
        if len(run.rows) != horizon+1:
            raise ArithmeticError("truncated trade scenario")
        series = volume.measure(run.rows, run.details)
        if training:
            result.append(dict(world=world, training=measures(series, detail=False)))
            continue
        trace = [trade_growth(run, series, t) for t in foreign.DEVELOPMENT]
        result.append(dict(world=world, macro=metrics.trajectory(series),
                           investment=timing.annual_investment(run.allocations, employment),
                           trade={key: [row[key] for row in trace] for key in trace[0]}))
    return label, law, training, result


def summarize(rows, macro_actual, trade_actual, training_actual):
    failures = [row for row in rows if "failure" in row]
    result = dict(attempts=len(rows), failures=len(failures))
    if failures:
        return result | {"failure_quarters": sorted({row["completed"] for row in failures})}

    if training_actual is not None:
        from studies.fit.growing.replay import summaries

        estimates = summaries([row["training"] for row in rows])
        checks = check(training_actual, estimates, len(rows))
        return result | {"checks": {key: item["passes"] for key, item in checks.items()}}

    macro = metrics.errors([row["macro"] for row in rows], macro_actual)
    result["macro"] = {key: {stat: value[stat] for stat in ("bias", "rmse")} for key, value in macro.items()}
    trade = {}
    for key in rows[0]["trade"]:
        columns = tuple(zip(*(row["trade"][key] for row in rows), strict=True))
        undefined = sum(any(x is None for x in values) for values in columns)
        if undefined:
            trade[key] = {"undefined_quarters": undefined}
            continue
        forecast = list(map(fmean, columns))
        trade[key] = {"mean": fmean(forecast)}
        if key in trade_actual:
            errors = [sim - actual for sim, actual in zip(forecast, trade_actual[key], strict=True)]
            trade[key]["rmse"] = sqrt(fmean(value*value for value in errors))
    result["trade"] = trade
    result["investment_per_worker"] = {
        key: (fmean(row["investment"][key] for row in rows)
              if all(row["investment"][key] is not None for row in rows) else None)
        for key in rows[0]["investment"]
    }
    return result


def run(paths, folder, output, *, jobs, worlds):
    outside_repository(output)
    if output.exists():
        raise ValueError("choose a new replay archive")
    # Validate the frozen PR19 calibration against its training inputs.
    early, observed, signature = fit.prepare(paths)
    calibrated = json.loads((HERE.parent/"fiscal"/"calibration.json").read_text())
    selected = replay.selection(fit, calibrated, signature, observed)
    case, data, investment, *_ = fit.prepare(paths, development=True)
    replay.check_prefix(early, case)
    panel = foreign_data.load(folder, paths[12]/"trade", paths[5]/"trade")
    _, macro_actual = historical.observed(data, investment, paths[3], paths[4], paths[8])
    trade_actual = {name: [foreign.quarter_change(panel, series, t) for t in foreign.DEVELOPMENT]
                    for name, series in (("exports", "exports_ca"), ("imports", "imports_ca"),
                                         ("terms_of_trade", "terms"))}
    attempts, groups = [], {}
    for training, candidate, draws in ((False, case, replay.DEVELOPMENT[:worlds]),
                                       (True, early, replay.TRAINING[:worlds])):
        for label, options in SCENARIOS.items():
            amended = foreign.prepare(candidate, panel, **options)
            for law in fit.LAWS:
                key = (label, law, training)
                groups[key] = []
                for i in range(0, len(draws), 4):
                    attempts.append((label, amended, law, selected[law], draws[i:i+4], data["employment"], training))
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for label, law, training, batch in pool.map(simulate, attempts):
            groups[label, law, training].extend(batch)

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    aggregate = {"empirical": foreign.empirical(panel), "training_sha256": signature,
                 "sample": {"training": list(replay.TRAINING[:worlds]), "development": list(replay.DEVELOPMENT[:worlds])},
                 "results": {}, "trade_actual": {key: fmean(value) for key, value in trade_actual.items()}}
    for (label, law, training), rows in groups.items():
        name = "training" if training else "development"
        (output/f"{name}-{law}-{label}.json").write_text(json.dumps(rows, allow_nan=False)+"\n")
        result = summarize(rows, macro_actual, trade_actual, observed if training else None)
        aggregate["results"].setdefault(name, {}).setdefault(law, {})[label] = result
    return aggregate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=14, type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--worlds", type=int, choices=range(4, 129), default=32)
    print(json.dumps(run(**vars(parser.parse_args())), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
