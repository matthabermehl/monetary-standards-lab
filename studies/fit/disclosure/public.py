"""Subsequent fiscal-year expenditure replay. See public.md for the input contract."""
import argparse
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

METHODS = ("repeat", "cap", "due_only", "budget_start", "first_notice", "dated")
YEARS = range(2012, 2019)


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v
                             for k, v in row.items()})


def latest(notices, cutoff):
    return max((n for n in notices if n["available"] <= cutoff),
               key=lambda n: n["available"], default=None)


def change(start, end):
    if start is None or end is None:
        return None
    return end["cost"] - start["cost"]


def allocate(left, year, due, month):
    """Even allocation from Jan (or later start) through completion December."""
    first = 0
    if month:
        start = date.fromisoformat(month + "-01")
        first = max(0, 12 * (start.year - year) + start.month - 1)
    # Outstanding balances past completion run off over the next calendar year.
    stop = 12 * max(1, due + 1 - year)
    if first >= stop:
        raise ValueError("Start after scheduled completion")
    active = max(0, min(stop, 15) - max(first, 3))
    return left * active / (stop - first)


def forecast(year, cutoff, old, now, notices):
    """Only the opening and previous budgets and notices available at issue enter."""
    eligible = sorted((n for n in notices if n["available"] <= cutoff),
                      key=lambda n: n["available"])
    current = latest(eligible, cutoff) or {}
    first = next((n["month"] for n in eligible if n["month"]), None)
    pace = change(old, now) if old else 0
    left, due = now["remaining"], now["due"]
    return dict(cost=now["cost"], remaining=left, due=due,
                previous_due=old and old["due"], prior_cost=old and old["cost"],
                notices=len(eligible), latest=current.get("available"),
                status=current.get("status", "absent"), start=current.get("month"),
                url=current.get("url"), first_start=first,
                repeat=pace, cap=min(left, max(0, pace)),
                due_only=allocate(left, year, due, None),
                first_notice=allocate(left, year, due, first),
                dated=allocate(left, year, due, current.get("month")))


def load(folder):
    sources, tables, evidence = {}, defaultdict(dict), defaultdict(list)
    for s in read(folder / "sources.csv"):
        year = int(s["edition"])
        key = s["book"], year
        budget = key[0] == "budget"
        balance = f"{year - 1}-12-31" if budget else f"{year}-03-31"
        if key in sources or s["asof"] != balance or int(s["dated"][:4]) != year:
            raise ValueError(key)
        if budget and year in YEARS and date.fromisoformat(s["dated"]) >= date(year, 4, 1):
            raise ValueError("Target already underway")
        sources[key] = s
    for row in read(folder / "projects.csv"):
        key, project = (row["book"], int(row["edition"])), row["project"]
        if project in tables[key]:
            raise ValueError((key, project))
        tables[key][project] = {k: int(row[k]) for k in ("cost", "remaining", "due")}
    expected = {(book, y) for y in range(2011, 2020) for book in ("budget", "review")}
    if set(sources) != expected or set(tables) != expected:
        raise ValueError("Missing or extra editions")
    for key, table in tables.items():
        for k, column in (("cost", "cumulative"), ("remaining", "remaining")):
            if sum(r[k] for r in table.values()) != int(sources[key][column]):
                raise ValueError((key, column))
        for excluded in ("it", "ihealth"):
            table.pop(excluded, None)
    for event in read(folder / "evidence.csv"):
        date.fromisoformat(event["available"])
        if bool(event["month"]) == (event["status"] == "unknown"):
            raise ValueError(event["url"])
        evidence[event["project"]].append(event)
    highlights = {}
    for r in read(folder / "highlights.csv"):
        key = (int(r["edition"]), r["project"])
        if key in highlights or (r["start"] and not r["marker"]):
            raise ValueError(key)
        highlights[key] = r
    if set(highlights) != {(y, p) for y in range(2012, 2020) for p in tables["budget", y]}:
        raise ValueError("Check coverage of annual narratives")
    return sources, tables, evidence, highlights


def milestones(highlights):
    rows = []
    for (y, p), old in sorted(highlights.items()):
        if not old["marker"] or y not in YEARS:
            continue
        current = highlights.get((y + 1, p))
        state = "off_list" if not current else "dated" if current["marker"] else "no_date"
        rows.append(dict(year=y, project=p, marker=old["marker"], url=old["url"],
                         next_state=state, next_marker=current and current["marker"],
                         next_url=current and current["url"]))
    return rows


