"""Reconstruct the four 2014 issues for a separate retrospective check of 2015."""
import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path
import subprocess

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada import panel
from studies.fit.cpi import archive
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.rolling.targets import quarter
from . import accounts

# Keys are issue quarters, indexed from 1997Q1. Each release ends at issue minus one.
RELEASES = {68: "2014-02-28", 69: "2014-05-30", 70: "2014-08-29", 71: "2014-11-28"}
# Reference month, publication date, Government of Canada checklist week, document digest.
CPI = {
    68: (1, "2014-02-21", 8, "1d9f6d80fdcfacbc7567af5b2f34a67b2770c34e4301f1eab5a596e6d0c740c2"),
    69: (3, "2014-04-17", 16, "95017ce38a60cb50a4b828222f54522c88daf956582fcae4f8031f389756e1aa"),
    70: (6, "2014-07-18", 29, "86fc323797e276c58632007716f4998f8907a326d2a2aa775f4a2a45052f5a8a"),
    71: (9, "2014-10-17", 42, "77e6349980ab2248649fe42e888f6def006402dd2ddc73c37929e5593449d3ef"),
}


def _spec(q, k):
    member, label = targets.MEMBERS[k]
    return panel.Spec(panel.VINTAGE, (1, 1, 1, member, q - 62),
                      ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                       panel.english_date(RELEASES[q])))


def _metadata(get):
    cubes, vectors = get("cube"), get("vectors")
    note = unique(cubes[0]["footnote"], lambda f: f["footnoteId"] == 2)
    if panel.MARKER not in note["footnotesEn"] or (
            note["link"]["dimensionPositionId"], note["link"]["memberId"]) != (2, 1):
        raise ValueError("recheck historical reference prices")
    ids = {}
    for q in RELEASES:
        for k in accounts.REAL:
            s = _spec(q, k)
            vector = unique(vectors, lambda v: v["coordinate"] == coordinate(s.members))["vectorId"]
            if type(vector) is not int or vector <= 0 or vector in ids.values():
                raise ValueError("invalid or duplicate vintage vector")
            resolve_wds((k, s.table, vector, s.members, s.labels, 9, 6, 81, ""), cubes, vectors)
            ids[q, k] = vector
    return ids


def _requests(ids):
    return {quarter(q): (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds="
                         + ",".join(str(ids[q, k]) for k in accounts.REAL)
                         + "&startRefPeriod=1997-01-01&endReferencePeriod=" + panel.periods(count=q)[-1],
                         None) for q in RELEASES}


