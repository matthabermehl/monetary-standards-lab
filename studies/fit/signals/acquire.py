"""Capture or replay one Canadian quarter-end history from bounded WDS requests."""
import argparse
from calendar import monthrange
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada import panel
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.yearahead import issue as issuer

REAL = tuple(k for k in issuer.CORE if k != "CPI")
CPI = panel.SERIES["cpi"]
TORONTO = ZoneInfo("America/Toronto")


def _today():
    return datetime.now(TORONTO).date()


def _published(stamp):
    release = datetime.fromisoformat(stamp)
    if release.utcoffset() is not None:
        release = release.astimezone(TORONTO)
    return release.date()


def _cutoff(issue):
    end = bank.quarter_end(issue)
    if issue < "2015Q1" or end > _today():
        raise ValueError("expected a quarter-end from 2015Q1 through today in Toronto")
    return end


def _vintage(cube, end, prior):
    releases = unique(cube["dimension"], lambda d: d["dimensionPositionId"] == 5)
    if releases["dimensionNameEn"] != "Release":
        raise ValueError("expected the dated national accounts archive")
    days = {}
    for row in releases["member"]:
        day = datetime.strptime(row["memberNameEn"], "%B %d, %Y").date()
        if day in days or row["memberId"] in days.values():
            raise ValueError("duplicate release date or member")
        days[day] = row["memberId"]
    day = max((d for d in days if prior < d <= end), default=None)
    if day is None:
        raise ValueError("no eligible release for the preceding quarter")
    note = unique(cube["footnote"], lambda row: row["footnoteId"] == 2)
    markers = (panel.MARKER, panel.NEXT_BASE, "All other vintages of release dates are in chained (2017) dollar.")
    if (not all(part in note["footnotesEn"] for part in markers)
            or (note["link"]["dimensionPositionId"], note["link"]["memberId"]) != (2, 1)):
        raise ValueError("verify archive price bases before using this table")
    base = 2007 if day <= date(2018, 8, 30) else 2012 if day <= date(2023, 9, 1) else 2017
    return day, days[day], base


def _vectors(cubes, specs, metadata):
    if len(metadata) != len(specs):
        raise ValueError("unexpected number of WDS vectors")
    ids = {}
    for key, spec in specs.items():
        match = unique(metadata, lambda row: (row["productId"], row["coordinate"])
                       == (spec.table, coordinate(spec.members)))
        vector = spec.vector or match["vectorId"]
        if type(vector) is not int or vector <= 0 or vector in ids.values():
            raise ValueError("invalid or duplicate WDS vector")
        resolve_wds((key, spec.table, vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, ""), cubes, metadata)
        ids[key] = vector
    return ids


def _slice(ids, last):
    return (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds=" + ",".join(map(str, ids))
            + "&startRefPeriod=1997-01-01&endReferencePeriod=" + last, None)


def _series(rows, spec, vector, expected):
    obj = unique(rows, lambda row: row["vectorId"] == vector)
    if (obj["productId"], obj["coordinate"]) != (spec.table, coordinate(spec.members)):
        raise ValueError("wrong vintage or series")
    points = obj["vectorDataPoint"]
    values = panel.observations(spec, points, expected)
    stamps = {p["refPer"]: _published(p["releaseTime"]) for p in points}
    if max(stamps.values()) > _today():
        raise ValueError("WDS update in the future")
    return values, stamps


def _price_dates(prices, values, stamps, end, saved):
    if prices is not None:
        from .prices import months
        records = months(Path(prices), max(values)[:7])
        if set(records) != {p[:7] for p in values} or any(
                records[p[:7]].tenths != value * 10 for p, value in values.items()):
            raise ValueError("WDS CPI levels disagree with the dated monthly archive")
        dates = {p: records[p[:7]].available_on for p in values}
    elif saved is not None:
        dates = {p: date.fromisoformat(day) for p, day in saved.items()}
    else:
        dates = stamps
    if dates.keys() != values.keys():
        raise ValueError("incomplete CPI release evidence")
    for period, available in dates.items():
        d = date.fromisoformat(period)
        if not d.replace(day=monthrange(d.year, d.month)[1]) < available <= end:
            raise ValueError(f"CPI at {period} lacks eligible release evidence, supply --prices")
    return {p: d.isoformat() for p, d in dates.items()}


