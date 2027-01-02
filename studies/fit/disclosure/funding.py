"""Offline linkage of PTIF disclosures and separate federal execution controls."""
import argparse
import csv
from datetime import date, datetime
from decimal import Decimal
import html
from pathlib import Path
import re
from statistics import mean

from studies.fit.labour.wds import outside_repository

TABLES = (47, 29, 19, 312, 114, 120, 17, 57, 12, 11)


def plain(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def announcements(folder):
    """Each filename is the published project count, unique in this sample."""
    for source in TABLES:
        page = (folder / f"{source}.html").read_text(encoding="utf-8")
        issued, = re.findall(r'dcterms\.issued"[^>]*content="(\d{4}-\d\d-\d\d)', page)
        header, *rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", page, re.I | re.S)
        if (len(rows) != source or "Federal Funding Anticipated Start Date" not in plain(header)
                or "Public Transit Infrastructure Fund" not in plain(page)):
            raise ValueError(f"Unexpected table in {source}")
        for i, row in enumerate(rows, 1):
            cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)
            recipient, title, amount, planned = map(plain, cells)
            if not re.fullmatch(r"\$\s*[\d,]+", amount) or not (recipient and title):
                raise ValueError((source, i))
            yield dict(issued=issued, source=source, row=i, recipient=recipient,
                       title=title, dollars=int(amount[1:].replace(",", "")), planned=planned)


def link(events):
    """Keep every mention. First seen is relative to these tables only."""
    first, related, ledger, seen = {}, {}, [], set()
    # Put the province-wide list before its local extracts on the same date.
    for event in sorted(events, key=lambda e: (e["issued"], -e["source"], e["row"])):
        day = date.fromisoformat(event["issued"])
        try:
            start = datetime.strptime(event["planned"], "%B %d, %Y").date()
        except ValueError:
            start = None
        title = re.sub(r"\s+", "", event["title"].replace("’", "'")).rstrip(".")
        project = event["recipient"], title
        key = project, event["dollars"], event["planned"]
        ref = f'{event["source"]}/{event["row"]}'
        if (event["source"], key) in seen:
            raise ValueError("ambiguous within-list duplicate")
        seen.add((event["source"], key))
        status = "first_seen"
        if key in first:
            original = first[key]
            status = "parallel" if event["issued"] == original["issued"] else "repeat"
        else:
            first[key] = dict(event, ref=ref)
        ledger.append(dict(**event, lag_days=(day-start).days if start else None,
                           status=status, first_ref=first[key]["ref"],
                           related_prior=related.get(project),
                           first_seen_dollars=event["dollars"] if status == "first_seen" else 0))
        related.setdefault(project, ref)
    return ledger


def closes(rows):
    """December reports in C$ millions, compared with March-ending accounts."""
    prior, output = {}, []
    for row in sorted(rows, key=lambda r: (r["series"], int(r["march_end"]))):
        if not row["actual"]:
            continue
        series, year = row["series"], int(row["march_end"])
        issue = date.fromisoformat(row["public_by"])
        released = date.fromisoformat(row["actual_public_by"])
        if not issue < date(year, 3, 31) < released or (series, year) in prior:
            raise ValueError("Invalid closing pair")
        plan, q3, ytd, actual = (Decimal(row[k]) for k in ("plan", "oct_dec", "apr_dec", "actual"))
        residual = actual - ytd
        previous = prior.get((series, year-1))
        eligible = previous and previous[0] <= issue
        output.append(dict(series=series, march_end=year, public_by=issue, actual_public_by=released,
                           plan=plan, oct_dec=q3, apr_dec=ytd, actual=actual, residual=residual,
                           plan_error=abs(plan-actual), q3_error=abs(q3-residual),
                           prior_close_error=abs(previous[1]-residual) if eligible else None,
                           prior_year_error=abs(previous[2]-actual) if eligible else None))
        prior[series, year] = released, residual, actual
    return output


def execution(row):
    available, used = int(row["available"]), int(row["used"])
    if (sum(int(row[k]) for k in ("brought_forward", "main", "supplementary", "adjustments"))
            != available or available-used != int(row["variance"])+int(row["carried_forward"])):
        raise ValueError("Unreconciled transfer")
    return dict(**row, unused=available-used)


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def summary(mentions, closing, execution):
    for status in ("first_seen", "parallel", "repeat"):
        events = [e for e in mentions if e["status"] == status]
        known = [e for e in events if e["lag_days"] is not None]
        print(status, len(events), sum(e["dollars"] for e in events),
              "planned before issue", sum(e["lag_days"] > 0 for e in known), "/", len(known))
    for series in sorted({r["series"] for r in closing}):
        rows = [r for r in closing if r["series"] == series]
        matched = [r for r in rows if r["prior_close_error"] is not None]
        print(series, "residual > Q3", sum(r["residual"] > r["oct_dec"] for r in rows),
              "below plan", sum(r["actual"] < r["plan"] for r in rows), "of", len(rows),
              "closing share (%)", 100*sum(r["residual"] for r in rows)/sum(r["actual"] for r in rows))
        if matched:
            print("MAE", len(matched), {key: mean(r[key] for r in matched)
                  for key in ("plan_error", "q3_error", "prior_close_error", "prior_year_error")})
    for year in sorted({r["fy_start"] for r in execution}):
        print(year, {key: sum(int(r[key]) for r in execution if r["fy_start"] == year)
                     for key in ("available", "used", "unused")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tables", "defence", "contributions", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    outside_repository(args.output)
    outputs = {"mentions": link(announcements(args.tables)), "closing": closes(read(args.defence)),
               "execution": [execution(r) for r in read(args.contributions)]}
    args.output.mkdir(exist_ok=True, parents=True)
    for name, rows in outputs.items():
        with (args.output / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))
    summary(**outputs)


if __name__ == "__main__":
    main()
