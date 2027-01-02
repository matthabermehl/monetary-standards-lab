"""Replay consecutive annual issuer outlooks against strictly subsequent H2 revenue.

Only hand-transcribed facts and paraphrases are embedded. No network or PDF
library is required. Dates are document dates, not verified filing timestamps.
"""
import argparse
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import permutations, product
from pathlib import Path
from statistics import mean, median


@dataclass(frozen=True)
class Report:
    firm: str
    year: int
    dated: date
    financial_page: int
    prior3: float
    prior4: float
    q3: float
    q4: float
    outlook_page: int | None
    stress: bool | None
    event: str
    observation: str
    scheduled: float | None = None
    schedule_page: int | None = None

    @property
    def url(self):
        if self.firm == "Aecon":
            return ("https://www.aecon.com/docs/default-source/investor-briefcase/"
                    f"financial-reports/{self.year}/annual-report.pdf")
        symbol = {"Calian": "CGY", "Shawcor": "SCL", "AKITA": "AKT", "North American": "NOA"}[self.firm]
        return ("https://www.annualreports.com/HostedData/AnnualReportArchive/"
                f"{symbol[0].lower()}/TSX_{symbol}_{self.year}.pdf")


# Fiscal Q3 and Q4, first prior comparative then current pair, C$ millions.
# Page references count PDF sheets. Final reports only supply outcomes.
DATA = {
    "Aecon": [
        (2013, "2014-03-11", 28, 820.5, 932.1, 897.3, 906.2, 41, True, "award delay",
         "Mining awards taking longer than expected despite talks.", 1067, 24),
        (2014, "2015-03-04", 28, 897.3, 906.2, 840.4, 722.2, 42, True, "approval delay",
         "Less large pipeline work expected after approval delays. Other services strong.", 1578, 23),
        (2015, "2016-03-01", 29, 840.4, 722.2, 874.9, 874.3, 44, False, "new award",
         "Darlington awarded in January. Mining workload expected to hold despite uncertainty.", 1975, 24),
        (2016, "2017-03-07", 33, 874.9, 874.3, 838.1, 845.1, 48, True, "replacement needed",
         "Installation needs orders for H2. Alberta fabrication winding down even as a new mine site approaches.", 1304, 28),
        (2017, "2018-03-06", 19, 838.1, 845.1, 759.7, 685.0, 41, False, "preferred bidder",
         "Site C and REM preferred bidder. Mining ramp expected. Timing of new mining projects uncertain.", 1497, 14),
        # Sheet 19 in 2018 shows 759.8 for Q3 2017. Preserve 759.7 as originally reported.
        (2018, "2019-03-05", 19, 759.8, 685.0, 1019.7, 948.5),
    ],
    "Calian": [
        (2013, "2013-12-05", 18, 59.3, 58.1, 58.1, 57.5, 25, True, "customer cuts",
         "Federal cuts already hurt services. Defence capital bids still seen as opportunities on sheet 24.", 150, 15),
        (2014, "2014-12-04", 22, 58.1, 57.5, 53.8, 54.4, 29, True, "procurement cancellations",
         "Defence purchases delayed or cancelled, competition rising. Acquisitions bolster services.", 179, 17),
        (2015, "2015-12-03", 23, 53.8, 54.4, 64.3, 60.9, 30, True, "procurement cancellations",
         "Defence procurement warning repeated. Diversification outside federal work.", 178, 18),
        (2016, "2016-12-02", 22, 64.3, 60.9, 73.2, 68.8),
    ],
    "Shawcor": [
        (2013, "2014-02-27", 34, 390.497, 439.499, 525.848, 409.759, 44, True, "project run-off",
         "Major project activity rolling off. Management expects lower annual revenue despite active bidding.", 617, 44),
        (2014, "2015-03-04", 38, 525.848, 409.759, 469.597, 499.964, 41, True, "drilling cut",
         "Fewer wells and completions expected to reduce company revenue.", 766, 43),
        (2015, "2016-03-02", 75, 469.597, 499.964, 485.428, 455.260, 25, True, "commitment cuts",
         "Fewer international commitments. Material sales decline expected. Two projects ending Q1 on sheet 26.", 452, 26),
        (2016, "2017-03-02", 79, 485.428, 455.260, 259.139, 329.182),
    ],
    "AKITA": [
        (2014, "2015-03-04", 17, 33.096, 45.930, 36.556, 46.011, 29, True, "customer cancellations",
         "Customers cancelled winter drilling for shallow rigs. Conventional doubles also face lower demand."),
        (2015, "2016-03-03", 19, 36.556, 46.011, 22.021, 21.216, 30, True, "customer cuts",
         "Producer budgets cut. Lower activity and day rates anticipated."),
        (2016, "2017-03-03", 16, 22.021, 21.216, 6.616, 8.808, 27, False, "activity recovery",
         "Activity expected to pick up across a depressed market. Day rates still a concern."),
        (2017, "2018-03-07", 23, 6.616, 8.808, 14.908, 19.111),
    ],
    "North American": [
        (2014, "2015-02-17", 17, 116.2, 108.9, 134.7, 113.2, 20, True, "customer cuts",
         "Owners shifting spending away from new projects including SAGD. Existing mines protected. H2 unclear."),
        (2015, "2016-02-16", 20, 134.7, 113.2, 66.8, 65.0, 22, True, "deferral",
         "Non-mining construction deferrals expected through 2016. Summer mine work uncertain."),
        (2016, "2017-02-14", 21, 66.8, 65.0, 48.2, 62.2, 23, False, "earlier tenders",
         "More earthworks secured, stripping starts ramping in Q2. Summer calls for bids arriving early."),
        (2017, "2018-02-13", 21, 48.2, 62.2, 70.0, 82.0, 23, False, "new award",
         "Three-year copper site contract and stronger summer prospects. No service agreements expiring soon."),
        (2018, "2019-02-25", 21, 70.0, 82.0, 84.9, 131.0),
    ],
}

