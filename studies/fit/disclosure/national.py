"""Test a dated qualitative business survey alongside the national hard-data forecast."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
from statistics import mean

import numpy as np

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import quarter_end
from studies.fit.rolling.targets import quarter
from . import vintages


def readings():
    result = {}
    with Path(__file__).with_name("intentions.csv").open() as file:
        for row in csv.DictReader(file):
            day, signal = row["released"], int(row["code"])
            if (day in result or date.fromisoformat(day).isoformat() != day
                    or signal not in (-1, 0, 1) or not row["source"] or not row["reading"]):
                raise ValueError("bad survey record")
            result[day] = signal
    return result


def latest(survey, issue):
    cutoff = quarter_end(issue)
    days = [day for day in survey if 0 <= (cutoff - date.fromisoformat(day)).days <= 120]
    if not days:
        raise ValueError(f"no recent survey for {issue}")
    return max(days), survey[max(days)]


def pair(history, current):
    past = [r for r in history if r["released"] and r["released"] <= current["cutoff"]]
    if len(past) < 8:
        return None
    y = np.array([r["actual"] - r["core"] for r in past])

    def prediction(features):
        x = np.array([[r[f] for f in features] for r in past])
        center = x.mean(axis=0)
        x = x - center
        beta = np.linalg.solve(x.T @ x + 8 * np.eye(len(features)), x.T @ (y - y.mean()))
        return float(current["core"] + y.mean() + (np.array([current[f] for f in features]) - center) @ beta)

    return len(past), prediction(["momentum"]), prediction(["momentum", "code"])


def replay(editions, survey, key):
    records = []
    by_length = {len(rows): (day, rows) for day, rows in editions.items()}
    if (len(editions) != len(by_length) or
            sorted(by_length) != list(range(min(by_length), max(by_length) + 1))):
        raise ValueError("need one national edition each quarter")
    previous = None
    for q in range(72, max(by_length) + 1):  # first call 2015 Q1
        issue, target = quarter(q), quarter(q+4)
        cutoff = quarter_end(issue).isoformat()
        day, levels = by_length[q]
        if not quarter_end(quarter(q-1)).isoformat() < day <= cutoff:
            raise ValueError("wrong national release")
        survey_day, code = latest(survey, issue)
        r = dict(series=key, issue=issue, target=target, cutoff=cutoff, accounts_date=day,
                 survey_date=survey_day, code=code, repeated=(survey_day == previous),
                 core=mean(vintages.growth(levels, i, key) for i in range(4, q)),
                 momentum=100*(float(levels[-1][key])/float(levels[-3][key])-1) /
                 (5 if key == "B" else 1))
        previous = survey_day
        pred = pair(records, r)
        r["matured"], r["financial"], r["survey"] = pred or (None, None, None)
        # Both endpoints of a realized annual rate must come from the same first edition.
        released, truth = by_length.get(q+5, (None, None))
        r["released"] = released
        r["actual"] = vintages.growth(truth, q+4, key) if truth is not None else None
        records.append(r)
    return records


def scores(rows):
    if not rows:
        return None
    methods = ("core", "financial", "survey")
    return dict(n=len(rows),
                mae={m: mean(abs(r[m]-r["actual"]) for r in rows) for m in methods},
                bias={m: mean(r[m]-r["actual"] for r in rows) for m in methods},
                declines=sum(r["actual"] < 0 for r in rows),
                caught={m: sum(r[m] < 0 and r["actual"] < 0 for r in rows) for m in methods},
                false={m: sum(r[m] < 0 <= r["actual"] for r in rows) for m in methods},
                wins=sum(abs(r["survey"]-r["actual"]) < abs(r["financial"]-r["actual"]) for r in rows))


def evaluate(records):
    rows = [r for r in records if r["actual"] is not None and r["survey"] is not None]
    total = scores(rows)
    clean = scores([r for r in rows if r["target"] < "2020Q1" or r["issue"] > "2021Q4"])
    fresh = scores([r for r in rows if not r["repeated"]])
    quarter_scores = {q: scores([r for r in rows if r["target"][-1] == q]) for q in "1234"}
    # Omissions affect scoring only. The sequence of published calls stays fixed.
    omissions = {y: scores([r for r in rows if r["survey_date"][:4] != y])
                 for y in sorted({r["survey_date"][:4] for r in rows})}

    def wins(score):
        return score is not None and score["mae"]["survey"] < score["mae"]["financial"]

    eligible = bool(total and total["mae"]["survey"] <= 0.95*total["mae"]["financial"]
                    and total["mae"]["survey"] < total["mae"]["core"]
                    and sum(map(wins, quarter_scores.values())) >= 3
                    and wins(clean) and all(map(wins, omissions.values())))
    coverage = dict(calls=len(records), scored=len(rows), warm_up=sum(r["survey"] is None for r in records),
                    unsettled=sum(r["actual"] is None for r in records))
    return dict(coverage=coverage, all=total, outside_pandemic=clean, fresh=fresh, by_quarter=quarter_scores,
                omit_survey_year=omissions, eligible=eligible)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("rolling", "volumes", "early", "out"):
        parser.add_argument(k, type=Path)
    a = parser.parse_args()
    outside_repository(a.out)
    panels = vintages.load(a.rolling, a.volumes, a.early)
    data = {key: replay(panels, readings(), key) for key in ("B", "Y")}
    report = {key: evaluate(rows) for key, rows in data.items()}
    # Keep the pre-estimation readings and disclose the separate review changes.
    for case, changes in [
        ("neutral_january", {"2023-01-16": 0}),
        ("reviewed", {"2023-01-16": 0, "2015-07-06": -1}),
        ("broad_expansion", {"2023-01-16": 0, "2015-07-06": -1, "2025-01-20": 1}),
    ]:
        for key in report:
            altered = evaluate(replay(panels, readings() | changes, key))
            report[key].setdefault("interpretations", {})[case] = dict(
                mae=altered["all"]["mae"]["survey"] if altered["all"] else None,
                eligible=altered["eligible"])
    a.out.mkdir(parents=True, exist_ok=False)
    with (a.out/"calls.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data["B"][0]))
        writer.writeheader()
        for rows in data.values():
            writer.writerows(rows)
    (a.out/"summary.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
