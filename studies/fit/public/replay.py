"""Paired fiat-only replays. Keep individual histories outside the repository."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, fields, replace
import json
from pathlib import Path
from statistics import fmean

from studies.fit.adaptive import conditions
from studies.fit.growing.development import simulated_moments
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.replay import check, summaries
from studies.fit.housing import model as previous, volume as previous_volume
from studies.fit.investment.fit import LAWS
from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.renewal import measurement
from studies.fit.transition import model as engine, replay as old
from . import fit, statistics, timing, volume

HERE = Path(__file__).resolve().parent
TRAINING = tuple(range(152001, 152129))
DEVELOPMENT = tuple(range(153001, 153129))
CONTROLS = {
    "public": {}, "no_primary": dict(primary=False), "no_bonds": dict(borrowing=False),
    "no_foreign_bonds": dict(foreign_bids=False), "fixed_border_fx": dict(fixed_fx=True),
    "fixed_border_oil": dict(fixed_commodity=True), "neutral_private_oil": dict(oil_sensitive=False),
    "neutral_developer": dict(residential_market=False), "no_stabilizers": dict(stabilizers=False),
    "no_later_drift": {}, "stronger_revenue": dict(broad_levy=1900),
    "full_pass_through": dict(pass_through=1.), "pr17": {},
    "shared_budget": dict(joint_appropriation=True),
    "foreign_working_cash": dict(cash_buffer_bps=1000),
    "funded_contracts": dict(cash_buffer_bps=1000, joint_appropriation=True, broad_levy=1900),
    "funded_no_primary": dict(cash_buffer_bps=1000, joint_appropriation=True,
                              broad_levy=1900, primary=False),
    "funded_no_foreign": dict(cash_buffer_bps=1000, joint_appropriation=True,
                              broad_levy=1900, foreign_bids=False),
}
DIAGNOSTICS = ("I_2014_16", "asset_residential_2014_16", "asset_government_2014_16",
               "asset_business_structures_equipment_2014_16", "asset_business_ip_2014_16",
               "asset_npish_2014_16")
CHANNELS = ("government_balance_gdp_share", "gross_receipts_gdp_share", "new_capital_plans_gdp_share",
            "government_consumption_gdp_share", "government_investment_gdp_share",
            "government_revenue_gdp_share", "transfers_gdp_share", "unfunded_gdp_share",
            "debt_gdp_share", "gross_issuance_gdp_share", "exports_gdp_share", "imports_gdp_share",
            "debt_central_share", "debt_foreign_share", "debt_domestic_share",
            "public_hours_share", "no_capital_quarters", "net_exports_gdp_share",
            "gross_domestic_share", "gross_central_share", "gross_foreign_share",
            "deferred_capital_lots_end", "end_inventory_over_market_output")
COMPARISONS = KEYS + fit.AUX + DIAGNOSTICS + CHANNELS


def historical(gov):
    dates = [quarter(i).replace("Q", "-Q") for i in metrics.DATES]

    def total(key):
        return sum(gov[key][d] for d in dates)

    result = {k+"_gdp_share": float(100*total(k+"_nominal")/total("gdp_nominal"))
              for k in ("government_consumption", "government_investment")}
    for k in ("government_revenue", "government_transfers", "government_debt_interest"):
        result[k+"_gdp_share"] = float(100*total(k)/total("gdp_nominal"))
    for label in ("hours", "jobs"):
        result["public_"+label+"_share_2015_18"] = fmean(
            100*gov["government_"+label][str(y)]/gov["economy_"+label][str(y)] for y in range(2015, 2019))
    return result


def selection(result, signature, observed):
    if (result["training_sha256"] != signature or result["training"] != observed
            or result["grid"] != fit.grid() or set(result["fits"]) != set(LAWS)
            or result["search"] != [fit.SEARCH[0], fit.SEARCH[-1]]
            or result["confirmation"] != [fit.CONFIRM[0], fit.CONFIRM[-1]]):
        raise ValueError("calibration input or design mismatch")
    selected = {}
    for law, entry in result["fits"].items():
        if "parameters" not in entry:
            raise ValueError("no complete candidate")
        index = fit.select(entry["candidates"])
        if (index != entry["selected_index"] or len(entry["candidates"]) != len(fit.grid())
                or entry["parameters"] != fit.grid()[index]
                or entry["candidates"][index]["score"] != entry["search"]["score"]
                or entry["passes"] != (entry["search"]["passes"] and entry["confirmation"]["passes"])):
            raise ValueError("inconsistent selected candidate")
        selected[law] = entry["parameters"]
    return selected


def legacy(case, values, basis, data, policy, prices, foreign):
    # Reconstruct the saved fiat benchmark. Only this predecessor uses
    # observed lagged export growth and its original pooled labour path.
    plan = previous.Design(**{f.name: getattr(case.policy, f.name) for f in fields(previous.Design)})
    p = fit.prior.config(values, basis)
    supply = fit.prior.adjusted(measurement.path(data, p, horizon=90), values["drift"])
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], 90)
    return p, supply, plan, signals


def batch(job):
    case, law, values, name, worlds, development, employment = job
    if name != "pr17":
        case = replace(case, policy=replace(case.policy, **CONTROLS[name]))
    rows = []
    for world in worlds:
        shocks = fit.tape(law, world, 90 if development else fit.END, 2 if development else 1)
        if name == "pr17":
            run = engine.simulate("F", shocks, *case, extension=previous)
        else:
            run = case.run(shocks, values, remove_drift=name == "no_later_drift")
        if run.failure:
            rows.append(dict(world=world, failure=run.failure, completed=len(run.rows)-1))
            continue
        if len(run.rows) != len(shocks)+1:
            raise ArithmeticError("truncated successful history")
        series = (previous_volume if name == "pr17" else volume).measure(run.rows, run.details)
        path = None
        if development:
            path = metrics.trajectory(series)
            sample = simulated_moments(series) | timing.annual_investment(run.allocations, employment)
            lagged = {quarter(t): employment[quarter(t-1)] for t in range(68, 88)}
            sample["lagged_broad_2014_16"] = timing.annual_investment(run.allocations, lagged)["I_2014_16"]
        else:
            sample = measures(series, detail=False)
        if name != "pr17":
            sample.update(statistics.sample(run, series, case.policy, development=development))
            dates = metrics.DATES if development else range(1, fit.END+1)
            sample["no_capital_quarters"] = sum(run.details[t].services.capital_lots == 0 for t in dates)
            sample["end_inventory_over_market_output"] = run.rows[-1].inventory/run.rows[-1].produced
            for holder in ("domestic", "foreign", "central"):
                sample["gross_"+holder+"_share"] = (
                    100*sample["issued_"+holder+"_ticks"]/sample["gross_issuance_ticks"]
                    if sample["gross_issuance_ticks"] else None)
            if development:
                for label in ("hours", "jobs"):
                    def share(t):
                        g = run.details[t].services
                        public = g.hours if label == "hours" else g.employment
                        market = getattr(case.policy.staff[t], "market_"+label)
                        hours = market * run.rows[t].produced/run.rows[t].potential
                        return 100*public/(public+hours)
                    sample["public_"+label+"_share_2015_18"] = fmean(map(share, range(72, 88)))
        rows.append(dict(world=world, metrics=sample, trajectory=path))
    return rows


def complete(rows):
    # Never average only survivors or silently omit zero-base observations.
    stats = summaries([r["metrics"] for r in rows])
    for record in stats.values():
        if record["n"] != len(rows):
            record.update(mean=None, mcse=None)
    return stats


def summarize(rows, worlds, *, actual=None, training=None, baseline=None):
    if [r["world"] for r in rows] != list(worlds):
        raise ValueError("missing, duplicate or reordered histories")
    failures = [r for r in rows if "failure" in r]
    result = dict(worlds=len(rows), failures=failures)
    if failures:
        return result
    stats = complete(rows)
    if training is not None:
        return dict(result, estimates=stats, checks=check(training, stats, len(rows)))
    errors = metrics.errors([r["trajectory"] for r in rows], actual)
    if baseline is None:
        return dict(result, estimates=stats, errors=errors)
    if [r["world"] for r in baseline] != list(worlds):
        raise ValueError("different paired histories")
    paired = None
    if not any("failure" in r for r in baseline):
        def differences(a, b):
            return {k: (a[k]-b[k] if None not in (a[k], b[k]) else None)
                    for k in COMPARISONS if k in a and k in b}
        pairs = [dict(metrics=differences(a["metrics"], b["metrics"]))
                 for a, b in zip(rows, baseline, strict=True)]
        paired = complete(pairs)
    return dict(result, estimates={k: stats[k] for k in COMPARISONS if k in stats},
                minus_public=paired, rmse={k: v["rmse"] for k, v in errors.items()})


def replay(paths, archive, jobs, calibration):
    outside_repository(archive)
    early, observed, signature = fit.prepare(paths)
    result = json.loads(calibration.read_text())
    selected = selection(result, signature, observed)
    case, data, investment, gov, basis, prices, foreign, policy = fit.prepare(paths, development=True)
    if (early.labour != case.labour[:68] or early.signals != case.signals[:67]
            or early.policy != replace(case.policy, staff=case.policy.staff[:68],
                                       census=case.policy.census[:68], signals=case.policy.signals[:67])):
        raise ArithmeticError("later observations changed training inputs")
    actual, path = old.observed(data, investment, paths[3], paths[4], paths[8])
    history = {k: actual[k] for k in KEYS + DIAGNOSTICS + ("lagged_broad_2014_16",)}
    history.update(fit.targets(data, development=True))
    history.update(historical(gov))
    previous_fit = json.loads((HERE.parent/"housing"/"calibration.json").read_text())
    report = dict(training=observed, development=history, training_sha256=signature,
                  calibration_sha256=fit.fingerprint(result), predecessor_sha256=fit.fingerprint(previous_fit),
                  development_sha256=fit.fingerprint([asdict(case), gov, path, history, data["employment"]]),
                  training_worlds=[TRAINING[0], TRAINING[-1]],
                  development_worlds=[DEVELOPMENT[0], DEVELOPMENT[-1]], laws={})
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in LAWS:
            prior = legacy(case, previous_fit["fits"][law]["housing"]["parameters"],
                           basis, data, policy, prices, foreign)
            scenarios = [("training", early, TRAINING)] + [
                (name, prior if name == "pr17" else case, DEVELOPMENT) for name in CONTROLS]
            tasks = [(config, law, selected[law], "public" if name == "training" else name,
                      worlds[i:i+4], name != "training", data["employment"] if name != "training" else None)
                     for name, config, worlds in scenarios for i in range(0, len(worlds), 4)]
            results = pool.map(batch, tasks)
            group = report["laws"][law] = {}
            baseline = None
            for name, _, worlds in scenarios:
                rows = [row for _ in range(0, len(worlds), 4) for row in next(results)]
                with (archive/f"{law}-{name}.jsonl").open("x") as out:
                    for row in rows:
                        print(json.dumps(row, allow_nan=False), file=out)
                group[name] = summarize(rows, worlds, actual=path, baseline=baseline,
                                        training=observed if name == "training" else None)
                if name == "public":
                    baseline = rows
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--calibration", type=Path, default=HERE/"calibration.json")
    print(json.dumps(replay(**vars(parser.parse_args())), indent=2, allow_nan=False))
