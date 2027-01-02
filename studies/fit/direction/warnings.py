"""Frozen early warning comparison against rolling first-release contraction risk."""
import argparse
from datetime import date
import json
from pathlib import Path
from statistics import mean

from studies.fit.labour.wds import outside_repository
from studies.fit.pulse.regime import interval


def select(rows, cutoff, key, limit=45, lag=0):
    """Use the newest eligible reference month. A stale update cannot replace a newer one."""
    known = [r for r in rows if r.get(key) is not None and
             lag <= (date.fromisoformat(cutoff) - date.fromisoformat(r["released"])).days <= limit]
    if not known:
        return None
    latest = max(known, key=lambda r: (r["period"], r["released"]))
    if sum((v["period"], v["released"]) == (latest["period"], latest["released"]) for v in known) != 1:
        raise ValueError("ambiguous release")
    return latest


def evidence(data, cutoff, mode):
    votes = {}

    def add(name, row, alarm):
        votes[name] = dict(adverse=alarm, released=row["released"], period=row["period"])

    jobs = select(data["labour"], cutoff, "employment")
    if jobs:
        checks = [jobs[k] < 0 for k in ("employment", "hours") if jobs.get(k) is not None]
        add("labour", jobs, sum(checks) > len(checks) / 2)
    for name, key in [("orders", "orders_mom"), ("rail", "rail_yoy")]:
        row = select(data["industry"], cutoff, key)
        if row:
            add(name, row, row[key] < 0)
    if mode != "dated_only":
        row = select(data["insolvency"], cutoff, "business_yoy", lag=7 if mode == "delayed" else 0)
        if row:
            add("insolvency", row, row["business_yoy"] > 0)
    if mode == "with_credit":
        row = select(data["credit"], cutoff, "warning", 130)
        if row:
            add("credit", row, row["warning"])
    return votes


def predict(row, data, mode):
    votes = evidence(data, row["cutoff"], mode)
    if len(votes) < 2:
        return None
    base = row["probabilities"]["contraction"]
    delta = .10 * mean(1 if x["adverse"] else -1 for x in votes.values())
    return dict(target=row["target"], cutoff=row["cutoff"], stage=row["stage"], evidence=votes,
                base=base, previous=row["matched"]["contraction"], update=max(0., min(1., base+delta)))


def scores(rows):
    if not rows:
        return {"n": 0}
    if len({r["target"] for r in rows}) != len(rows):
        raise ValueError("only one issue per target within a stage")
    y = [r["decline"] for r in rows]
    out = dict(n=len(y), declines=sum(y))
    losses = {}
    for name in ("base", "previous", "update"):
        p = [r[name] for r in rows]
        losses[name] = [(a-b)**2 for a, b in zip(p, y, strict=True)]
        out[name] = dict(brier=mean(losses[name]), average=mean(p),
                         caught=sum(a >= 1/3 and b for a, b in zip(p, y, strict=True)),
                         false_alarms=sum(a >= 1/3 and not b for a, b in zip(p, y, strict=True)))
    diffs = [a-b for a, b in zip(losses["update"], losses["base"], strict=True)]
    out.update(gap=mean(diffs), gap90=interval(diffs, 4))
    out["changed_alerts"] = [r["target"] for r in rows
                             if (r["base"] >= 1/3) != (r["update"] >= 1/3)]
    # Review diagnostics chosen after the main replay. Do not tune or promote.
    shifted = [(min(1., r["base"]+.05)-r["decline"])**2 for r in rows]
    vs_shift = [a-b for a, b in zip(losses["update"], shifted, strict=True)]
    post = dict(add_five_points=mean(shifted), gap_vs_shift90=interval(vs_shift, 4),
                shrink_to_twenty=mean((.75*r["base"]+.05-r["decline"])**2 for r in rows))
    if len(rows) > 1:
        best = diffs.index(min(diffs))
        rest = diffs[:best] + diffs[best+1:]
        post.update(largest_gain=rows[best]["target"], omitted_gap=mean(rest),
                    omitted_gap90=interval(rest, 4))
    out["exploratory"] = post
    return out


def replay(bridge, data):
    results = {}
    for mode in ("reconstructed", "dated_only", "delayed", "with_credit"):
        rows = []
        for item in sorted(bridge["rows"], key=lambda r: r["cutoff"]):
            if item["release"] <= item["cutoff"]:
                raise ValueError("outcome already released")
            row = predict(item, data, mode)
            if row:
                rows.append(dict(row, decline=item["outcome"] == "contraction", release=item["release"]))
        by_stage = {}
        for stage in range(3):
            same = [r for r in rows if r["stage"] == stage]
            other = [r for r in same if r["target"][:4] not in ("2020", "2021")]
            by_stage[str(stage)] = dict(all=scores(same), excluding_2020_21=scores(other))
        results[mode] = dict(stages=by_stage, rows=rows,
                             latest=predict(bridge["latest"], data, mode) if bridge["latest"] else None)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conditional", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    outside_repository(args.out)
    data = {k: json.loads((args.inputs/k/"series.json").read_bytes())
            for k in ("labour", "industry", "insolvency", "credit")}
    report = replay(json.loads(args.conditional.read_bytes()), data)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    for name, mode in report.items():
        print(name, mode["stages"]["1"]["all"])
