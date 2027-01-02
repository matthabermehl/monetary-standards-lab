"""Preserve the quarter-end call and estimate revisions in a separate output."""
import argparse
import csv
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from studies.fit.rolling.bank import period, quarter_index
from studies.fit.rolling.targets import quarter
from studies.fit.yearahead import issue
from . import lead, vintages


def calendar(origin, last_release):
    """Frozen historical calibration. Never use a revision after the input edition."""
    annual = origin.endswith("Q3")  # Q3 accounts come out during Q4
    stop = date.fromisoformat(last_release)
    with Path(__file__).with_name("revision-history.csv").open() as f:
        sample = [r for r in csv.DictReader(f) if date.fromisoformat(r["release"]) <= stop
                  and r["latest_prior"].endswith("Q2") == annual]
    if not sample:
        raise ValueError("no comparable prior release")
    return dict(reference_end=period(quarter_index(origin)-1), next_accounts=origin,
                annual_update=annual, comparable=len(sample),
                major_count=sum(int(r["major"]) for r in sample),
                mean_absolute_revision_pp=mean(float(r["mean_abs"]) for r in sample),
                threshold_pp=vintages.MAJOR, window_quarters=vintages.WINDOW,
                last_comparable=sample[-1]["release"])


def advance(snapshot, page, publication, as_of, next_release):
    """A separate estimate for the prior calendar year before the national release."""
    year = int(snapshot["issue"][:4])
    if not (snapshot["issue"] == f"{year}Q3" and date.fromisoformat(snapshot["as_of"])
            == date(year,9,30) < publication <= as_of < next_release <= date(year,12,31)):
        raise ValueError("need the September forecast and a subsequent, already public annual headline before Q3 accounts")
    if year < 2020:
        raise ValueError("exclude earlier same-day or unverified national releases")
    # An actual release takes precedence over an obsolete scheduled date.
    with Path(__file__).with_name("revision-history.csv").open() as f:
        for row in csv.DictReader(f):
            if row["latest_prior"] == f"{year}Q2" and row["release"] != next_release.isoformat():
                raise ValueError("use the actual archived Q3 publication date")
    rate = lead.extract(page, publication.isoformat())
    rows = [snapshot["history"][quarter(t)] for t in range((year - 1997) * 4 + 2)]
    shift = round(rate - round(lead.annual(rows, year-1), 1), 1)
    estimates = {}
    for t in range(len(rows)-6, len(rows)-2):
        prior = vintages.growth(rows, t, "Y")
        estimates[quarter(t)] = dict(previous=prior, projected=prior+shift)
    return dict(publication=publication.isoformat(), as_of=as_of.isoformat(),
                expires=next_release.isoformat(), national_rate=rate, shift_pp=shift,
                prior_year=estimates, shared_source=True)


def report(snapshot, notice=None):
    """No hypothetical economic or survey correction enters the forecast."""
    call = issue.forecast(snapshot)
    watch = calendar(call["issue"], call["release"])
    if notice:
        watch["estimate"] = advance(snapshot, *notice)
    return dict(forecast=call, revision_watch=watch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="a saved quarter-end snapshot.json")
    parser.add_argument("--notice", type=Path, help="the dated provincial accounts HTML")
    for flag in ("publication", "as-of", "next-release"):
        parser.add_argument("--"+flag, type=date.fromisoformat)
    args = parser.parse_args()
    dates = [args.publication, args.as_of, args.next_release]
    if any([args.notice, *dates]) and not all([args.notice, *dates]):
        parser.error("provide the annual page and all three dates together")
    raw = args.snapshot.read_bytes()
    page = args.notice.read_bytes() if args.notice else None
    notice = (page.decode(), *dates) if page is not None else None
    results = report(issue.parse(raw), notice)
    results["snapshot_sha256"] = sha256(raw).hexdigest()
    if page is not None:
        results["notice_sha256"] = sha256(page).hexdigest()
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
