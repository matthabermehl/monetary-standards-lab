"""Replay funded imports and inventory changes on paired Canadian development histories."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from statistics import fmean, pstdev

from studies.fit.fiscal import fit, replay
from studies.fit.fiscal.import_use import CANADIAN_BPS, estimate
from studies.fit.labour import metrics, wds
from studies.fit.public import fit as prior, model as public, replay as public_replay, timing
from . import production, production_data, production_volume

CONTROLS = {
    "pr19": {},
    "faster_finished_inventory": {"faster_finished_adjustment": True},
    "funded_business_imports": {"business_imports": True},
    "no_input_price_feedback": {"business_imports": True, "input_costs": False},
    "faster_both_inventories": {"business_imports": True, "faster_finished_adjustment": True,
                                "inventory_adjustment_bps": 5000},
    "lower_input_intensity": {"business_imports": True, "input_intensity_bps": 700},
}


class Case(fit.Case):
    engine = production
    measure = staticmethod(production_volume.measure)


def model_case(case, control):
    return Case(production.Design(**(public.items(case.policy) | CONTROLS[control])),
                case.signals, case.labour, case.conversion)


def measures_development(run, series, employment):
    dates = metrics.DATES
    path = metrics.trajectory(series)
    output = sum(series[i].nominal.output for i in dates)
    investment = sum(series[i].nominal.investment for i in dates)
    allocated = sum(sum(run.details[i].inputs.equipment_requested) for i in dates)
    installed = sum(sum(run.details[i].inputs.equipment) for i in dates)
    inventory_contributions = [100 * series[i].contribution.inventory for i in dates]
    model = {key: fmean(values) for key, values in path.items()}
    annual = timing.annual_investment(production.all_allocations(run), employment)
    model.update({k: v for k, v in annual.items() if k.endswith("_2014_16")})
    model.update({
        "opening_qoq_gdp_pp": 100 * (series[1].output / series[0].output - 1),
        "inventory_contribution_pp": fmean(inventory_contributions),
        "inventory_contribution_sd_pp": pstdev(inventory_contributions),
        "finished_stock_over_market_output": run.rows[-1].inventory / run.rows[-1].produced,
        "intermediate_stock_over_quarterly_use": (
            sum(run.details[-1].inputs.stock) / sum(run.details[-1].inputs.used)
            if sum(run.details[-1].inputs.used) else 0.),
        "all_imports_pct_gdp": -100 * sum(series[i].nominal.imports for i in dates) / output,
        "business_imports_pct_gdp": 100 * sum(sum(run.details[i].inputs.paid) for i in dates) / output,
        "fixed_investment_pct_gdp": 100 * investment / output,
        "equipment_imports_pct_gdp": 100 * sum(
            run.details[i].trade.import_quote * sum(run.details[i].inputs.equipment) for i in dates) / output,
        "equipment_import_approved_lots_not_delivered": allocated - installed,
        "imported_input_order_shortfalls": sum(sum(run.details[i].inputs.unfilled) for i in dates),
    })
    return model, path


def verify_postings(run):
    for i in range(1, len(run.rows)):
        row, detail = run.rows[i], run.details[i]
        before = run.details[i-1]
        inputs = detail.inputs
        if (any(old + received - used != new for old, received, used, new in zip(
                before.inputs.stock, inputs.received, inputs.used, inputs.stock, strict=True))
                or any(paid != (received + equipment) * detail.trade.import_quote
                       for paid, received, equipment in zip(
                           inputs.paid, inputs.received, inputs.equipment, strict=True))
                or any(installed > offered for installed, offered in zip(
                    inputs.equipment, inputs.equipment_requested, strict=True))
                or detail.protected + run.states[i].high_savings.locked > row.book.high
                or (detail.foreign.cash - before.foreign.cash
                    != detail.auction.foreign_delta + sum(detail.trade.import_cost)
                    + sum(inputs.paid) - detail.trade.export_receipts)):
            raise ArithmeticError("physical or cash inventory postings do not reconcile")


def batch(job):
    case, law, world, values, employment = job
    run = case.run(prior.tape(law, world, 90, 2), values)
    verify_postings(run)
    if run.failure:
        return {"world": world, "failure": run.failure, "completed": len(run.rows) - 1}
    series = production_volume.measure(run.rows, run.details)
    observed, path = measures_development(run, series, employment)
    return {"world": world, "measures": observed, "path": path}


def paired_development(rows, base, actual):
    failures = Counter(row["failure"] for row in rows if "failure" in row)
    if failures:
        return {"failures": dict(failures)}
    result = {"estimates": public_replay.complete([{"metrics": row["measures"]} for row in rows]),
              "errors": {key: {k: value[k] for k in ("bias", "mae", "rmse")}
                         for key, value in metrics.errors([row["path"] for row in rows], actual).items()}}
    if all("measures" in row for row in base):
        if [row["world"] for row in rows] != [row["world"] for row in base]:
            raise ArithmeticError("unmatched comparison draws")
        matched = []
        for row, comparison in zip(rows, base, strict=True):
            previous = comparison["measures"]
            matched.append({"metrics": {
                key: value - previous[key] if value is not None and previous[key] is not None else None
                for key, value in row["measures"].items()
            }})
        result["minus_pr19"] = public_replay.complete(matched)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=14)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--worlds", type=int, choices=range(2, 129), default=32)
    args = parser.parse_args()
    paths = args.paths
    wds.outside_repository(args.archive)
    archive = args.archive
    inventory = production_data.load(archive / "inventories")
    if estimate(paths[-1].parent / "fiscal-use-inputs") != CANADIAN_BPS:
        raise ValueError("import end-use shares differ from the frozen assumptions")
    _, observed, signature = fit.prepare(paths)
    frozen = Path(__file__).resolve().parent.parent / "fiscal" / "calibration.json"
    values = replay.selection(fit, json.loads(frozen.read_bytes()), signature, observed)
    development, data, *_ = fit.prepare(paths, development=True)
    employment = data["employment"]
    _, _, actual = metrics.history(paths[3], paths[4])
    worlds = replay.DEVELOPMENT[:args.worlds]
    output = {
        "study": "PR19 Canadian fiat fixed-parameter experiments",
        "period": ["2015Q1", "2019Q3"],
        "observed_inventory_revised": {
            name: production_data.summarize(inventory, start, end)
            for name, start, end in (
                ("training", "1997-04-01", "2013-10-01"), ("development", "2015-01-01", "2019-07-01"))
        },
        "observed_first_release": {key: fmean(items) for key, items in actual.items()},
        "worlds_per_law": len(worlds),
        "controls": CONTROLS, "fixed_fit": {},
    }
    private = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        cases = {name: model_case(development, name) for name in CONTROLS}
        for law in fit.LAWS:
            jobs = ((case, law, world, values[law], employment) for case in cases.values() for world in worlds)
            rows = iter(pool.map(batch, jobs, chunksize=4))
            results = {name: [next(rows) for _ in worlds] for name in CONTROLS}
            private[law] = results
            output["fixed_fit"][law] = {
                name: paired_development(items, results["pr19"], actual)
                for name, items in results.items()
            }
    (archive / f"fixed-fit-{len(worlds)}-histories.json").write_text(
        json.dumps(private, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
