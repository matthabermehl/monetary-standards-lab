"""Capture strictly historical WDS slices and recheck their release definitions offline."""
import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
from time import sleep
import statistics

from evidence.ingest.metadata import WDS, WDS_SERIES, coordinate, resolve_wds, unique, wds_objects

DATES = (
    "2014-11-28", "2015-03-03", "2015-05-29", "2015-09-01", "2015-12-01",
    "2016-03-01", "2016-05-31", "2016-08-31", "2016-11-30", "2017-03-02",
    "2017-05-31", "2017-08-31", "2017-12-01", "2018-03-02", "2018-05-31",
    "2018-08-30", "2018-11-30", "2019-03-01", "2019-05-31", "2019-08-30",
    "2019-11-29",
)
ANNUAL = "Seasonally adjusted at annual rates"
VINTAGE = 36100431
MARKER = "Vintages of release dates between November 30th 2012 to August 30, 2018 are in chained (2007) dollar."
NEXT_BASE = "Vintages of release dates between November 30th 2018 to September 1st, 2023 are in chained (2012) dollar."


@dataclass(frozen=True)
class Spec:
    table: int
    members: tuple
    labels: tuple
    frequency: int = 9
    scale: int = 6
    uom: int = 81
    vector: int | None = None


def english_date(stamp):
    day = date.fromisoformat(stamp)
    month = ("January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December")[day.month - 1]
    return f"{month} {day.day:02d}, {day.year}"


def specs():
    result = {}
    for i, released in enumerate(DATES, 9):
        for key, member, name in (("C", 2, "Household final consumption expenditure"),
                                  ("Y", 30, "Gross domestic product at market prices")):
            # The price member name uses today's base. Table footnote 2 overrides it.
            result[key + str(i)] = Spec(VINTAGE, (1, 1, 1, member, i),
                ("Canada", "Chained (2017) dollars", ANNUAL, name,
                 english_date(released)))
    for key, member, name in (
        ("income", 12, "Equals: disposable income before payment of interest"),
        ("service", 13, "Total debt payments"), ("mortgage", 14, "Mortgage debt payments"),
        ("principal", 16, "Total obligated payments of principal"),
        ("mprincipal", 17, "Obligated mortgage principal payments"),
        ("interest", 19, "Total interest paid"), ("minterest", 20, "Mortgage interest paid"),
        ("dsr", 22, "Debt service ratio"), ("mdsr", 23, "Mortgage debt service ratio"),
    ):
        scale, unit = (0, 270) if member >= 22 else (6, 81)
        result[key] = Spec(11100065, (1, 1, member), ("Canada", ANNUAL, name), 9, scale, unit,
                           1001696791 + member)
    for key, table, vector, ids, labels, freq, scale, unit, _ in WDS_SERIES:
        if key in ("unemployment", "cpi", "gdp_real"):
            result[key] = Spec(table, ids, labels, freq, scale, unit, vector)
    result["consumption"] = Spec(36100104, (1, 1, 1, 2),
        ("Canada", "Chained (2017) dollars", ANNUAL, "Household final consumption expenditure"),
        vector=62305724)
    return result


SERIES = specs()


def resolve(cubes, vectors):
    cube = unique(cubes, lambda c: int(c["productId"]) == VINTAGE)
    note = unique(cube["footnote"], lambda f: f["footnoteId"] == 2)
    if not all(s in note["footnotesEn"] for s in (MARKER, NEXT_BASE)) or (
            note["link"]["dimensionPositionId"], note["link"]["memberId"]) != (2, 1):
        raise ValueError("recheck vintage price bases")
    ids = {}
    for key, spec in SERIES.items():
        row = unique(vectors, lambda v: int(v["productId"]) == spec.table
                     and v["coordinate"] == coordinate(spec.members))
        vector = spec.vector or row["vectorId"]
        if type(vector) is not int or vector <= 0 or vector in ids.values():
            raise ValueError("ambiguous vector")
        resolve_wds((key, spec.table, vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, ""), cubes, vectors)
        ids[key] = vector
    return ids


