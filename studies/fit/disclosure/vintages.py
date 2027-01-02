"""Compare annual Canadian expenditure growth between adjacent published editions."""
import argparse
import csv
import json
from datetime import date
from itertools import pairwise
from math import isclose, prod
from pathlib import Path
from statistics import mean

from evidence.ingest.metadata import WDS, coordinate
from studies.fit.canada import panel
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.signals import acquire
from studies.fit.signals.acquire import REAL
from studies.fit.yearahead import accounts

WINDOW = 12
MAJOR = 0.25  # pp mean absolute revision over the previous 12 targets
EARLY = range(62, 71)  # 2012Q3 through 2014Q3


def early(folder, capture=False):
    """Extend the archive to the oldest release member in the table."""
    requests = {"cube": targets.metadata_requests()["cube"]}

    def read(get):
        cubes = get("cube")
        result = {}
        for t in EARLY:
            day, member, _ = acquire._vintage(
                cubes[0], bank.quarter_end(targets.quarter(t+1)), bank.quarter_end(targets.quarter(t)))
            specs = {}
            for k in REAL:
                mid, label = targets.MEMBERS[k]
                specs[k] = panel.Spec(panel.VINTAGE, (1, 1, 1, mid, member),
                                      ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                                       panel.english_date(day.isoformat())))
            name = f"metadata-{t}"
            requests[name] = (WDS + "getSeriesInfoFromCubePidCoord", [
                dict(productId=s.table, coordinate=coordinate(s.members)) for s in specs.values()])
            ids = acquire._vectors(cubes, specs, get(name))
            periods = panel.periods(count=t+1)
            requests[str(t)] = acquire._slice([ids[k] for k in REAL], periods[-1])
            rows = get(str(t))
            if len(rows) != len(REAL):
                raise ValueError("wrong volume count")
            levels = {k: acquire._series(rows, specs[k], ids[k], periods)[0] for k in REAL}
            result[day.isoformat()] = [{k: levels[k][p] for k in REAL} for p in periods]
        return result

    wds.outside_repository(folder)
    if capture:
        return wds.capture(folder, requests, read)
    return wds.replay(folder, requests, read, require_timezone=True)


def load(rolling, volumes, archive, capture=False):
    panels = early(archive, capture)
    for t, levels in accounts._volumes(rolling).items():
        panels[targets.release(t)] = levels
    for t in range(91, 119):  # 2019Q4 to 2026Q3, inclusive
        issue = targets.quarter(t+1)
        data = acquire.replay_volumes(volumes / issue)
        if data["issue"] != issue:
            raise ValueError("wrong edition")
        panels[data["release"]] = [data["history"][targets.quarter(i)] for i in range(t+1)]
    if len(panels) != 57:
        raise ValueError("expected 57 distinct editions")
    return panels


def growth(rows, t, key):
    if t < 4:
        raise ValueError("missing four-quarter base")
    return 100 * (float(rows[t][key]) / float(rows[t-4][key]) - 1)


def compare(previous, old, release, new):
    """Record all common annual rates, even unchanged ones. Exclude new estimates."""
    v = len(new) - 1
    if len(old) != v or not previous < release:
        raise ValueError("expected consecutive editions")
    for day, t in ((previous, v-1), (release, v)):
        if not bank.quarter_end(targets.quarter(t)) < date.fromisoformat(day) <= bank.quarter_end(
                targets.quarter(t+1)):
            raise ValueError("release outside its publication quarter")
    result = []
    for t in range(4, v):
        for key in REAL:
            before, after = growth(old, t, key), growth(new, t, key)
            result.append(dict(previous_release=previous, release=release, issue=targets.quarter(t-4),
                               target=targets.quarter(t), age=v-t, series=key,
                               before=before, after=after, revision=after-before))
    return result


def events(rows):
    """Keep the last three years of previously published targets at every release."""
    groups = {}
    for row in rows:
        if row["age"] <= WINDOW:
            groups.setdefault((row["release"], row["series"]), []).append(row)
    result = []
    for (day, key), panel_rows in groups.items():
        if sorted(r["age"] for r in panel_rows) != list(range(1, WINDOW+1)):
            raise ValueError("incomplete or duplicate comparison window")
        changes = [r["revision"] for r in panel_rows]
        magnitude = mean(map(abs, changes))
        latest = max(r["target"] for r in panel_rows)
        result.append(dict(previous_release=panel_rows[0]["previous_release"], release=day,
                           series=key, cadence=int(latest.endswith("Q2")), latest_prior=latest,
                           targets=len(changes), changed=sum(d != 0 for d in changes),
                           mean_revision=mean(changes), mean_abs=magnitude,
                           major=int(magnitude >= MAJOR)))
    return result


