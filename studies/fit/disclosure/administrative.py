"""Compare dated federal year-end accounting adjustments with real spending revisions."""
import argparse
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import html
import json
import math
from pathlib import Path
import re
from statistics import mean
import subprocess

from studies.fit.labour.wds import outside_repository

BASE = "https://www.canada.ca/en/department-finance/services/publications"
NEWS = ("https://www.canada.ca/en/department-finance/news/2020/11/government-of-canada-"
        "releases-supporting-canadians-and-fighting-covid-19-fall-economic-statement-2020.html")
YEARS = range(2020, 2027)


def sources():
    yield "catalogue", BASE + ".html"
    yield "annual-news-2020", NEWS
    for year in YEARS:
        yield f"march-{year}", f"{BASE}/fiscal-monitor/{year}/03.html"
        if year < 2024:
            yield f"report-{year}", f"{BASE}/annual-financial-report/{year}/report.html"
        else:
            yield f"annual-{year}", f"{BASE}/annual-financial-report/{year}.html"


def pages(folder, capture):
    outside_repository(folder)
    manifest = folder / "receipts.json"
    if capture:
        folder.mkdir(parents=True, exist_ok=False)
        receipts = {}
    else:
        receipts = json.loads(manifest.read_text())
    result = {}
    for name, url in sources():
        path = folder / (name + ".html")
        if capture:
            raw = subprocess.check_output(["curl", "-fsSL", "--max-time", "45", "--retry", "2", url])
            path.write_bytes(raw)
            receipts[name] = dict(url=url, retrieved=datetime.now(timezone.utc).isoformat(),
                                  sha256=sha256(raw).hexdigest())
        data = path.read_bytes()
        rec = receipts[name]
        if rec["url"] != url or sha256(data).hexdigest() != rec["sha256"]:
            raise ValueError(f"changed fiscal report or receipt for {name}")
        result[name] = data.decode()
    if capture:
        manifest.write_text(json.dumps(receipts, indent=2) + "\n")
    return result


def publication_dates(documents, year):
    if year == 2020:
        # May issue, independently reported by May 29. See administrative.md.
        news = documents["annual-news-2020"]
        if ('"datePublished": "2020-11-30' not in news
                or "Annual Financial Report" not in news or "May 2020" not in documents["march-2020"]):
            raise ValueError("missing 2020 release evidence")
        return "2020-05-29", "2020-11-30"

    def lookup(path):
        dates = re.findall(re.escape(path) + r'"[^\n]*?<time datetime="([\d-]+)"', documents["catalogue"])
        if len(dates) != 1 or date.fromisoformat(dates[0]).year != year:
            raise ValueError(f"missing or ambiguous publication date for {path}")
        return dates[0]
    return lookup(f"/fiscal-monitor/{year}/03.html"), lookup(f"/annual-financial-report/{year}.html")


def plain(markup):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", markup)).split())


def expenses(page, year, annual):
    """Return current FY C$ million, including and (when available) excluding actuarial losses."""
    title = (f"Annual Financial Report of the Government of Canada Fiscal Year {year-1}-{year}"
             if annual else f"The Fiscal Monitor - March {year}")
    if title not in plain(page):
        raise ValueError(f"expected {title}")
    operations, losses = [], set()
    for row in re.findall(r"<tr\b.*?</tr>", page, re.I | re.S):
        cells = [plain(x) for x in re.findall(r"<t[dh]\b.*?>(.*?)</t[dh]>", row, re.I | re.S)]
        if len(cells) != (4 if annual else 7):
            continue
        label = cells[0]
        # Annual columns are budget, current, prior. March ends with prior FY, current FY, %.
        value = cells[-2].replace(",", "")
        if label.startswith("Other expenses, excluding net actuarial losses" if annual else "Total other expenses"):
            operations.append(int(value))
        if label.startswith("Net actuarial losses") and (not annual or value.startswith("(")):
            losses.add(int(value.strip("()")))
    if len(operations) != 1:
        raise ValueError("missing or ambiguous operating expense")
    if year == 2020 and not annual:
        return operations[0], None  # Reclassification at the annual release, note 3.
    if len(losses) != 1:
        raise ValueError("missing or conflicting net actuarial loss")
    return operations[0] + losses.pop(), operations[0]


def compare(rows, year, dates, march, annual):
    targets = {f"{year-1}Q{q}" for q in (2, 3, 4)} | {f"{year}Q1"}
    selected = [r for r in rows if r["release"].startswith(str(year))
                and int(r["release"][5:7]) in (11, 12) and r["series"] in ("G", "Y")
                and r["target"] in targets]
    (previous, release), = {(r["previous_release"], r["release"]) for r in selected}
    start, end = map(date.fromisoformat, (previous, release))
    preliminary, final = map(date.fromisoformat, dates)
    if not (preliminary < start and start.year == year and start.month in (8, 9)):
        raise ValueError("March report must precede the Q2 edition")
    timely = start < final < end
    result = dict(previous=previous, release=release, monitor=dates[0], annual=dates[1],
                  days=(end-final).days, preliminary=march[0], audited=annual[0] if timely else None,
                  change=annual[0]-march[0] if timely else None,
                  ex_losses=annual[1]-march[1] if timely and march[1] is not None else None)
    for key in ("G", "Y"):
        subset = [r for r in selected if r["series"] == key]
        if len(subset) != 4 or {r["target"] for r in subset} != targets:
            raise ValueError("require four distinct fiscal endpoints for each series")
        result[key] = mean(float(r["revision"]) for r in subset)
        if not math.isfinite(result[key]):
            raise ValueError("non-finite revision")
    return result


def replay(folder, ledger, capture=False):
    docs = pages(folder, capture)
    with ledger.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [compare(rows, y, publication_dates(docs, y), expenses(docs[f"march-{y}"], y, False),
                    expenses(docs[f"report-{y}" if y < 2024 else f"annual-{y}"], y, True))
            for y in YEARS]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    print(json.dumps(replay(args.folder, args.ledger, args.capture), indent=2))