def transitions(sources, tables):
    """One row for each member of the union of two adjacent published lists."""
    result = []
    ordered = sorted(sources, key=lambda key: sources[key]["dated"])
    for a, b in zip(ordered, ordered[1:]):
        for project in sorted(tables[a].keys() | tables[b].keys()):
            prev, now = tables[a].get(project), tables[b].get(project)
            state = "entry" if not prev else "exit" if not now else "both"
            result.append(dict(project=project, before=sources[a]["dated"],
                               after=sources[b]["dated"], state=state,
                               old_due=prev and prev["due"], new_due=now and now["due"],
                               old_cost=prev and prev["cost"], new_cost=now and now["cost"],
                               old_left=prev and prev["remaining"], new_left=now and now["remaining"],
                               progress=change(prev, now), before_url=sources[a]["url"],
                               after_url=sources[b]["url"]))
    return result


def replay(sources, tables, evidence, highlights):
    rows = []
    for y in YEARS:
        budget, prev = ("budget", y), ("budget", y - 1)
        start, end = ("review", y), ("review", y + 1)
        cutoff = sources[budget]["dated"]
        for p, opening in sorted(tables[budget].items()):
            prediction = forecast(y, cutoff, tables[prev].get(p), opening, evidence[p])
            brief = highlights[y, p]
            prediction["budget_start"] = allocate(opening["remaining"], y, opening["due"],
                                                    brief["start"])
            prediction["budget_month"] = brief["start"]
            prediction["highlight_url"] = brief["url"]
            fresh = sum(sources[prev]["dated"] < n["available"] <= cutoff for n in evidence[p])
            a, b = tables[start].get(p), tables[end].get(p)
            obs = change(a, b)
            row = dict(year=y, project=p, cutoff=cutoff, opening=sources[budget]["url"],
                       updates=fresh, **prediction, from_date=sources[start]["asof"],
                       to_date=sources[end]["asof"], from_cost=a and a["cost"],
                       to_cost=b and b["cost"], observed=obs,
                       released=sources[end]["dated"], from_url=sources[start]["url"],
                       to_url=sources[end]["url"])
            for method in METHODS:
                row[method + "_ae"] = None if obs is None else abs(prediction[method] - obs)
            rows.append(row)
    return rows


def aggregate(sources, rows):
    result = []
    for y in YEARS:
        group = [r for r in rows if r["year"] == y]
        matched = [r for r in group if r["observed"] is not None]
        for case in ("matched", "zero", "remaining", "account"):
            subset = matched if case == "matched" else group
            predictions = {m: sum(r[m] for r in subset) for m in METHODS}
            obs = sum(r["observed"] for r in matched)
            plan = None
            if case == "remaining":
                obs += sum(r["remaining"] for r in group if r["observed"] is None)
            if case == "account":
                src = sources["budget", y]
                offset = int(src["base"]) - predictions["repeat"]
                predictions = {m: offset + v for m, v in predictions.items()}
                plan = int(src["budget"])
                obs = int(sources["review", y + 1]["actual"])
            result.append(dict(year=y, case=case, projects=len(subset), matched=len(matched),
                               observed=obs, **predictions, plan=plan))
    return result


def scores(rows, annual):
    groups = {"projects": [r for r in rows if r["observed"] is not None]}
    for a in annual:
        groups.setdefault(a["case"], []).append(a)
    results = []
    for case, group in groups.items():
        for m in METHODS + (("plan",) if case == "account" else ()):
            errors = [r[m] - r["observed"] for r in group]
            results.append(dict(case=case, method=m, n=len(errors),
                                mae=mean(map(abs, errors)), bias=mean(errors),
                                beats_cap=sum(abs(e) < abs(r["cap"] - r["observed"])
                                              for e, r in zip(errors, group))))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sources, tables, evidence, highlights = load(args.inputs)
    rows = replay(sources, tables, evidence, highlights)
    annual = aggregate(sources, rows)
    write(args.output / "milestones.csv", milestones(highlights))
    write(args.output / "transitions.csv", transitions(sources, tables))
    write(args.output / "forecasts.csv", rows)
    write(args.output / "annual.csv", annual)
    write(args.output / "scores.csv", scores(rows, annual))


if __name__ == "__main__":
    main()