def quarter(stamp):
    d = date.fromisoformat(stamp)
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def periods(frequency=9, count=92):
    stride = 3 if frequency == 9 else 1
    return [f"{1997 + m // 12}-{m % 12 + 1:02d}-01" for m in range(0, 3 * count, stride)]


def observations(spec, rows, expected):
    result = {}
    for row in rows:
        period = row["refPer"]
        raw = row.get("refPerRaw", period)
        same = quarter(raw) == quarter(period) if spec.frequency == 9 else raw == period
        if period in result or period not in expected or not same:
            raise ValueError("duplicate, wrong or out-of-window reference period")
        if (row["frequencyCode"], row["scalarFactorCode"], row["symbolCode"],
            row["securityLevelCode"], row["statusCode"]) != (spec.frequency, spec.scale, 0, 0, 0):
            raise ValueError(f"unusable status or scale for {period} in {spec.table}")
        decimals = 2 if spec.uom == 270 else 1 if spec.frequency == 6 else 0
        if row["decimals"] != decimals:
            raise ValueError("changed publisher reporting precision")
        value = row["value"]
        if type(value) not in (Decimal, int) or not Decimal(value).is_finite() or value < 0:
            raise ValueError("invalid numeric value")
        if Decimal(value) != Decimal(value).quantize(Decimal(10) ** -decimals):
            raise ValueError("value differs from reported precision")
        if value == 0 and spec.table in (VINTAGE, 36100104, 18100004):
            raise ValueError("invalid price or volume")
        if datetime.fromisoformat(row["releaseTime"]).date() < date.fromisoformat(period):
            raise ValueError("invalid release chronology")
        result[period] = Decimal(value)
    if set(result) != set(expected):
        raise ValueError("incomplete historical slice")
    return result


def growth(series, released, levels):
    result = []
    for a, b in zip(periods(), periods()[1:]):
        if a in levels and b in levels:
            result.append((series, quarter(b), released, (levels[b] / levels[a] - 1) * 100))
    return result


def reconcile(row):
    """Allow for independent rounding of whole CAD millions and hundredths of a point."""
    errors = []
    for total, principal, interest, ratio in (("service", "principal", "interest", "dsr"),
                                               ("mortgage", "mprincipal", "minterest", "mdsr")):
        d, n = Decimal(row["income"]), Decimal(row[total])
        if d <= 1 or abs(n - row[principal] - row[interest]) > 1:
            raise ValueError("payment components or denominator disagree")
        half = Decimal("0.5")
        # Reported sum and denominator are rounded separately.
        low, high = 100 * (n - half) / (d + half), 100 * (n + half) / (d - half)
        if not low - Decimal(".005") <= row[ratio] <= high + Decimal(".005"):
            raise ValueError("unreconciled published debt ratio")
        errors.append(abs(100 * n / d - row[ratio]))
    return tuple(errors)


