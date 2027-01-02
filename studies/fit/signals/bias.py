"""Reconcile the year-ahead uniform fiscal baseline to its dated GDP errors."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from math import isclose
from pathlib import Path
from statistics import fmean

from studies.fit.labour.wds import outside_repository
from studies.fit.public import volume
from studies.fit.rolling.targets import quarter, release
from studies.fit.yearahead import accounts, structural

WORLDS = structural.replay.DEVELOPMENT[:32]


def check(a, b, label):
    if not isclose(a, b, rel_tol=0, abs_tol=1e-9):
        raise ValueError(f"{label} mismatch")


def contributions(points):
    """Scale quarterly percentage-point contributions to the annual opening."""
    base, *later = points
    parts = dict.fromkeys(base.contribution._fields, 0.)
    previous = base.output
    for point in later:
        check(sum(point.contribution), point.output / previous - 1, "quarterly Fisher")
        for k, v in point.contribution._asdict().items():
            parts[k] += 100 * v * previous / base.output
        previous = point.output
    check(sum(parts.values()), 100 * (previous / base.output - 1), "annual Fisher")
    return parts


def trace(job):
    q, case, params, world, saved = job
    run = case.run(structural.prior.tape("uniform", world, q+4, 2), params)
    if run.failure or structural.levels(run, q) != saved:
        raise ValueError("baseline replay differs from saved path")
    points = volume.measure(run.rows[q-1:], run.details[q-1:])
    path = [v.output / points[0].output for v in points[1:]]
    parts = contributions(points[1:])
    rows = run.rows[q:q+5]
    nominal = points[1].nominal
    h, b, ip, gi, _ = run.allocations[q]
    quote = rows[0].quote
    opening = dict(C=nominal.consumption, G=nominal.government, H=h*quote,
                   B=b*quote, IP=ip*quote, GI=gi*quote, X=nominal.exports, M=nominal.imports)
    weights = {k: v / nominal.output for k, v in opening.items()}
    return dict(issue=quarter(q), world=world, path=path, parts=parts, weights=weights,
                production=[r.produced for r in rows],
                inventory=[r.inventory for r in rows],
                population=[p.total for p in case.policy.census[q:q+5]],
                public_hours=[s.public_hours for s in case.policy.staff[q:q+5]],
                market_hours=[s.market_hours for s in case.policy.staff[q:q+5]])


def replay(paths, bank, engine, archive, jobs):
    outside_repository(archive)
    saved = defaultdict(dict)
    issues = {quarter(q): q for q in accounts.SCORED}
    with (engine / "paths.jsonl").open() as data:
        for line in data:
            r = json.loads(line)
            if (r["case"], r["law"]) != ("baseline", "uniform") or r["issue"] not in issues:
                continue
            q = issues[r["issue"]]
            if r["failure"] or r["target"] != quarter(q+4) or r["world"] in saved[q]:
                raise ValueError("invalid archived path")
            saved[q][r["world"]] = r["levels"]
    training, selected, panel = structural._diagnostic_inputs(paths, bank)
    tasks = []
    for q in accounts.SCORED:
        if set(saved[q]) != set(WORLDS):
            raise ValueError("incomplete baseline")
        case = structural.designs(training, panel[quarter(q)], q)["baseline"]
        tasks.extend((q, case, selected["uniform"], w, saved[q][w]) for w in WORLDS)
    with archive.open("x") as out, ProcessPoolExecutor(max_workers=jobs) as pool:
        for row in pool.map(trace, tasks, chunksize=4):
            out.write(json.dumps(row, allow_nan=False)+"\n")


def bridge(path, observed, first_base):
    """Split model minus observed growth equally over the two substitution orders."""
    x, y = path[0], path[-1]
    a, b = observed[0], observed[-1]
    result = dict(target=50*(y-b)*(1/x+1/a),
                  base_forecast=50*(y+b)*(1/x-1/first_base),
                  base_update=50*(y+b)*(1/first_base-1/a))
    error = 100*(y/x-b/a)
    check(sum(result.values()), error, "endpoint")
    return dict(result, error=error)


def growth(path):
    return 100*(path[-1]/path[0]-1)


def increments(path):
    return [100*(b-a)/path[0] for a, b in zip(path, path[1:])]


def mean_record(records):
    return {k: fmean(r[k] for r in records) for k in records[0]}


def diagnose(q, rows, panels, forecast, outcomes):
    issue = quarter(q)
    if sorted(r["world"] for r in rows) != list(WORLDS):
        raise ValueError("incomplete replay")
    if outcomes["dates"][issue] != release(q+4) or forecast["target"] != quarter(q+4):
        raise ValueError("wrong outcome date or target")
    # Use a separate, same-vintage q-1 anchor for every source and every path.
    def ratios(v, end):
        return [float(panels[v][t]["Y"] / panels[v][q-1]["Y"]) for t in range(q, end+1)]

    first_base = ratios(q, q)[0]
    paths = [r["path"] for r in rows]
    model = forecast["structural"]["baseline"]
    check(fmean(map(growth, paths)), model["Y"], "saved forecast")
    parts = mean_record([r["parts"] for r in rows])
    check(sum(parts.values()), model["Y"], "contributions")
    check(parts["imported_goods"], -parts["imports"], "import offset")
    weights = mean_record([r["weights"] for r in rows])
    result = dict(issue=issue, target=quarter(q+4), base_date=release(q), first_base=first_base,
                  forecast=model, fisher=parts, weights=weights,
                  model_path=[fmean(x) for x in zip(*paths, strict=True)],
                  model_steps=[fmean(x) for x in zip(*map(increments, paths), strict=True)],
                  frozen={k: len({x for r in rows for x in r[k]}) == 1
                          for k in ("population", "market_hours", "public_hours")})
    for name, v in (("first", q+4), ("revised", accounts.ISSUES[-1])):
        actual = ratios(v, q+4)
        rates = {k: growth([float(panels[v][t][k]) for t in (q, q+4)])
                 for k in ("Y", *weights)}
        for k in accounts.REAL:
            check(rates[k], outcomes[name][issue][k], "saved outcome")
        split = mean_record([bridge(path, actual, first_base) for path in paths])
        check(split["error"], model["Y"]-rates["Y"], "mean error")
        # A scale comparison using simulated opening nominal shares. No Canadian
        # chain components are added. Keep the unmatched difference explicit.
        proxy = {k: w*rates[k] for k, w in weights.items()}
        proxy["unmatched"] = rates["Y"]-sum(proxy.values())
        result[name] = dict(date=release(v), path=actual, steps=increments(actual),
                            rates=rates, bridge=split, proxy=proxy)
    return result


def report(archive, releases, final):
    panels = accounts._volumes(releases)
    outcomes = json.loads((final/"outcomes.json").read_bytes())
    forecasts = json.loads((final/"forecasts.json").read_bytes())
    grouped = defaultdict(list)
    with archive.open() as f:
        for line in f:
            row = json.loads(line)
            grouped[row["issue"]].append(row)
    return [diagnose(q, grouped[quarter(q)], panels, forecasts[quarter(q)], outcomes)
            for q in accounts.SCORED]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    structural.fit.arguments(parser)
    for key in ("bank", "engine", "releases", "final"):
        parser.add_argument("--"+key, required=True, type=Path)
    args = parser.parse_args()
    replay(args.paths, args.bank, args.engine, args.archive, args.jobs)
    print(json.dumps(report(args.archive, args.releases, args.final), allow_nan=False, indent=2))