def _volumes(folder, capture):
    def obtain(part, requests, read):
        path = folder / part
        if capture and not path.exists():
            return wds.capture(path, requests, read)
        return wds.replay(path, requests, read, require_timezone=True)

    rows = [dict(productId=panel.VINTAGE, coordinate=coordinate(_spec(q, k).members))
            for q in RELEASES for k in accounts.REAL]
    ids = obtain("metadata", {
        "cube": (WDS + "getCubeMetadata", [dict(productId=panel.VINTAGE)]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord", rows),
    }, _metadata)

    def read(get):
        histories = {}
        for q in RELEASES:
            records = get(quarter(q))
            periods = panel.periods(count=q)
            if len(records) != len(accounts.REAL):
                raise ValueError("unexpected component count")
            series = {}
            for k in accounts.REAL:
                s = _spec(q, k)
                r = unique(records, lambda row: row["vectorId"] == ids[q, k])
                if (r["productId"], r["coordinate"]) != (s.table, coordinate(s.members)):
                    raise ValueError("wrong national accounts vintage or component")
                series[k] = panel.observations(s, r["vectorDataPoint"], periods)
            histories[q] = [{k: series[k][p] for k in accounts.REAL} for p in periods]
        return histories

    return obtain("volumes", _requests(ids), read)


def _table(text, month, day):
    """Read Table 5 in its own release, dropping incomplete quarters."""
    page = unique(text.split("\f"), lambda p: "Indexes (v41690973)" in p)
    heading, _, body = page.partition("Indexes (v41690973)")
    labels = (f"The Consumer Price Index – {archive.MONTH_NAMES[month - 1]} 2014", "Table 5",
              "The Consumer Price Index for Canada, all-items CPI, not seasonally adjusted, historical data",
              "Jan. Feb. Mar. Apr. May June July Aug. Sept. Oct. Nov. Dec. Annual", "2002=100")
    if any(label not in " ".join(heading.split()) for label in labels):
        raise ValueError("unexpected 2014 CPI table or index basis")
    levels, boundary, _ = body.partition("Percentage change from the corresponding month")
    rows = [line.split() for line in levels.splitlines() if line.strip()]
    if (not boundary or [row[0] for row in rows] != list(map(str, range(1995, 2015)))
            or any(len(row) != 14 for row in rows) or rows[-1][month+1:] != [".."] * (13-month)):
        raise ValueError("unexpected 2014 CPI month coverage")
    months = {f"{row[0]}-{m:02d}": archive.Month(archive.index_tenths(value), day)
              for row in rows[2:] for m, value in enumerate(row[1:13], 1)
              if row[0] != "2014" or m <= month}
    return {k.replace("-", ""): v for k, v in archive.quarter_means(months).items()}


def _prices(folder, capture):
    prices = {}
    for q, (month, day, week, digest) in CPI.items():
        path = archive.cache_file(folder, f"62-001-x201400{month}-eng.pdf")
        if capture and not path.exists():
            url = "https://publications.gc.ca/collections/collection_2014/statcan/62-001-x/" + path.name
            ref = f"https://publications.gc.ca/site/eng/weeklyChecklist/issues/2014/14-{week:02d}-full.html"
            raw = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                                           "--max-time", "45", "--max-filesize", "4000000",
                                           "--referer", ref, url])
        else:
            raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"changed 2014 CPI archive for {quarter(q)}")
        text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=raw).decode()
        prices[q] = _table(text, month, date.fromisoformat(day))
        if capture and not path.exists():
            with path.open("xb") as out:
                out.write(raw)
    return prices


def _history(q, levels, prices):
    end = bank.quarter_end(quarter(q))
    if date.fromisoformat(RELEASES[q]) > end or len(levels) != q:
        raise ValueError("late or incomplete national accounts")
    if set(prices) != set(map(quarter, range(q))) or any(p.available_on > end for p in prices.values()):
        raise ValueError("late or incomplete CPI history")
    return {quarter(i): dict({k: float(row[k]) for k in accounts.REAL},
                             CPI=float(prices[quarter(i)].level))
            for i, row in enumerate(levels)}


def load(folder: Path, releases: Path, cpi: Path, *, capture=False):
    """Return dated level histories and separate first-release growth targets, keyed by issue."""
    folder = archive.outside_repo(folder)
    volumes, prices = _volumes(folder, capture), _prices(folder, capture)
    histories = {quarter(q): _history(q, volumes[q], prices[q]) for q in RELEASES}
    outcomes = accounts._volumes(releases)
    observed = accounts._prices(cpi)
    actuals = {}
    for q in RELEASES:
        snapshot = outcomes[q+4]
        growth = targets.changes(snapshot[q], snapshot[q+4])
        base, end = observed[quarter(q)], observed[quarter(q+4)]
        if max(base.available_on, end.available_on) > date.fromisoformat(targets.release(q+4)):
            raise ValueError("CPI unavailable when scoring the 2015 release")
        actuals[quarter(q)] = {k: growth[k] for k in (*accounts.REAL, "gap")}
        actuals[quarter(q)]["CPI"] = float(100 * (end.level / base.level - 1))
    return histories, actuals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "releases", "cpi"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--capture", action="store_true", help="download missing 2014 inputs")
    histories, actuals = load(**vars(parser.parse_args()))
    for issue, history in histories.items():
        print(issue, len(history), "quarters through", max(history), "target", "2015" + issue[-2:])