def acquire(directory, live=False):
    """The same fixed request plan drives a new capture and a disconnected replay."""
    if directory.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("choose a cache outside the repository")
    manifest_path = directory / "capture.json"
    if live:
        directory.mkdir(mode=0o700, exist_ok=False)
        manifest = {}
    else:
        manifest = json.loads(manifest_path.read_text())

    def get(name, method, payload=None):
        path = directory / (name + ".json")
        url = WDS + method
        if live:
            command = ["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                       "--max-time", "45", "--max-filesize", "5000000", url]
            if payload:
                command.extend(["-H", "Content-Type: application/json", "--data", json.dumps(payload)])
            raw = subprocess.check_output(command)
            path.write_bytes(raw)
            sleep(0.15)
        else:
            raw = path.read_bytes()
        identity = dict(url=url, body=payload, sha256=hashlib.sha256(raw).hexdigest())
        if live:
            manifest[name] = identity | {"retrieved_utc": datetime.now(timezone.utc).isoformat()}
            manifest_path.write_text(json.dumps(manifest, indent=2))
        elif any(manifest[name][key] != value for key, value in identity.items()):
            raise ValueError(f"changed input or request for {name}")
        data = json.loads(raw, parse_float=Decimal)
        return list(wds_objects(data if isinstance(data, list) else [data]))

    cubes = get("cubes", "getCubeMetadata",
                [{"productId": pid} for pid in sorted({s.table for s in SERIES.values()})])
    vectors = get("vectors", "getSeriesInfoFromCubePidCoord",
                  [{"productId": s.table, "coordinate": coordinate(s.members)} for s in SERIES.values()])
    ids = resolve(cubes, vectors)
    vintage_rows, revised = [], {}
    groups = [(f"v{i}", (f"C{i}", f"Y{i}"), i + 62) for i in range(9, 30)]
    groups.append(("revised", tuple(k for k, s in SERIES.items() if s.table != VINTAGE), 92))
    for group, keys, size in groups:
        end = periods(6, size)[-1]
        query = ("getDataFromVectorByReferencePeriodRange?vectorIds=" +
                 ",".join(str(ids[k]) for k in keys) + "&startRefPeriod=1997-01-01&endReferencePeriod=" + end)
        objects = get(group, query)
        if len(objects) != len(keys):
            raise ValueError("unexpected number of series")
        for key in keys:
            spec = SERIES[key]
            obj = unique(objects, lambda o: o["vectorId"] == ids[key])
            if (obj["productId"], obj["coordinate"]) != (spec.table, coordinate(spec.members)):
                raise ValueError("unexpected WDS series")
            values = observations(spec, obj["vectorDataPoint"], periods(spec.frequency, size))
            if group == "revised":
                revised[key] = values
            else:
                vintage_rows.extend(growth(key[0], DATES[size - 71], values))
    return vintage_rows, revised, manifest


def training(rows):
    """Use the last release before 1 March 2015. No later releases or derived revisions."""
    result = {}
    expected = [quarter(date_) for date_ in periods(count=71)[1:]]
    for key in ("C", "Y"):
        selected = sorted((when, value) for series, when, vintage, value in rows
                          if series == key and vintage == DATES[0])
        if [when for when, _ in selected] != expected:
            raise ValueError("incomplete or duplicate training growth")
        result[key] = tuple(float(value) for _, value in selected)
    return result


def revised_table(data):
    """Keep currently published history out of the dated growth panel."""
    result = []
    months = periods(6)
    dates = periods()
    debt_series = [k for k, spec in SERIES.items() if spec.table == 11100065]
    for i, stamp in enumerate(dates):
        group = months[3 * i:3 * i + 3]
        cpi, unemployment = (sum(data[key][m] for m in group) / 3 for key in ("cpi", "unemployment"))
        errors = reconcile({key: data[key][stamp] for key in debt_series})
        row = dict(quarter=quarter(stamp), cpi=cpi, unemployment_pct=unemployment,
                   cpi_yoy_pct=(cpi / result[i-4]["cpi"] - 1) * 100 if i >= 4 else None,
                   service_pct=data["dsr"][stamp], mortgage_pct=data["mdsr"][stamp],
                   service_error_pp=errors[0], mortgage_error_pp=errors[1])
        for key in ("consumption", "gdp_real"):
            row[key + "_growth_pct"] = (
                (data[key][stamp] / data[key][dates[i-1]] - 1) * 100 if i > 0 else None)
        result.append(row)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--live", action="store_true", help="create a new private capture")
    args = parser.parse_args()
    rows, revised, manifest = acquire(args.cache, args.live)
    dated = training(rows)
    quarterly = revised_table(revised)
    with (args.cache / "revised-only.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(quarterly[0]))
        writer.writeheader()
        writer.writerows(quarterly)
    with (args.cache / "growth.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["series", "quarter", "released_on", "growth_pct"])
        writer.writerows(rows)
    print(json.dumps({"vintages": len(DATES), "growth_rows": len(rows),
                      "training_rows": sum(r[2] == DATES[0] for r in rows),
                      "training_pct": {k: [statistics.mean(v), statistics.stdev(v)] for k, v in dated.items()},
                      "revised_quarters": len(quarterly),
                      "max_ratio_errors_pp": {k: float(max(r[k] for r in quarterly))
                                              for k in ("service_error_pp", "mortgage_error_pp")},
                      "sources": {k: {f: v[f] for f in ("sha256", "retrieved_utc")} for k, v in manifest.items()}}, indent=2))


if __name__ == "__main__":
    main()
