"""Dated empirical quarterly state probabilities from the unadjusted monthly bridge."""
import argparse
from collections import Counter
import json
from math import isclose
from pathlib import Path
from statistics import mean

from studies.fit.pulse import nowcast, regime
from studies.fit.labour import wds


def forecast(row, history, prior):
    """Only a pre-target monthly issue and an already released adjacent first print."""
    q, day, stage = row["target"], row["cutoff"], row["stage"]
    year, quarter = map(int, q.split("Q"))
    previous = f"{year}Q{quarter-1}" if quarter > 1 else f"{year-1}Q4"
    if (prior is None or prior["period"] != previous or prior["target"] != q
            or prior["release"] > day):
        return None
    errors = {}
    for past in history:
        if past["stage"] != stage or past["target"] >= q or past["release"] > day:
            continue
        if past["cutoff"] >= past["release"] or past["target"] in errors:
            raise ValueError("late or duplicated historical bridge")
        errors[past["target"]] = past["actual"] - past["estimate"]
    n = len(errors)
    if n < 8:
        return None
    counts = Counter(regime.phase(row["estimate"] + e, prior["growth"]) for e in errors.values())
    return dict(target=q, cutoff=day, stage=stage, estimate=row["estimate"], n=n,
                previous=prior["period"], previous_release=prior["release"],
                probabilities={s: counts[s]/n for s in regime.GDP},
                feasible=prior["feasible"], matched=prior["probabilities"])


def score(rows):
    result = dict(stage=rows[0]["stage"], n=len(rows), start=rows[0]["target"],
                  end=rows[-1]["target"], contractions=sum(r["outcome"] == "contraction" for r in rows))
    for key, labels in [("multiclass", regime.GDP), ("contraction", ("contraction",))]:
        losses = {name: [sum((r[field][s] - (s == r["outcome"]))**2 for s in labels)
                         for r in rows]
                  for name, field in [("bridge", "probabilities"), ("feasible", "feasible"),
                                      ("matched", "matched")]}
        result[key] = {name: mean(v) for name, v in losses.items()}
        result[key+"_delta90"] = {
            name: regime.interval([a-b for a, b in zip(losses["bridge"], losses[name], strict=True)], 4)
            for name in ("feasible", "matched")}
    return result


def build(history, nowcast_result, regime_result):
    calls = regime_result["activity"]["forecasts"]
    prior = {r["target"]: r for r in calls}
    printed = {r["period"]: r for r in calls}
    rows, excluded = [], Counter()
    for r in sorted(history, key=lambda x: (x["target"], x["stage"])):
        q = r["target"]
        if r["cutoff"] >= r["release"]:
            raise ValueError("target already known")
        if r["stage"] < 0:
            excluded["prior_quarter_incomplete"] += 1
            continue
        if q not in prior:
            excluded["transition_warmup"] += 1
            continue
        if prior[q]["release"] > r["cutoff"]:
            excluded["prior_unreleased"] += 1
            continue
        call = forecast(r, history, prior[q])
        if call is None:
            excluded["insufficient_history_or_missing_prior"] += 1
            continue
        actual = printed[q]
        if (actual["release"] != r["release"]
                or not isclose(actual["growth"], r["actual"], abs_tol=1e-10, rel_tol=0)):
            raise ValueError("first releases disagree")
        rows.append(dict(call, outcome=actual["state"], release=r["release"]))
    live = nowcast_result["active"]
    latest = None
    if live["target"] == calls[-1]["target"]:
        latest = forecast(live, history, calls[-1])
    def by_stage(sample):
        return [score([r for r in sample if r["stage"] == stage])
                for stage in sorted({r["stage"] for r in sample})]

    return dict(latest=latest, scores=by_stage(rows), rows=rows, excluded=dict(excluded),
                since_2022=by_stage([r for r in rows if r["target"] >= "2022Q1"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("feed", type=Path)
    parser.add_argument("regime", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    wds.outside_repository(args.out)
    feed = json.loads(args.feed.read_text().removeprefix("window.PULSE = ").rstrip(";\n"))
    history = json.loads(args.history.read_text())
    result = build(history, nowcast.live(feed, history), json.loads(args.regime.read_text()))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/"report.json").write_text(json.dumps(result, allow_nan=False, indent=2)+"\n")
