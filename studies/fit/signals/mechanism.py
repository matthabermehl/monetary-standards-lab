"""Paired interventions on the archived fiscal model. No parameter search."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
import json
from pathlib import Path
from statistics import fmean, geometric_mean
from unittest.mock import patch

from studies.fit.fiscal import external, fit, replay
from studies.fit.housing import model as housing
from studies.fit.labour.wds import outside_repository
from studies.fit.rolling import published
from studies.fit.rolling.targets import quarter
from studies.fit.yearahead import accounts, diagnostics, structural

END = structural.prior.END
WORLDS = replay.DEVELOPMENT[:8]
PRIMARY = ("baseline", "workers", "population", "staff", "hours", "hours_late", "people",
           "efficiency", "people_efficiency", "pooled", "working")
FOLLOWUP = ("population_fiscal", "population_housing")
ARMS = PRIMARY + FOLLOWUP


def release(state, last_imports):
    """After debt service and the auction, make all remaining cash spendable on goods."""
    return external.State(state.cash, 0, 0)


@dataclass(frozen=True)
class Intervention(published.Extension):
    arm: str
    housing_census: tuple = ()

    def step(self, arm, p, shock, rows, states, detail, previous, current, policy, signal, *, t, **kw):
        if t > END and self.arm == "pooled":
            policy = replace(policy, pooled_capacity=True)
        args = arm, p, shock, rows, states, detail, previous, current, policy, signal
        if t > END and self.arm in FOLLOWUP:
            original = housing.needs

            def needs(census, period, **options):
                return original(self.housing_census, period, **options)

            with patch.object(housing, "needs", needs):
                return super().step(*args, t=t, **kw)
        if t > END and self.arm == "working":
            # Local to this step and worker process. The normal fiscal code still settles trades.
            with patch.object(external, "replenish", release):
                return super().step(*args, t=t, **kw)
        return super().step(*args, t=t, **kw)


def rates(case):
    """Gross quarterly changes using the 67 transitions through 2013 Q4."""
    p, supply = case.policy, case.labour

    def factor(path, field):
        return (getattr(path[END], field) / getattr(path[0], field))**(1/END)
    return dict(hours=factor(supply, "hours"), workers=factor(supply, "workers"),
                total=factor(p.census, "total"),
                efficiency=geometric_mean(1+x.growth for x in supply[1:END+1]),
                **{key: factor(p.staff, key) for key in
                   ("market_hours", "market_jobs", "public_hours", "public_jobs")})


def perturb(case, q, arm):
    if arm not in ARMS or q not in accounts.SCORED:
        raise ValueError("unknown intervention or issue")
    if arm == "baseline":
        return case
    if arm in ("working", "pooled"):
        return replace(case, engine=Intervention(case.engine.news, arm))
    if arm in FOLLOWUP:
        growing = perturb(case, q, "population")
        fiscal, homes = (growing, case) if arm == "population_fiscal" else (case, growing)
        return replace(fiscal, engine=Intervention(case.engine.news, arm, homes.policy.census))
    rate = rates(case)
    people = arm in ("people", "people_efficiency")
    fields = []
    if people or arm in ("hours", "hours_late"):
        fields.append("market_hours")
    if people or arm == "staff":
        fields.extend(("public_jobs", "public_hours"))
    if people:
        fields.append("market_jobs")
    start = q if arm == "hours_late" else END
    staff, census, labour = map(list, (case.policy.staff, case.policy.census, case.labour))

    def trend(base, key, t):
        return getattr(base, key)*rate[key]**(t-start)

    for t in range(start+1, q+5):
        changes = {}
        if people or arm == "workers":
            changes["workers"] = trend(labour[start], "workers", t)
        if "market_hours" in fields:
            changes["hours"] = trend(labour[start], "hours", t)
        if arm in ("efficiency", "people_efficiency"):
            changes["growth"] = rate["efficiency"]-1
        labour[t] = replace(labour[t], **changes)
        staff[t] = replace(staff[t], **{k: round(trend(staff[start], k, t)) for k in fields})
        if people or arm == "population":
            census[t] = replace(census[t], total=round(trend(census[start], "total", t)))
    policy = replace(case.policy, census=tuple(census), staff=tuple(staff))
    return replace(case, policy=policy, labour=tuple(labour))


def match(row, original):
    if row != original:
        raise ValueError("unmatched archived control")


def one(task):
    q, arm, case, params, world = task
    run = case.run(structural.prior.tape("uniform", world, q+4, 2), params)
    levels = structural.levels(run, q) if len(run.rows) > q else []
    row = dict(issue=quarter(q), target=quarter(q+4), case=arm, law="uniform", world=world,
               failure=run.failure, last=quarter(len(run.rows)-1), levels=levels,
               value=None if run.failure else structural.annual(levels))
    trace = [dict(capacity=r.potential, produced=r.produced, quote=r.quote,
                  working=d.foreign.working, investor=d.foreign.investor,
                  service=float(d.services.service_volume), efficiency=r.efficiency)
             for r, d in zip(run.rows[q:], run.details[q:], strict=True)]
    return row, trace


def simulate(paths, archive, jobs, bank, originals):
    outside_repository(archive)
    outside_repository(originals)
    training, selected, panel = structural._diagnostic_inputs(paths, bank)
    cases = {q: structural.designs(training, panel[quarter(q)], q)["baseline"] for q in accounts.SCORED}
    issues = {quarter(q) for q in cases}
    controls = {}
    with originals.open() as source:
        for line in source:
            row = json.loads(line)
            if (row["law"] == "uniform" and row["case"] == "baseline"
                    and row["world"] in WORLDS and row["issue"] in issues):
                key = row["issue"], row["world"]
                if key in controls:
                    raise ValueError("duplicate archived control")
                controls[key] = row
    if len(controls) != len(cases)*len(WORLDS):
        raise ValueError("incomplete archived controls")
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    design = dict(rates=rates(training), final_efficiency=1+training.labour[-1].growth,
                  parameters=selected["uniform"], arms=ARMS, worlds=WORLDS)
    (archive/"design.json").write_text(json.dumps(design, indent=2, allow_nan=False)+"\n")
    with ProcessPoolExecutor(max_workers=jobs) as pool, (archive/"paths.jsonl").open("x") as out:
        for arm in ARMS:
            tasks = [(q, arm, perturb(case, q, arm), selected["uniform"], w)
                     for q, case in cases.items() for w in WORLDS]
            for row, trace in pool.map(one, tasks, chunksize=4):
                base = controls[row["issue"], row["world"]]
                if arm == "baseline":
                    match(row, base)
                    if row["failure"]:
                        raise ValueError("interrupted control")
                if arm == "hours_late" and row["levels"] and row["levels"][0] != base["levels"][0]:
                    raise ValueError("changed nowcast")
                out.write(json.dumps(dict(row, trace=trace), allow_nan=False)+"\n")
            out.flush()
            print(arm, len(tasks), flush=True)


def read_paths(archive):
    """Require one attempt for every scheduled arm, issue and paired world."""
    schedule = [(arm, q, w) for arm in ARMS for q in accounts.SCORED for w in WORLDS]
    paths = {}
    with (archive/"paths.jsonl").open() as source:
        for (arm, q, world), line in zip(schedule, source, strict=True):
            row = json.loads(line)
            if (row["case"], row["issue"], row["world"], row["law"], row["target"]) != (
                    arm, quarter(q), world, "uniform", quarter(q+4)):
                raise ValueError("missing or reordered branch")
            if not row["failure"] and (row["last"] != row["target"] or len(row["trace"]) != 5
                    or structural.annual(row["levels"]) != row["value"]):
                raise ValueError("inconsistent annual path")
            paths[arm, q, world] = row
    return paths


def metrics(predicted, observed):
    errors = [p-o for p, o in zip(predicted, observed, strict=True)]
    return dict(mean=fmean(predicted), bias=fmean(errors), mae=fmean(map(abs, errors)))


def score(archive, releases, cpi):
    paths = read_paths(archive)
    if any(r["failure"] for (arm, q, w), r in paths.items() if arm == "baseline"):
        raise ValueError("interrupted control")
    actual = accounts._outcomes(accounts._volumes(releases), accounts._prices(cpi))
    dates = [quarter(q+4) for q in accounts.SCORED]
    y = [actual[quarter(q)]["Y"] for q in accounts.SCORED]
    report = dict(targets=dates, observed=y, arms={})
    for arm in ARMS:
        rows = [paths[arm, q, w] for q in accounts.SCORED for w in WORLDS]
        failures = [dict(issue=r["issue"], world=r["world"], reason=r["failure"])
                    for r in rows if r["failure"]]
        if failures:
            report["arms"][arm] = dict(failures=failures)
            continue
        groups = [structural.summary([paths[arm, q, w] for w in WORLDS], WORLDS)["means"]
                  for q in accounts.SCORED]
        forecasts = {k: [g[k] for g in groups] for k in groups[0]}
        scores = {k: metrics(series, [actual[quarter(q)][k] for q in accounts.SCORED])
                  for k, series in forecasts.items() if None not in series}
        base = [paths["baseline", q, w] for q in accounts.SCORED for w in WORLDS]
        paired = [fmean(paths[arm, q, w]["value"]["Y"]-paths["baseline", q, w]["value"]["Y"]
                        for q in accounts.SCORED) for w in WORLDS]
        traces = [r["trace"] for r in rows]
        growth = {k: fmean(100*(t[-1][k]/t[0][k]-1) for t in traces)
                  for k in ("produced", "capacity", "efficiency", "service")}
        report["arms"][arm] = dict(
            scores=scores, y=forecasts["Y"], world_mean_changes=paired,
            direction=diagnostics.changes(forecasts["Y"], y, dates),
            by_year={year: metrics([p for p, d in zip(forecasts["Y"], dates) if d.startswith(year)],
                                   [v for v, d in zip(y, dates) if d.startswith(year)])
                     for year in sorted({d[:4] for d in dates})},
            annual_growth=growth,
            cash_below_one_lot=sum(x["working"] < x["quote"] for t in traces for x in t),
            changed_levels=sum(r["levels"] != b["levels"] for r, b in zip(rows, base, strict=True)),
            changed_exports=sum(x["X"] != z["X"] for r, b in zip(rows, base, strict=True)
                                for x, z in zip(r["levels"], b["levels"], strict=True)))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--releases", type=Path, required=True)
    args = parser.parse_args()
    simulate(args.paths, args.archive, args.jobs, args.bank, args.originals)
    report = score(args.archive, args.releases, args.paths[4])
    (args.archive/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