ARMS = {"warning": "financial", "change": "financial", "momentum": "financial",
        "blanket": "financial", "onset": "financial",
        "momentum_warning": "momentum", "momentum_change": "momentum",
        "schedule": "financial", "schedule_change": "schedule"}


def reports():
    for firm, items in DATA.items():
        for year, stamp, *values in items:
            if len(values) == 5:
                values.extend([None, None, "outcome only", ""])
            yield Report(firm, year, date.fromisoformat(stamp), *values)


def fiscal_end(report):
    return date(report.year, 9, 30) if report.firm == "Calian" else date(report.year, 12, 31)


def compare(previous, current, later, step=0.10):
    end = fiscal_end(later)
    origin = date(end.year, 3, 31) if end.month == 9 else date(end.year, 6, 30)
    if not (current.firm == later.firm and current.year + 1 == later.year
            and fiscal_end(current) < current.dated <= origin < end < later.dated
            and current.stress is not None):
        raise ValueError("Need a dated prior disclosure and the following fiscal year's result")
    if previous and not (previous.firm == current.firm and previous.year + 1 == current.year
                         and fiscal_end(previous) < previous.dated < fiscal_end(current)
                         and previous.stress is not None):
        raise ValueError("Missing or mismatched comparison report")

    flat = current.q3 + current.q4
    momentum = flat * flat / (current.prior3 + current.prior4)
    haircut = 1 - step * current.stress
    delta, transition, schedule = None, "no prior text", None
    if previous:
        delta = 1 + step * (previous.stress - current.stress)
        transition = ("repeated" if previous.stress else "new") if current.stress else (
            "absent after warning" if previous.stress else "still absent")
        if previous.scheduled is not None and current.scheduled is not None:
            schedule = flat * current.scheduled / previous.scheduled

    return dict(firm=current.firm, year=later.year, document=current.dated.isoformat(),
                buffer_days=(origin-current.dated).days, origin=origin.isoformat(),
                target_start=(origin+timedelta(days=1)).isoformat(), target_end=end.isoformat(),
                outcome_document=later.dated.isoformat(), event=current.event, stress=current.stress,
                transition=transition, financial=flat, warning=flat*haircut,
                change=None if delta is None else flat*delta,
                momentum=momentum, momentum_warning=momentum*haircut,
                momentum_change=None if delta is None else momentum*delta,
                schedule=schedule, schedule_change=None if schedule is None else schedule*delta,
                blanket=flat*(1-step), onset=None if delta is None else flat*min(delta, 1),
                actual=later.q3+later.q4)


