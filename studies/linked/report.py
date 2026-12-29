"""Rebuild annual comparisons from raw traces, retaining every paired denominator."""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
import gzip
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, stdev

from studies.fit.growing.model import LOTS, PRICE
from .run import ARMS, LAW, QUARTERS, STUDY, WORLDS, design, digest, persist

METRICS = ("population_pct", "workers_pct", "output_pct", "per_person_pct", "gap_pct",
           "retired_gap_pct", "pension_gap_pct", "investment_share_pct", "inflation_pct",
           "rationed_quarters", "accepted", "defaults", "cumulative_output_pct")


def read_run(root):
    receipt = json.loads((root / "complete.json").read_text())
    for file in ("plan.json", "quarters.csv.gz", "worlds.csv"):
        if digest(root / file) != receipt["hashes"][file]:
            raise ValueError(f"changed {file}")
    plan = json.loads((root / "plan.json").read_text())
    cases = {name: asdict(s) for name, s in design()}
    if ((plan["study"], plan["law"], plan["quarters"]) != (STUDY, LAW, QUARTERS)
            or tuple(plan["worlds"]) != WORLDS or tuple(plan["arms"]) != ARMS
            or list(plan["cases"].items()) != list(cases.items())):
        raise ValueError("changed paired design")
    rows = {}
    with (root / "worlds.csv").open(newline="") as fp:
        reader = csv.DictReader(fp)
        for case in cases:
            for world in WORLDS:
                for arm in ARMS:
                    row = next(reader, None)
                    if not row or (row.pop("case"), int(row.pop("world")), row.pop("arm")) != (case, world, arm):
                        raise ValueError("missing or reordered path")
                    q = int(row["quarters"])
                    if not 0 <= q <= QUARTERS or (q < QUARTERS and not row["stop"]):
                        raise ValueError("unexplained truncation")
                    if arm == "K" and row != rows[case, world, "B"]:
                        raise ValueError("twin mismatch")
                    rows[case, world, arm] = row
        if len(rows) != receipt["paths"] or next(reader, None) is not None:
            raise ValueError("path count")
    return rows


def annual(reader, case, world, arm, summary):
    """Compute year-end stocks and cumulative flows on fully observed horizons."""
    count = int(summary["quarters"])
    needs = missed = retiree_need = retiree_gap = 0
    invested = produced = rationed = accepted = defaults = 0
    pledged = unpaid = 0.
    result = []
    for q in range(1, count + 1):
        r = next(reader, None)
        if not r or (r["case"], int(r["world"]), r["arm"], int(r["quarter"])) != (case, world, arm, q):
            raise ValueError("trace order or coverage")
        pop, labour, price = float(r["population"]), float(r["workers"]), int(r["price"])
        if q == 1:
            initial_people, initial_labour = pop, labour
        n = int(r["need_low"]) + int(r["need_high"]) + int(r["need_retired"])
        short = sum(max(0, int(r["need_" + k]) - int(r[k])) for k in ("low", "high", "retired"))
        if short != int(r["cash_gap"]) + int(r["supply_gap"]):
            raise ValueError("essential quantities")
        needs += n
        missed += short
        retiree_need += int(r["need_retired"])
        retiree_gap += max(0, int(r["need_retired"]) - int(r["retired"]))
        pledged += int(r["pension_owed"]) / price
        unpaid += (int(r["pension_owed"]) - int(r["pension_paid"])) / price
        produced += int(r["output"])
        invested += int(r["investment"])
        rationed += int(r["credit_gap"]) > 0
        accepted += r["decision"] == "accepted"
        defaults += int(r["loss"]) > 0
        if q % 4 == 0 or q == count:
            values = (100 * pop / initial_people, 100 * labour / initial_labour,
                      100 * int(r["output"]) / LOTS, 100 * int(r["output"]) * initial_people / (LOTS * pop),
                      100 * missed / needs, 100 * retiree_gap / retiree_need, 100 * unpaid / pledged,
                      100 * invested / produced, 100 * ((price / PRICE) ** (4 / q) - 1),
                      rationed, accepted, defaults, 100 * produced / (q * LOTS))
            point = dict(zip(METRICS, values, strict=True))
            if q == count:
                for k, v in point.items():
                    if k == "cumulative_output_pct":
                        continue  # Derived here from all production records.
                    if not isclose(v, float(summary[k]), rel_tol=1e-11, abs_tol=1e-11):
                        raise ValueError(f"trace vs summary for {case}, {world}, {arm}, {k}")
            if q % 4 == 0 and not (q == count and summary["stop"] == "negative bank equity"):
                result.append(point)
    return result