def write_csv(path, rows):
    with path.open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def breadth(rows):
    """Count concentrated changes as well as broad revisions over a fixed window."""
    groups = {}
    for r in rows:
        groups.setdefault((r["release"], r["series"]), []).append(r)
    result = []
    for (day, key), group in groups.items():
        peak = max(group, key=lambda r: abs(r["revision"]))
        hits = [r for r in group if abs(r["revision"]) >= MAJOR]
        result.append(dict(release=day, series=key, comparable=len(group), large=len(hits),
                           older_large=sum(r["age"] > WINDOW for r in hits),
                           peak_target=peak["target"], peak_revision=peak["revision"]))
    return result


def cohort(panels, rows):
    """Reconcile the exposed 12 outcomes with the published forecast errors."""
    end = "2026-02-27"
    selected = {"2024-11-29", "2025-11-28"}
    with (Path(__file__).parents[1] / "signals/gdp-errors.csv").open() as handle:
        errors = {(r["target"], r["vintage"]): float(r["fixed"])
                  for r in csv.DictReader(handle) if r["window"] == "evaluation"}
    changes = [r for r in rows if r["series"] == "Y" and r["release"] <= end
               and "2023Q1" <= r["target"] <= "2025Q4"]
    endpoints = []
    for i, target in enumerate(bank.quarters("2023Q1", "2025Q4")):
        t = bank.quarter_index(target) - bank.quarter_index("1997Q1")
        first, = [day for day, levels in panels.items() if len(levels) == t+1]

        def compound(day):
            levels = panels[day]
            return 100 * (prod(float(levels[j]["Y"]) / float(levels[j-1]["Y"])
                               for j in range(t-3, t+1)) - 1)

        first_rate, last_rate = compound(first), compound(end)
        steps = [r for r in changes if r["target"] == target]
        net = last_rate - first_rate
        if (len(steps) != 11-i or
                not isclose(sum(r["revision"] for r in steps), net, abs_tol=1e-9) or
                abs(2 - first_rate - errors[target, "first"]) > 0.00000051 or
                abs(2 - last_rate - errors[target, "revised"]) > 0.00000051):
            raise ValueError(f"failed endpoint reconciliation for {target}")
        endpoints.append(dict(target=target, first_release=first, first=first_rate, end=last_rate,
                              net=net, steps=len(steps)))
    net = sum(r["net"] for r in endpoints)
    gross = sum(abs(r["revision"]) for r in changes)
    pair = [r["revision"] for r in changes if r["release"] in selected]
    return endpoints, dict(net=net, gross=gross, two_net=sum(pair), two_gross=sum(map(abs, pair)),
                           net_share=sum(pair)/net if net else None,
                           gross_share=sum(map(abs, pair))/gross if gross else None)


def predict(releases):
    """One release ahead, using only the previous edition and earlier outcomes."""
    prior = []
    result = []
    for row in releases:
        if row["series"] != "Y":
            continue
        if prior and prior[-1]["release"] != row["previous_release"]:
            raise ValueError("nonconsecutive history")
        if len(prior) >= 12:
            fall = prior[-1]["latest_prior"].endswith("Q1")
            group = [r for r in prior if r["cadence"] == fall]
            for key, sample in (("pooled", prior), ("calendar", group)):
                result.append(dict(as_of=prior[-1]["release"], release=row["release"], model=key,
                                   fall=int(fall), n=len(sample),
                                   magnitude=mean(r["mean_abs"] for r in sample),
                                   signed=mean(r["mean_revision"] for r in sample),
                                   probability=(sum(r["major"] for r in sample)+0.5)/(len(sample)+1),
                                   actual_magnitude=row["mean_abs"], actual_signed=row["mean_revision"],
                                   actual_major=row["major"]))
        prior.append(row)
    return result


