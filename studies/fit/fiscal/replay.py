"""Replay the fiat fit on fresh paired worlds and keep individual paths private."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
from statistics import fmean

from studies.fit.growing.development import simulated_moments
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.replay import check
from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as public_fit, replay as public, statistics, timing, volume
from studies.fit.transition import replay as historical_inputs

HERE = Path(__file__).resolve().parent
TRAINING = tuple(range(162001, 162129))
DEVELOPMENT = tuple(range(163001, 163129))
CONTROLS = {
    "fiscal": {},
    "no_ei_response": dict(ei_response=False),
    "no_tax_response": dict(tax_response=False),
    "no_stabilizers": dict(ei_response=False, tax_response=False),
    "slack_ei": dict(ei_mode="slack"),
    "original_levy": dict(broad_levy=1300),
    "no_inherited_bonds": dict(inherited=False),
    "no_primary": dict(primary=False),
    "no_foreign_bonds": dict(foreign_bids=False),
    "no_rollover": dict(rollover_bps=0),
    "flow_stress": dict(portfolio_mode="portfolio"),
    "exhaustion": dict(portfolio_mode="exhaustion"),
    "fixed_buffer": dict(portfolio_mode="fixed_buffer"),
    "residual_appropriation": dict(joint_appropriation=False),
    "neutral_project_oil": dict(direct_oil=False),
    "neutral_bank_oil": dict(neutral_bank_oil=True),
    "neutral_both_oil": dict(direct_oil=False, neutral_bank_oil=True),
    "pooled_admission": dict(independent_admission=False),
    "residential_priority": dict(protect_residential=True),
    "no_later_drift": {},
    "pr18": {},
    "pr18_same_fit": {},
    "pr18_no_ei": dict(ei_response=False),
    "pr18_no_tax": dict(tax_response=False),
    "pr18_neither": dict(ei_response=False, tax_response=False),
}
FACTORIALS = {
    "pr18_ei_by_payroll_tax": ("pr18", "pr18_no_ei", "pr18_no_tax", "pr18_neither"),
    "ei_by_payroll_tax": ("fiscal", "no_ei_response", "no_tax_response", "no_stabilizers"),
    "project_by_bank_oil": ("fiscal", "neutral_project_oil", "neutral_bank_oil", "neutral_both_oil"),
}
PR18 = tuple(k for k in CONTROLS if k.startswith("pr18"))


@dataclass(frozen=True, slots=True)
class PreviousDesign(public_fit.model.Design):
    """Separate the two prior activity responses without changing the prior financing."""
    ei_response: bool = True
    tax_response: bool = True

    def service_planner(self, prior, **inputs):
        from . import programs
        return programs.plan(prior, ei_response=self.ei_response, tax_response=self.tax_response,
                             ei_mode="slack", **inputs)


COMMON = (*public.COMPARISONS, "debt_interest_gdp_share", "lagged_broad_2014_16",
          "public_hours_share_2015_18", "public_jobs_share_2015_18")


def selection(fit, result, signature, observed):
    """Bind the frozen training selection and confirmation to this input design."""
    if (result["training_sha256"] != signature or result["training"] != observed
            or result["grid"] != fit.grid() or set(result["fits"]) != set(fit.LAWS)
            or result["search"] != [fit.SEARCH[0], fit.SEARCH[-1]]
            or result["confirmation"] != [fit.CONFIRM[0], fit.CONFIRM[-1]]):
        raise ValueError("calibration input or design mismatch")
    selected = {}
    for law, entry in result["fits"].items():
        candidates = entry["candidates"] if "parameters" in entry else None
        if candidates is None:
            raise ValueError(f"no complete candidate for {law}")
        index = fit.select(candidates)
        if (index is None or len(candidates) != len(fit.grid())
                or index != entry["selected_index"] or entry["parameters"] != fit.grid()[index]
                or candidates[index]["score"] != entry["search"]["score"]
                or candidates[index]["passes"] != entry["search"]["passes"]
                or entry["passes"] != (entry["search"]["passes"] and entry["confirmation"]["passes"])):
            raise ValueError("inconsistent selected candidate")
        selected[law] = entry["parameters"]
    return selected


def paired_estimates(branches, worlds, weights):
    """Apply weights to matched worlds. An incomplete contrast has no estimate."""
    for rows in branches:
        if [r["world"] for r in rows] != list(worlds):
            raise ValueError("different paired histories")
    if any("failure" in r for rows in branches for r in rows):
        return None
    differences = []
    for rows in zip(*branches, strict=True):
        records = [r["metrics"] for r in rows]
        common = [key for key in records[0] if all(key in m for m in records[1:])]
        differences.append(dict(metrics={k: (None if any(m[k] is None for m in records)
            else sum(w*m[k] for w, m in zip(weights, records, strict=True))) for k in common}))
    return public.complete(differences)


def summarize(rows, worlds, *, actual=None, training=None, baseline=None):
    if [r["world"] for r in rows] != list(worlds):
        raise ValueError("missing, duplicate or reordered histories")
    failures = [r for r in rows if "failure" in r]
    result = dict(worlds=len(rows), failures=failures)
    if failures:
        return result
    stats = public.complete(rows)
    if training is not None:
        return dict(result, estimates=stats, checks=check(training, stats, len(rows)))
    errors = metrics.errors([r["trajectory"] for r in rows], actual)
    paired = paired_estimates((rows, baseline), worlds, (1, -1)) if baseline is not None else None
    return dict(result, estimates=stats, minus_fiscal=paired,
                rmse={key: value["rmse"] for key, value in errors.items()})


def batch(job):
    case, law, values, name, worlds, development, employment = job
    if name in PR18 and CONTROLS[name]:
        case = replace(case, policy=PreviousDesign(**public_fit.model.items(case.policy), **CONTROLS[name]))
    elif name not in PR18:
        case = replace(case, policy=replace(case.policy, **CONTROLS[name]))
    results = []
    for world in worlds:
        shocks = public_fit.tape(law, world, 90 if development else public_fit.END,
                                2 if development else 1)
        run = case.run(shocks, values, remove_drift=name == "no_later_drift")
        if run.failure:
            results.append(dict(world=world, failure=run.failure, completed=len(run.rows)-1))
            continue
        if len(run.rows) != len(shocks)+1:
            raise ArithmeticError("truncated successful history")
        series = volume.measure(run.rows, run.details)
        dates = metrics.DATES if development else range(1, public_fit.END+1)
        if development:
            trajectory = metrics.trajectory(series)
            sample = simulated_moments(series) | timing.annual_investment(run.allocations, employment)
            lagged = {quarter(t): employment[quarter(t-1)] for t in range(68, 88)}
            sample["lagged_broad_2014_16"] = timing.annual_investment(
                run.allocations, lagged)["I_2014_16"]
            for label in ("hours", "jobs"):
                def share(t):
                    g = run.details[t].services
                    public_amount = g.hours if label == "hours" else g.employment
                    market = getattr(case.policy.staff[t], "market_"+label)
                    amount = market * run.rows[t].produced/run.rows[t].potential
                    return 100*public_amount/(public_amount+amount)
                sample["public_"+label+"_share_2015_18"] = fmean(map(share, range(72, 88)))
        else:
            trajectory = None
            sample = measures(series, detail=False)
        sample.update(statistics.sample(run, series, case.policy, development=development))
        sample["no_capital_quarters"] = sum(run.details[t].services.capital_lots == 0 for t in dates)
        sample["end_inventory_over_market_output"] = run.rows[-1].inventory/run.rows[-1].produced
        for holder in ("domestic", "foreign", "central"):
            sample["gross_"+holder+"_share"] = (
                100*sample["issued_"+holder+"_ticks"]/sample["gross_issuance_ticks"]
                if sample["gross_issuance_ticks"] else None)
        sample = {key: sample[key] for key in COMMON if key in sample}
        if name not in PR18:
            from . import diagnostics

            sample.update(diagnostics.sample(run, series, case.policy, development=development))
        results.append(dict(world=world, metrics=sample, trajectory=trajectory))
    return results


def check_prefix(early, later):
    if (early.labour != later.labour[:68] or early.signals != later.signals[:67]
            or early.policy != replace(later.policy, staff=later.policy.staff[:68],
                census=later.policy.census[:68], signals=later.policy.signals[:67],
                deterioration=later.policy.deterioration[:67])):
        raise ArithmeticError("later observations changed training inputs")


def replay(paths, archive, jobs, calibration, stress=False):
    from . import diagnostics, fit

    outside_repository(archive)
    early, observed, signature = fit.prepare(paths, stress=stress)
    result = json.loads(calibration.read_text())
    selected = selection(fit, result, signature, observed)
    case, data, investment, gov, _, _, _, _ = fit.prepare(paths, development=True, stress=stress)
    check_prefix(early, case)
    actual, path = historical_inputs.observed(data, investment, paths[3], paths[4], paths[8])
    history = {k: actual[k] for k in KEYS + public.DIAGNOSTICS + ("lagged_broad_2014_16",)}
    history.update(public_fit.targets(data, development=True))
    history.update(public.historical(gov))
    history.update(diagnostics.historical(paths, gov))
    previous_fit = json.loads((HERE.parent/"public"/"calibration.json").read_text())
    _, previous_observed, previous_signature = public_fit.prepare(paths[:-1])
    previous_values = public.selection(previous_fit, previous_signature, previous_observed)
    previous, *_ = public_fit.prepare(paths[:-1], development=True)
    fingerprint = public_fit.fingerprint
    report = dict(training=observed, development=history, training_sha256=signature,
                  calibration_sha256=fingerprint(result), predecessor_sha256=fingerprint(previous_fit),
                  development_sha256=fingerprint([asdict(case), gov, path, history, data["employment"]]),
                  training_worlds=[TRAINING[0], TRAINING[-1]],
                  development_worlds=[DEVELOPMENT[0], DEVELOPMENT[-1]], laws={}, interactions={})
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in fit.LAWS:
            scenarios = [("training", early, selected[law], TRAINING)]
            for name in CONTROLS:
                if stress and name == "flow_stress":
                    continue
                parameters = previous_values[law] if name in PR18 and name != "pr18_same_fit" else selected[law]
                scenarios.append((name, previous if name in PR18 else case, parameters, DEVELOPMENT))
            tasks = [(config, law, values, "fiscal" if name == "training" else name,
                      worlds[i:i+4], name != "training", data["employment"] if name != "training" else None)
                     for name, config, values, worlds in scenarios for i in range(0, len(worlds), 4)]
            results = pool.map(batch, tasks)
            group = report["laws"][law] = {}
            paired_rows = {}
            factorial_branches = set(name for names in FACTORIALS.values() for name in names)
            for name, _, _, worlds in scenarios:
                rows = [row for _ in range(0, len(worlds), 4) for row in next(results)]
                with (archive/f"{law}-{name}.jsonl").open("x") as out:
                    for row in rows:
                        print(json.dumps(row, allow_nan=False), file=out)
                group[name] = summarize(rows, worlds, actual=path, baseline=paired_rows.get("fiscal"),
                                        training=observed if name == "training" else None)
                if name in factorial_branches:
                    paired_rows[name] = rows
            report["interactions"][law] = {}
            for label, names in FACTORIALS.items():
                estimate = paired_estimates([paired_rows[name] for name in names], DEVELOPMENT, (1,-1,-1,1))
                report["interactions"][law][label] = dict(cells=list(names), estimates=estimate)
    return report


if __name__ == "__main__":
    from . import fit

    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--calibration", type=Path, default=HERE/"calibration.json")
    print(json.dumps(replay(**vars(parser.parse_args())), indent=2, allow_nan=False))
