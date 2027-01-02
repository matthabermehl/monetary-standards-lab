"""Replay Canadian GDP forecasts around 2008 from the original quarterly Daily issues."""
import argparse
from datetime import date
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import subprocess

from studies.fit.labour.wds import outside_repository
from studies.fit.vintages import daily
from studies.fit.vintages.daily import quarter_end, quarter_index, quarter_label
from studies.fit.yearahead.diagnostics import changes, direction
from studies.fit.yearahead.replay import point_metrics

START = quarter_index("2003Q1")
END = quarter_index("2010Q4")
ISSUES = range(quarter_index("2007Q1"), END - 3)


def inventory():
    entries = json.loads((daily.HERE / "releases.json").read_text())["releases"]
    return [daily.release(e) for e in entries if START <= quarter_index(e["quarter"]) <= END]


def annual(info, cache, fetch):
    path, _, _ = daily.source_bytes(info, cache, fetch=fetch)
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode()
    table = daily.parse_pdf(text, info)
    daily.observations_for(info, table)  # Check level ratios against the quarterly percentages.
    levels = table.levels["gross domestic product at market prices"]
    t = info.quarter
    # The same release can revise the year-ago denominator and change the price basis.
    growth = 100 * (levels[t] / levels[t - 4] - 1)
    return quarter_label(t), info.day.isoformat(), float(growth)


def load(cache, *, fetch=False):
    """Return headline quarter -> (publication date, first annual GDP growth in percent)."""
    outside_repository(cache)
    data = {}
    for info in inventory():
        q, day, growth = annual(info, cache, fetch)
        if q in data:
            raise ValueError(f"duplicate GDP issue {q}")
        data[q] = (day, growth)
    validate(data)
    return data


def validate(data):
    if set(data) != {quarter_label(t) for t in range(START, END + 1)}:
        raise ValueError("expected continuous quarterly coverage 2003Q1–2010Q4")
    for q, (day, value) in data.items():
        t = quarter_index(q)
        if not quarter_end(t) < date.fromisoformat(day) <= quarter_end(t + 1):
            raise ValueError(f"{q} release date outside the next quarter")
        if not isfinite(value):
            raise ValueError(f"missing growth for {q}")


def replay(data):
    validate(data)
    issued = []
    for q in ISSUES:
        history = [data[quarter_label(t)] for t in range(START, q)]
        issued.append(dict(
            issue=quarter_label(q), target=quarter_label(q + 4),
            source_date=history[-1][0], n=len(history),
            mean=mean(g for _, g in history), persist=history[-1][1], fixed=2.0,
        ))
    for row in issued:
        row["release"], row["actual"] = data[row["target"]]
    return issued


def score(rows):
    actual = [r["actual"] for r in rows]
    reference = [r["persist"] for r in rows]
    targets = [r["target"] for r in rows]
    scores = {}
    for method in ("mean", "persist", "fixed"):
        points = [r[method] for r in rows]
        scores[method] = dict(
            **point_metrics(list(zip(points, actual))),
            direction=direction(points, actual, reference),
            adjacent=changes(points, actual, targets),
        )
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="private folder for original PDFs and output")
    parser.add_argument("--fetch", action="store_true", help="download missing issues")
    args = parser.parse_args()
    rows = replay(load(args.cache, fetch=args.fetch))
    metrics = score(rows)
    for name, result in (("rows", rows), ("scores", metrics)):
        (args.cache / f"{name}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for method, values in metrics.items():
        print(f"{method}: MAE {values['mae']:.3f} pp, declines {values['caught']}/{values['declines']}")