def series(paths):
    if len(paths) != len(WORLDS):
        raise ValueError("missing matched history")
    # At the first missing observation withhold the entire cohort for that year and later.
    return {k: [mean(p[y][k] for p in paths) if all(len(p) > y for p in paths) else None
                for y in range(QUARTERS // 4)] for k in METRICS}


def contrast(rows, case, key, reference=None):
    differences = []
    for world in WORLDS:
        gap = 0.
        for label, sign in ((case, 1), (reference, -1)):
            if label is None:
                continue
            b, f = (rows[label, world, a] for a in ("B", "F"))
            if b["stop"] or f["stop"]:
                return None, None
            gap += sign * (float(b[key]) - float(f[key]))
        differences.append(gap)
    return mean(differences), stdev(differences) / sqrt(len(WORLDS))


def aggregate(rows, case):
    result = {"case": case}
    complete = all(not rows[case, w, a]["stop"] for w in WORLDS for a in "FB")
    for arm in "FB":
        group = [rows[case, w, arm] for w in WORLDS]
        result[f"{arm}_stops"] = sum(bool(r["stop"]) for r in group)
        for t in (80, 90, 95):
            # Counts mean observed events. An early stop can also have a prior event.
            result[f"{arm}_observed_below_{t}"] = sum(int(r[f"below_{t}"] or 0) for r in group)
        for k in (*METRICS, "unaffordable_pct", "loss_in_opening_output", "denied"):
            if k != "cumulative_output_pct":
                result[f"{arm}_{k}"] = mean(float(r[k]) for r in group) if complete else None
    for k in ("gap_pct", "output_pct", "per_person_pct", "rationed_quarters"):
        result["B_minus_F_" + k], result["mcse_" + k] = contrast(rows, case, k)
        if case.endswith("-1.6"):
            pair = case[:-3] + "2.1"
            delta, se = contrast(rows, case, k, pair)
        else:
            delta = se = None
        result["interaction_" + k], result["interaction_mcse_" + k] = delta, se
    return result


def report(root, out):
    rows = read_run(root)
    out.mkdir(exist_ok=False, mode=0o700)
    charts, table = [], []
    with gzip.open(root / "quarters.csv.gz", "rt", newline="") as source:
        reader = csv.DictReader(source)
        for case, sc in design():
            item = {"name": case, "settings": asdict(sc)}
            histories = {"F": [], "B": []}
            for w in WORLDS:
                for a in histories:
                    histories[a].append(annual(reader, case, w, a, rows[case, w, a]))
            for a, paths in histories.items():
                stops = Counter(rows[case, w, a]["stop"] for w in WORLDS)
                stops.pop("", None)
                item[a] = dict(stops=stops, series=series(paths))
            charts.append(item)
            line = aggregate(rows, case)
            complete = not line["F_stops"] and not line["B_stops"]
            for a in histories:
                line[a + "_cumulative_output_pct"] = (item[a]["series"]["cumulative_output_pct"][-1]
                                                      if complete else None)
            for k in ("output_pct", "cumulative_output_pct"):
                above = sum(b[-1][k] > f[-1][k] for b, f in zip(histories["B"], histories["F"], strict=True)
                            if b and f)
                line["B_above_F_" + k] = above if complete else None
            table.append(line)
        if next(reader, None) is not None:
            raise ValueError("extra trace rows")
    persist(out / "annual.json", dict(worlds=len(WORLDS), cases=charts))
    with (out / "comparisons.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    report(args.run, args.out)
