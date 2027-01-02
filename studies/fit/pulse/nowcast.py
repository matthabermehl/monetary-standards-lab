"""Bridge monthly Canadian industry GDP to first-release real expenditure growth."""
import argparse
from datetime import date, datetime
from itertools import pairwise
import json
import time
from math import ceil, isfinite
from pathlib import Path
from statistics import mean

from evidence.ingest.metadata import WDS, unique
from studies.fit.canada import panel
from studies.fit.disclosure import industry, vintages
from studies.fit.execution.pulse import months
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.signals.acquire import TORONTO


def archive(rolling, volumes, early, cache, extra, capture=False):
    """Extend verified previous-quarter windows through each edition's last month."""
    panels = vintages.load(rolling, volumes, early)
    pairs = {(a, b): len(panels[a])-1 for a, b in pairwise(sorted(panels)) if a >= industry.START}
    old = industry.load_industry(cache, pairs, False)
    # load_industry already authenticated the dates, vectors, dimensions and base levels.
    cube = json.loads((cache / "cube.json").read_text())[0]["object"]
    releases = unique(cube["dimension"], lambda d: d["dimensionNameEn"] == "Release")
    members = {datetime.strptime(m["memberNameEn"], "%B %d, %Y").date().isoformat():
               m["memberId"] for m in releases["member"]}
    vectors = {}
    for a, b in pairs:
        rows = json.loads((cache / (a+".json")).read_text())
        for day in industry.between(old, a, b):
            member = members[day]
            row = unique(rows, lambda r: int(r["object"]["coordinate"].split(".")[4]) == member)
            vectors[day] = row["object"]["vectorId"], member
    requests = {}

    def read(get):
        extended = {}
        windows = list(pairs)
        for i in range(0, len(windows), 6):
            block = windows[i:i+6]
            required = {}
            for a, b in block:
                quarter = panel.periods(6, pairs[a, b]+2)[-3:]
                for stage, day in enumerate(industry.between(old, a, b)):
                    if stage:
                        required[day] = quarter[:stage]
                    else:
                        extended[day] = old[day][-3:]
            ids = ",".join(str(vectors[d][0]) for d in required)
            name = block[0][0]
            start = min(v[0] for v in required.values())
            stop = max(v[-1] for v in required.values())
            requests[name] = (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds=" + ids
                              + f"&startRefPeriod={start}&endReferencePeriod={stop}", None)
            if capture:
                time.sleep(5)
            rows = get(name)
            if len(rows) != len(required):
                raise ValueError("incomplete vintage group")
            for d, periods in required.items():
                vector, member = vectors[d]
                row = unique(rows, lambda r: r["vectorId"] == vector)
                spec = panel.Spec(industry.TABLE, (1, 1, 1, 1, member), (), frequency=6)
                prior = [m for m in panel.periods(6, max(pairs.values())+2) if start <= m < periods[0]]
                reported = [p for p in row["vectorDataPoint"] if not (
                    p["refPer"] > periods[-1] and p["value"] is None and p["statusCode"] == 1)]
                levels = industry.levels(dict(row, vectorDataPoint=reported), spec, vector, prior + periods)
                if prior and levels[:len(prior)] != old[d][-len(prior):]:
                    raise ValueError("archive overlap changed")
                extended[d] = old[d][-3:] + levels[len(prior):]
        return extended

    data = wds.capture(extra, requests, read) if capture else wds.replay(
        extra, requests, read, require_timezone=True)
    return panels, pairs, data


def bridge(levels, stage):
    """Observed months from the previous quarter's start, then flat carry."""
    if (not -2 <= stage <= 3 or len(levels) != stage+3
            or any(not isfinite(x) or x <= 0 for x in levels)):
        raise ValueError("incomplete or invalid industry window")
    filled = levels + [levels[-1]] * (3-stage)
    return 100 * (sum(filled[3:]) / sum(filled[:3]) - 1)


def forecast(t, cutoff, levels, stage, history, advance=None):
    estimate = bridge(levels, stage)
    errors = sorted(abs(r["actual"]-r["estimate"]) for r in history
                    if r["stage"] == stage and r["release"] <= cutoff and r["target"] < targets.quarter(t))
    n = len(errors)
    width = errors[ceil(.8*n)-1] if n >= 8 else None
    sensitivity = None
    if advance is not None:
        sensitivity = bridge(levels + [levels[-1]*(1+advance/100)], stage+1)
    q = targets.quarter(t)
    return dict(target=q, end=bank.quarter_end(q).isoformat(), cutoff=cutoff,
                stage=stage, months=max(0, stage), estimate=estimate, n=n,
                lower=None if width is None else estimate-width,
                upper=None if width is None else estimate+width, advance_estimate=sensitivity)


