"""Frozen capital-execution replay. See politics.md for dates, units and scope."""
import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite, log
from pathlib import Path
from statistics import mean

import numpy as np

from studies.fit.labour.wds import outside_repository

FREEZE = date(2016, 12, 31)
PROVINCES = {"ON", "AB", "BC"}
# Changes are effective dates of a new provincial governing party or a new mayor.
CHANGES = {"ON": date(2018, 6, 29), "AB": date(2015, 5, 24), "BC": date(2017, 7, 18),
           "Toronto": date(2014, 12, 1), "Vancouver": date(2018, 11, 5)}
MODELS = {"financial": (), "timing": ("days",), "election": ("days", "near"),
          "turnover": ("days", "new"), "politics": ("days", "near", "new"),
          "placebo": ("days", "early")}


def clock(issuer, issue):
    """Distance to regular polling month at observed report dates. No snap foresight."""
    if issuer == "ON":
        if issue < date(2014, 5, 2):
            y, m = 2015, 10
        elif issue < date(2014, 6, 12):
            y, m = 2014, 6
        elif issue < date(2017, 1, 1):
            y, m = 2018, 10
        else:
            y, m = (2018 if issue < date(2018, 6, 7) else 2022), 6
    elif issuer == "AB":
        y, m = 2019, 3  # Start of the March–May statutory window.
    elif issuer == "BC":
        if issue < date(2013, 5, 14):
            y, m = 2013, 5
        elif issue < date(2017, 5, 9):
            y, m = 2017, 5
        else:
            # Both regular dates were in 2021. The 2020 snap election was unknown.
            y, m = (2021, 5) if issue < date(2017, 11, 2) else (2021, 10)
    elif issuer == "Calgary":
        y, m = (2013 if issue < date(2013, 10, 21) else 2017), 10
    elif issuer in ("Toronto", "Vancouver"):
        toronto = issuer == "Toronto"
        if issue < (date(2014, 10, 27) if toronto else date(2014, 11, 15)):
            y, m = 2014, 10 if toronto else 11
        else:
            poll = date(2018, 10, 22 if toronto else 20)
            y, m = (2018 if issue < poll else 2022), 10
    else:
        raise ValueError("unknown government")
    changed = CHANGES.get(issuer)
    new = bool(changed and changed <= issue < changed.replace(year=changed.year + 1))
    return (y - issue.year) * 12 + m - issue.month, new


@dataclass(frozen=True)
class Record:
    issuer: str
    stage: str
    issue: date
    end: date
    plan: float
    booked: float | None
    released: date
    actual: float
    months: int = 0
    authority: float | None = None
    scheduled: float | None = None

    @property
    def group(self):
        return self.issuer, self.stage

    def features(self):
        gap, new = clock(self.issuer, self.issue)
        # A missing booking is constant inside each comparable stage.
        return dict(size=3*log(self.plan), pace=10*(self.booked or 0)/self.plan,
                    days=(self.end-self.issue).days/90, near=0 <= gap <= 12,
                    new=new, early=13 <= gap <= 24)


