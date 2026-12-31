"""Annual operating and capital accounts and a cash-only import decomposition."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from studies.fit.public import fit as original, replay as prior, volume
from . import fit, import_use, replay, sources

YEARS = range(2014, 2019)


def annual_history(panel, government, year):
    dates = [f"{year}-Q{q}" for q in range(1, 5)]
    y = sum(government["gdp_nominal"][t] for t in dates)

    def share(values):
        return float(100*sum(values[t] for t in dates)/y)

    out = {"grant": share(panel["federal_provincial_grants_paid"])}
    for label, total, part in (("capital", "government_investment_nominal", "fixed_capital"),
                               ("operations", "government_consumption_nominal", "final_expenditure")):
        out["federal_"+label] = share(panel["federal_"+part])
        out["provincial_territorial_"+label] = share(panel["provincial_"+part])
        out["nonfederal_"+label] = share(government[total])-out["federal_"+label]
    return out


def sample(run):
    if run.failure or len(run.rows) != 91:
        raise ValueError("complete fiscal replay required")
    series = volume.measure(run.rows, run.details)
    out = {}
    for year in YEARS:
        start = (year-1997)*4
        dates = range(start, start+4)
        y = sum(series[t].nominal.output for t in dates)
        out[f"{year}_grant"] = 100*sum(run.details[t].auction.grant for t in dates)/y
        for i, level in enumerate(("federal", "nonfederal")):
            results = [run.details[t].paid[i] for t in dates]
            out[f"{year}_{level}_operations"] = 100*sum(x.consumption_ticks for x in results)/y
            out[f"{year}_{level}_capital"] = 100*sum(x.capital_lots*x.price for x in results)/y
    # Use the scored window only. Existing payment and inventory records stay intact.
    dates = range(72, 91)
    y = sum(series[t].nominal.output for t in dates)
    bills = [sum(run.details[t].trade.import_cost) for t in dates]
    for control in (True, False):
        grouped = [import_use.allocate(bill, all_household=control) for bill in bills]
        if any(sum(g.values()) != bill for bill, g in zip(bills, grouped, strict=True)):
            raise ArithmeticError("import cash changed during reclassification")
        for key in import_use.USES:
            out[("pooled_" if control else "allocated_")+key] = 100*sum(g[key] for g in grouped)/y
    return out


def block(job):
    case, law, values, worlds = job
    records = []
    for world in worlds:
        run = case.run(original.tape(law, world, 90, 2), values)
        records.append(dict(world=world, failure=run.failure) if run.failure else
                       dict(world=world, metrics=sample(run)))
    return records


def accounts(paths, calibration, jobs):
    early, observations, signature = fit.prepare(paths)
    cal = json.loads(calibration.read_text())
    selected = replay.selection(fit, cal, signature, observations)
    case, _, _, gov, *_ = fit.prepare(paths, development=True)
    replay.check_prefix(early, case)
    panel = sources.load_inputs(paths[-1]/"government", split="retrospective")
    result = dict(calibration_sha256=original.fingerprint(cal),
                  observations_sha256=original.fingerprint([panel, gov]),
                  annual={year: annual_history(panel, gov, year) for year in YEARS},
                  import_bps=dict(zip(import_use.USES, import_use.CANADIAN_BPS, strict=True)), laws={})
    worlds = replay.DEVELOPMENT
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in fit.LAWS:
            tasks = [(case, law, selected[law], worlds[i:i+4]) for i in range(0, len(worlds), 4)]
            rows = [row for group in pool.map(block, tasks) for row in group]
            if [r["world"] for r in rows] != list(worlds):
                raise ValueError("incomplete annual comparison")
            failures = [r for r in rows if "failure" in r]
            result["laws"][law] = dict(worlds=len(rows), failures=failures,
                                       estimates=None if failures else prior.complete(rows))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=14, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--calibration", type=Path, default=replay.HERE/"calibration.json")
    print(json.dumps(accounts(**vars(parser.parse_args())), indent=2, allow_nan=False))
