"""Replay the same-issue GDP advance against first quarterly expenditure growth."""
import argparse
from collections import Counter
from datetime import date
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from studies.fit.labour import wds
from studies.fit.pulse.nowcast import bridge


def score(rows):
    if not rows:
        return {"n": 0}
    errors = {k: [abs(r[k] - r["actual"]) for r in rows] for k in ("carry", "preview")}
    return dict(n=len(rows), quarters=len({r["target"] for r in rows}),
                mae={k: mean(v) for k, v in errors.items()},
                wins=sum(a < b for a, b in zip(errors["preview"], errors["carry"], strict=True)))


def replay(advances, history, levels):
    # A single edition may also predict a later quarter. Ignore those negative stages.
    resolved = {}
    for h in history:
        if h["stage"] < 0:
            continue
        if h["cutoff"] in resolved:
            raise ValueError("duplicate bridge issue")
        resolved[h["cutoff"]] = h
    latest = max(h["target"] for h in resolved.values())
    rows = []
    if not advances:
        raise ValueError("missing advance issues")
    first = min(a["published"] for a in advances)
    days = sorted(d for d in levels if d >= first)
    if sorted(a["published"] for a in advances) != days:
        raise ValueError("missing or duplicate advance issue")
    seen = set()
    for a in advances:
        day, kind, value = a["published"], a["kind"], a["advance"]
        month = date.fromisoformat(a["target"])
        q, stage = divmod(month.month - 1, 3)
        target = f"{month.year}Q{q+1}"
        issued = date.fromisoformat(day)
        lag = (issued.year-month.year)*12 + issued.month-month.month
        if (month.day != 1 or lag not in (1, 2)
                or len(levels[day]) != stage+3 or (target, stage) in seen):
            raise ValueError("invalid or duplicate issue or advance month")
        seen.add((target, stage))
        if kind not in {"numeric", "manual", "qualitative", "corrected"} or (
                (value is None) != (kind == "qualitative")):
            raise ValueError("invalid advance classification")
        row = dict(cutoff=day, month=a["target"], target=target, stage=stage, kind=kind,
                   advance=value, source=a["source"], current=(month.year, q) ==
                   (issued.year, (issued.month-1)//3))
        rows.append(row)
        if target > latest and day > max(resolved):
            row["status"] = "unpublished"
            continue
        h = resolved.get(day)
        window = levels[day]
        carry = bridge(window, stage)
        if (not h or (h["target"], h["stage"]) != (target, stage)
                or h["release"] <= day or not isfinite(h["actual"]) or h["estimate"] != carry):
            raise ValueError("unmatched issue, target, release or baseline")
        row.update(release=h["release"], actual=h["actual"], carry=carry, status=kind)
        if kind in {"numeric", "manual"}:
            row.update(status="matched", preview=bridge(
                window + [window[-1]*(1+value/100)], stage+1))
    matched = [r for r in rows if r["status"] == "matched"]
    scores = dict(all=score(matched), current=score([r for r in matched if r["current"]]),
                  ended=score([r for r in matched if not r["current"]]),
                  automatic=score([r for r in matched if r["kind"] == "numeric"]),
                  since_2022=score([r for r in matched if r["target"] >= "2022"]),
                  stages=[score([r for r in matched if r["stage"] == i]) for i in range(3)])
    return dict(rows=rows, counts=dict(Counter(r["status"] for r in rows)), scores=scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("advance", "nowcast", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    wds.outside_repository(args.output)
    issues = json.loads(args.advance.read_bytes())["rows"]
    if len(issues) != 72 or min(r["published"] for r in issues) != "2021-01-29":
        raise ValueError("expected 72 issues beginning January 29, 2021")
    report = replay(issues,
                    json.loads((args.nowcast/"history.json").read_bytes()),
                    json.loads((args.nowcast/"levels.json").read_bytes()))
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    (args.output/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(report["counts"], report["scores"])


if __name__ == "__main__":
    main()