def scores(forecasts):
    result = {}
    for model in ("pooled", "calendar"):
        rows = [r for r in forecasts if r["model"] == model]
        result[model] = dict(n=len(rows),
            magnitude_mae=mean(abs(r["magnitude"]-r["actual_magnitude"]) for r in rows),
            signed_mae=mean(abs(r["signed"]-r["actual_signed"]) for r in rows),
            unchanged_mae=mean(abs(r["actual_signed"]) for r in rows),
            brier=mean((r["probability"]-r["actual_major"])**2 for r in rows))
    return result


def older_gdp(folder, panels, capture=False):
    """Check every earlier comparable GDP target back to the table's first quarter."""
    requests = {"cube": targets.metadata_requests()["cube"]}
    dates = [f"{1961+i//4}-{1+i%4*3:02d}-01" for i in range(148)]  # through 1997Q4
    mid, label = targets.MEMBERS["Y"]
    specs = {day: panel.Spec(panel.VINTAGE, (1, 1, 1, mid, member),
                             ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                              panel.english_date(day)))
             for member, day in enumerate(panels, 1)}
    requests["metadata"] = (WDS + "getSeriesInfoFromCubePidCoord", [
        dict(productId=s.table, coordinate=coordinate(s.members)) for s in specs.values()])

    def read(get):
        ids = acquire._vectors(get("cube"), specs, get("metadata"))
        requests["levels"] = (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds=" +
                              ",".join(map(str, ids.values())) +
                              "&startRefPeriod=" + dates[0] + "&endReferencePeriod=" + dates[-1], None)
        rows = get("levels")
        rates = {}
        for day, spec in specs.items():
            row, = [r for r in rows if r["vectorId"] == ids[day]]
            if (row["productId"], row["coordinate"]) != (panel.VINTAGE, coordinate(spec.members)):
                raise ValueError("wrong earlier GDP vintage")
            points = [p for p in row["vectorDataPoint"] if p["value"] is not None]
            start = dates.index(min(p["refPer"] for p in points))
            levels = panel.observations(spec, points, dates[start:])
            if any(levels[p] != panels[day][i]["Y"] for i, p in enumerate(dates[-4:])):
                raise ValueError("historical extension disagrees in the overlap year")
            rates[day] = {targets.quarter(i-144): float(100*(levels[dates[i]] / levels[dates[i-4]]-1))
                          for i in range(start+4, len(dates))}
        return older_changes(rates)

    wds.outside_repository(folder)
    if capture:
        return wds.capture(folder, requests, read)
    return wds.replay(folder, requests, read, require_timezone=True)


def older_changes(rates):
    result = []
    for (a, old), (b, new) in pairwise(rates.items()):
        publication = bank.quarter_index(panel.quarter(b).replace("-", ""))
        for t in sorted(old.keys() & new.keys()):
            i = bank.quarter_index(t)
            result.append(dict(previous_release=a, release=b, issue=bank.period(i-4), target=t,
                               age=publication-1-i, series="Y", before=old[t], after=new[t],
                               revision=new[t]-old[t]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("rolling", "volumes", "early", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--capture-early", action="store_true")
    parser.add_argument("--older-gdp", type=Path)
    parser.add_argument("--capture-older", action="store_true")
    args = parser.parse_args()
    if args.capture_older and not args.older_gdp:
        parser.error("--capture-older needs --older-gdp")
    wds.outside_repository(args.output)
    panels = load(args.rolling, args.volumes, args.early, args.capture_early)
    rows = [row for (a, old), (b, new) in pairwise(panels.items()) for row in compare(a, old, b, new)]
    releases = events(rows)
    endpoints, summary = cohort(panels, rows)
    forecasts = predict(releases)
    older = older_gdp(args.older_gdp, panels, args.capture_older) if args.older_gdp else []
    args.output.mkdir(mode=0o700, parents=True)
    for name, data in (("ledger", rows), ("events", releases), ("breadth", breadth(rows + older)),
                       ("cohort", endpoints), ("cadence", forecasts)):
        write_csv(args.output / f"{name}.csv", data)
    if older:
        write_csv(args.output / "older-gdp.csv", older)
    print(json.dumps(dict(cohort=summary, cadence=scores(forecasts)), indent=2))


if __name__ == "__main__":
    main()