def _read(get, requests, issue, full, prices, saved):
    end = _cutoff(issue)
    count = bank.quarter_index(issue) - bank.quarter_index("1997Q1")
    prior = bank.quarter_end(targets.quarter(count - 1))
    cubes = get("cubes")
    accounts = unique(cubes, lambda c: int(c["productId"]) == panel.VINTAGE)
    release, member, base = _vintage(accounts, end, prior)
    specs = {}
    for k in REAL:
        mid, label = targets.MEMBERS[k]
        specs[k] = panel.Spec(panel.VINTAGE, (1, 1, 1, mid, member),
                              ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                               panel.english_date(release.isoformat())))
    if full:
        cpi = unique(cubes, lambda c: int(c["productId"]) == CPI.table)
        if cpi["cubeTitleEn"] != "Consumer Price Index, monthly, not seasonally adjusted":
            raise ValueError("expected unadjusted monthly CPI")
        specs["CPI"] = CPI
    requests["metadata"] = (WDS + "getSeriesInfoFromCubePidCoord", [
        dict(productId=s.table, coordinate=coordinate(s.members)) for s in specs.values()])
    ids = _vectors(cubes, specs, get("metadata"))
    periods = panel.periods(count=count)
    requests["volumes"] = _slice([ids[k] for k in REAL], periods[-1])
    rows = get("volumes")
    if len(rows) != len(REAL):
        raise ValueError("incomplete or duplicate national accounts series")
    # Updates to the archive table can postdate the issue. The release member dates the vintage.
    levels = {k: _series(rows, specs[k], ids[k], periods)[0] for k in REAL}
    history = {targets.quarter(i): {k: float(levels[k][p]) for k in REAL} for i, p in enumerate(periods)}
    source = f"Statistics Canada 36-10-0431-01, {release} vintage, millions of chained {base} CAD SAAR"
    dates = {}
    if full:
        months = panel.periods(6, count)
        requests["cpi"] = _slice([ids["CPI"]], months[-1])
        prices_data = get("cpi")
        if len(prices_data) != 1:
            raise ValueError("expected one national all-items CPI series")
        values, stamps = _series(prices_data, CPI, ids["CPI"], months)
        dates = _price_dates(prices, values, stamps, end, saved)
        for i, row in enumerate(history.values()):
            row["CPI"] = float(sum(values[p] for p in months[3*i:3*i+3]) / 3)
        source += " + 18-10-0004-01 v41690973, unadjusted CPI (2002=100), monthly mean"
    available = max(release.isoformat(), max(dates.values(), default=""))
    snapshot = dict(issue=issue, as_of=end.isoformat(), release=available, source=source, history=history)
    if full:
        issuer.forecast(snapshot)
    return snapshot, dict(issue=issue, accounts_release=release.isoformat(), price_base=base,
                          vectors=ids, cpi_dates=dates, dated_archive=prices is not None or saved is not None)


def _encoded(record):
    return (json.dumps(record, allow_nan=False, indent=2) + "\n").encode()


def _run(folder, issue, full, prices, manifest=None):
    _cutoff(issue)
    pids = [panel.VINTAGE, CPI.table] if full else [panel.VINTAGE]
    requests = {"cubes": (WDS + "getCubeMetadata", [dict(productId=p) for p in pids])}
    monthly = folder / "monthly_dates.json"
    saved = issuer.parse(monthly.read_bytes()) if manifest and manifest["dated_archive"] else None

    def read(get):
        return _read(get, requests, issue, full, prices, saved)

    if manifest is None:
        data, proof = wds.capture(folder / "wds", requests, read)
    else:
        data, proof = wds.replay(folder / "wds", requests, read, require_timezone=True)
    if full:
        dates = proof.pop("cpi_dates")
        raw_dates = _encoded(dates)
        proof.update(cpi_available=max(dates.values()), cpi_dates_sha256=sha256(raw_dates).hexdigest())
        if manifest is None:
            monthly.write_bytes(raw_dates)
        elif raw_dates != monthly.read_bytes():
            raise ValueError("changed monthly publication dates")
    raw = _encoded(data)
    proof.update(snapshot_sha256=sha256(raw).hexdigest(),
                 requests_sha256=sha256((folder / "wds/capture.json").read_bytes()).hexdigest())
    if manifest is None:
        (folder / "snapshot.json").write_bytes(raw)
        (folder / "manifest.json").write_bytes(_encoded(proof))
    elif proof != manifest or raw != (folder / "snapshot.json").read_bytes():
        raise ValueError("changed capture manifest or snapshot")
    return data


def _capture(issue, folder, full, prices):
    folder = Path(folder)
    wds.outside_repository(folder)
    _cutoff(issue)
    if folder.exists():
        raise ValueError("choose a new capture folder")
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp) / "snapshot"
        stage.mkdir(mode=0o700)
        data = _run(stage, issue, full, prices)
        stage.rename(folder)
        return data


def _replay(folder, full, prices):
    folder = Path(folder)
    wds.outside_repository(folder)
    manifest = issuer.parse((folder / "manifest.json").read_bytes())
    return _run(folder, manifest["issue"], full, prices, manifest)


def capture(issue, folder, *, prices=None):
    return _capture(issue, folder, True, prices)


def replay(folder, *, prices=None):
    return _replay(folder, True, prices)


def capture_volumes(issue, folder):
    return _capture(issue, folder, False, None)


def replay_volumes(folder):
    return _replay(folder, False, None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("capture", "replay"):
        part = sub.add_parser(name)
        if name == "capture":
            part.add_argument("issue")
        part.add_argument("folder", type=Path)
        inputs = part.add_mutually_exclusive_group()
        inputs.add_argument("--prices", type=Path, help="cross-check the dated CPI archive")
        inputs.add_argument("--volumes-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "capture":
            data = _capture(args.issue, args.folder, not args.volumes_only, args.prices)
        else:
            data = _replay(args.folder, not args.volumes_only, args.prices)
        print(json.dumps(data, allow_nan=False, indent=2))
    except (OSError, ArithmeticError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