def change(rows):
    return 100 * (float(rows[-1]["Y"])/float(rows[-2]["Y"]) - 1)


def replay(panels, pairs, data):
    rows = []
    releases = {len(v)-1: k for k, v in panels.items()}
    for (a, b), t in pairs.items():
        for stage, day in enumerate(industry.between(data, a, b)):
            for lead in (1, 2):
                if (lead == 2 and not stage) or t+lead not in releases:
                    continue
                horizon = stage-3*(lead-1)
                levels = data[day][-(3+horizon):]
                row = forecast(t+lead, day, levels, horizon, rows)
                release = releases[t+lead]
                if not day < release:
                    raise ValueError("target already published")
                rows.append(dict(row, release=release, actual=change(panels[release]),
                                 flat=0., last=change(panels[a]), trend=100*(1.02**.25-1)))
    return rows


def summary(rows):
    result = []
    for stage in range(-2, 3):
        for label in ("all", "excluding_2020_21"):
            group = [r for r in rows if r["stage"] == stage and
                     (label == "all" or r["target"][:4] not in {"2020", "2021"})]
            if not group:
                continue
            band = [r for r in group if r["lower"] is not None]
            mae = {k: mean(abs(r["actual"]-r[k]) for r in group)
                   for k in ("estimate", "flat", "last", "trend")}
            result.append(dict(stage=stage, sample=label, n=len(group), mae=mae,
                               bands=len(band), covered=sum(r["lower"] <= r["actual"] <= r["upper"]
                                                           for r in band)))
    return result


def live(pulse, history, advance=None):
    """Use a validated execution.pulse snapshot and an optional same-release preview."""
    economy = pulse.get("groups", {}).get("economy")
    if economy is not None and (economy.get("error") or not economy.get("checked")):
        raise ValueError("missing or stale economic data")
    gdp = pulse["series"]["gdp"]
    points = gdp["points"]
    months(points, 37)
    checked = datetime.fromisoformat(pulse["checked"])
    if economy is not None:
        checked = min(checked, datetime.fromisoformat(economy["checked"]))
    updates = [datetime.fromisoformat(s) for s in gdp["updates"]]
    if (checked.utcoffset() is None or len(updates) != len(points)
            or any(d.utcoffset() is None or d > checked for d in updates)
            or gdp["release"] != gdp["updates"][-1]):
        raise ValueError("invalid GDP snapshot clock")
    cutoff = max(updates).astimezone(TORONTO).date().isoformat()
    latest = date.fromisoformat(points[-1][0])
    today = checked.astimezone(TORONTO).date()
    t, stage = divmod((latest.year - 1997)*12 + latest.month, 3)
    current = (today.year-1997)*4 + (today.month-1)//3
    if t > current or t < current-1:
        raise ValueError("check GDP release lag")
    preview = None
    if advance is not None:
        next_month = panel.periods(6, t+1)[-3+stage][:7]
        released = advance.get("published", advance.get("release"))
        if len(released) > 10:
            stamp = datetime.fromisoformat(released)
            if stamp.utcoffset() is None or stamp > checked:
                raise ValueError("invalid preview timestamp")
            released = stamp.astimezone(TORONTO).date().isoformat()
        preview = advance.get("month_change", advance.get("growth"))
        if (advance.get("period", advance.get("month")) not in (next_month, next_month+"-01")
                or released != updates[-1].astimezone(TORONTO).date().isoformat()
                or released != cutoff or not isfinite(preview)):
            raise ValueError("preview must concern next month in the same release")
    past = [r for r in history if r["release"] <= cutoff]

    def build(q):
        horizon = stage-3*(q-t)
        if horizon < -2:
            return None
        levels = [v for _, v in points[-(3+horizon):]]
        return forecast(q, cutoff, levels, horizon, past, preview)

    active = build(t)
    return dict(current=active if t == current else build(current),
                pending=active if t < current else None, active=active, summary=summary(past))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rolling", "volumes", "early", "cache", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    wds.outside_repository(args.output)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    panels, pairs, data = archive(args.rolling, args.volumes, args.early, args.cache,
                                  args.output/"extra", args.capture)
    rows = replay(panels, pairs, data)
    for name, values in (("history", rows), ("summary", summary(rows)), ("industry", data)):
        (args.output/(name+".json")).write_text(json.dumps(values, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