def panel(step=0.10):
    archive = {(r.firm, r.year): r for r in reports()}
    for (firm, year), item in archive.items():
        if item.stress is not None:
            yield compare(archive.get((firm, year-1)), item, archive[firm, year+1], step)


def score(rows, arm):
    base = ARMS[arm]
    paired = [r for r in rows if r[arm] is not None]
    if not paired:
        return None

    def errors(rule):
        return [100 * abs(r[rule]-r["actual"])/r["financial"] for r in paired]

    a, b = errors(base), errors(arm)
    return dict(base=base, arm=arm, n=len(a), base_mae_pp=mean(a), mae_pp=mean(b),
                improvement_pp=mean(a)-mean(b), median_gain_pp=median(x-y for x,y in zip(a,b)),
                wins=sum(x>y for x,y in zip(a,b)), losses=sum(x<y for x,y in zip(a,b)),
                ties=sum(x==y for x,y in zip(a,b)))


def scores():
    for step in (0.05, 0.10, 0.20):
        rows = list(panel(step))
        groups = {"all": rows}
        if step == 0.10:
            groups.update({"complete pairs": [r for r in rows if r["change"] is not None],
                           "without AKITA or North American": [r for r in rows
                                                              if r["firm"] not in ("AKITA", "North American")],
                           "120 day buffer": [r for r in rows if r["buffer_days"] >= 120],
                           "2017 onward": [r for r in rows if r["year"] >= 2017],
                           "through 2016": [r for r in rows if r["year"] <= 2016]})
            for firm in DATA:
                groups["omit "+firm] = [r for r in rows if r["firm"] != firm]
                groups[firm] = [r for r in rows if r["firm"] == firm]
        for label, group in groups.items():
            for arm in ARMS:
                result = score(group, arm)
                if result:
                    yield dict(step=step, sample=label, **result)


def reassign(rows, arm):
    """Redistribute the same adjustments among issuers at each exact cutoff."""
    groups = {}
    for row in rows:
        if row[arm] is not None:
            groups.setdefault(row["origin"], []).append(row)
    possibilities = []
    for group in groups.values():
        moves = tuple(round(r[arm]/r["financial"] - 1, 10) for r in group)
        growth = [r["actual"]/r["financial"] - 1 for r in group]
        possibilities.append([
            sum(abs(y - x) for x, y in zip(order, growth))
            for order in sorted(set(permutations(moves)))
        ])
    n = sum(map(len, groups.values()))
    observed = score(rows, arm)["mae_pp"]
    errors = [100*sum(combo)/n for combo in product(*possibilities)]
    return dict(arm=arm, n=n, observed_pp=observed, mean_reassigned_pp=mean(errors),
                arrangements=len(errors), as_good_or_better=sum(e <= observed+1e-9 for e in errors))


def write(folder, name, rows):
    rows = list(rows)
    with (folder/name).open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    write(out, "reports.csv", (dict(**vars(r), url=r.url) for r in reports()))
    write(out, "forecasts.csv", panel())
    write(out, "scores.csv", scores())
    write(out, "reassign.csv", (reassign(list(panel()), arm) for arm in ("warning", "change")))


if __name__ == "__main__":
    main()