def load(path):
    with path.open(newline="", encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            def optional(k):
                return float(r[k]) if r[k] else None
            yield Record(r["issuer"], r["stage"], date.fromisoformat(r["issue"]),
                         date.fromisoformat(r["end"]), float(r["plan"]), optional("booked"),
                         date.fromisoformat(r["released"]), float(r["actual"]),
                         int(r["months"] or 0), optional("authority"), optional("scheduled"))


def predict(train, later, extra):
    """Within-spender, within-stage ridge. One total weight per annual target."""
    keys = ("size", "pace", *extra)
    count = Counter((r.issuer, r.end) for r in train)
    weights = np.array([1/count[r.issuer, r.end] for r in train])
    groups = defaultdict(list)
    for i, r in enumerate(train):
        groups[r.group].append(i)

    def vector(r):
        info = r.features()
        return [info[k] for k in keys]

    xy = np.array([vector(r) + [r.actual/r.plan] for r in train])
    center = {g: np.average(xy[idx], axis=0, weights=weights[idx]) for g, idx in groups.items()}
    residual = xy - [center[r.group] for r in train]
    x, y = residual[:, :-1], residual[:, -1]
    wx = x.T * weights
    slope = np.linalg.solve(wx @ x + np.eye(len(keys)), wx @ y)
    return [float(r.plan * (center[r.group][-1] +
                           (vector(r) - center[r.group][:-1]) @ slope)) for r in later]


def replay(records):
    train, eligible = [], []
    seen = set()
    for r in records:
        if not r.issue < r.end:
            continue
        if not (r.end < r.released and 0 < r.actual < float("inf") and
                0 < r.plan < float("inf") and (r.booked is None or isfinite(r.booked))):
            raise ValueError("invalid amount or outcome date")
        key = r.group, r.end
        if key in seen:
            raise ValueError("duplicate stage")
        seen.add(key)
        if r.released <= FREEZE:
            train.append(r)
        elif r.issue > FREEZE:
            eligible.append(r)
    groups = {r.group for r in train}
    later = [r for r in eligible if r.group in groups]
    if not later:
        raise ValueError("no comparable subsequent reports")
    forecasts = {k: predict(train, later, extra) for k, extra in MODELS.items()}
    rows = []
    for i, r in enumerate(later):
        features = r.features()
        rows.append(dict(issuer=r.issuer, stage=r.stage, issue=r.issue, end=r.end,
                         released=r.released, near=features["near"], new=features["new"],
                         early=features["early"], plan=r.plan, actual=r.actual,
                         **{k: v[i] for k, v in forecasts.items()}))
    return rows


def error(rows, method):
    by_year = defaultdict(list)
    for r in rows:
        by_year[r["issuer"], r["end"]].append(100*abs(r[method]/r["actual"]-1))
    return mean(mean(x) for x in by_year.values())


def scores(rows):
    issuers = sorted({r["issuer"] for r in rows})
    samples = {"all": rows, "province": [r for r in rows if r["issuer"] in PROVINCES],
               "city": [r for r in rows if r["issuer"] not in PROVINCES],
               "early report": [r for r in rows if (r["end"]-r["issue"]).days >= 90]}
    for k in ("near", "new", "early"):
        samples[k] = [r for r in rows if r[k]]
    for issuer in issuers:
        samples[issuer] = [r for r in rows if r["issuer"] == issuer]
        samples["omit " + issuer] = [r for r in rows if r["issuer"] != issuer]
    for key, sample in samples.items():
        if sample:
            yield dict(sample=key, reports=len(sample),
                       targets=len({(r["issuer"], r["end"]) for r in sample}),
                       **{m: error(sample, m) for m in ("plan", *MODELS)})


def concentration(records):
    """Retrospective shares only. Nine-month reports can arrive after quarter start."""
    for r in records:
        if r.booked is None:
            continue
        if r.months == 9 and r.issuer in ("Toronto", "Vancouver"):
            benchmark = 25.
        elif r.months == 6 and r.issuer == "BC":
            if (r.authority is None or not 0 < r.authority < float("inf")
                    or r.scheduled is None or not isfinite(r.scheduled)):
                raise ValueError(f"incomplete BC schedule for {r.end}")
            benchmark = 100*(1-r.scheduled/r.authority)
        else:
            continue
        yield dict(issuer=r.issuer, end=r.end, months_remaining=12-r.months,
                   benchmark=benchmark, realized=100*(1-r.booked/r.actual))


def final_quarter(records, rows):
    """Allocate the same annual forecast before October. September books are labels."""
    september = {r.end: r for r in records if r.group == ("Toronto", "September")}
    share = mean(1-r.booked/r.actual for r in september.values()
                 if max(r.issue, r.released) <= FREEZE)
    for row in rows:
        if (row["issuer"], row["stage"]) != ("Toronto", "May-June"):
            continue
        end = row["end"]
        ledger = september[end]
        if not row["issue"] < end.replace(month=10, day=1) <= ledger.issue:
            raise ValueError("quarter must follow forecast")
        yield dict(issue=row["issue"], end=end, annual=row["financial"], share=share,
                   flat=row["financial"]/4, seasonal=row["financial"]*share,
                   actual=ledger.actual-ledger.booked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    outside_repository(args.output)
    records = list(load(args.panel))
    rows = replay(records)
    args.output.mkdir(mode=0o700, parents=True)
    for name, data in (("calls", rows), ("scores", list(scores(rows))),
                       ("close", list(concentration(records))),
                       ("quarter", list(final_quarter(records, rows)))):
        with (args.output / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
