"""Bounded regional series for the Canadian housing replay."""

from dataclasses import dataclass
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from functools import partial
import json
from math import isfinite
from pathlib import Path
from urllib.parse import urlencode

from evidence.ingest.metadata import WDS, coordinate, unique
from studies.fit.labour import wds

PROVINCES = ("Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia",
             "New Brunswick", "Quebec", "Ontario", "Manitoba", "Saskatchewan",
             "Alberta", "British Columbia")
PRODUCERS = ("Newfoundland and Labrador", "Saskatchewan", "Alberta")
HOUSING, TRADE, FISCAL, EXPENDITURE = 34100135, 12100088, 36100450, 36100222
TABLES = (HOUSING, TRADE, FISCAL, EXPENDITURE)


def quarters(first, last):
    return tuple(f"{year}-{month:02d}-01"
                 for year in range(first, last + 1) for month in (1, 4, 7, 10)
                 if (year, month) <= (2019, 7))


def years(first, last):
    return tuple(f"{year}-01-01" for year in range(first, last + 1))


@dataclass(frozen=True)
class Series:
    key: tuple
    table: int
    members: tuple
    labels: tuple
    intervals: tuple
    frequency: int
    unit: int
    scale: int

    @property
    def coord(self):
        return coordinate(self.members)


def specifications():
    for i, place in enumerate(("Canada", *PROVINCES), 1):
        geo = 1 if i == 1 else i + (1 if i <= 7 else 2)
        for member, signal, label in (
                (1, "starts", "Housing starts"), (2, "stock", "Housing under construction"),
                (3, "completions", "Housing completions")):
            yield Series((signal, place), HOUSING, (geo, member, 1, 1),
                         (place, label, "Total units", "Unadjusted"),
                         (quarters(1997, 2013), quarters(2014, 2019)), 9, 300, 0)
    for i, place in enumerate(PROVINCES, 2):
        yield Series(("grants", place), FISCAL, (i, 3, 56),
                     (place, "Provincial and territorial general governments", "From federal general government"),
                     (years(2010, 2013),), 12, 81, 6)
        for signal, price, estimate, label in (
                ("gdp", 2, 38, "Gross domestic product at market prices"),
                ("business", 1, 13, "Non-residential structures, machinery and equipment"),
                ("residential", 1, 12, "Residential structures")):
            yield Series((signal, place), EXPENDITURE, (i, price, estimate),
                         (place, "Current prices" if price == 2 else "Chained (2017) dollars", label),
                         (years(2010, 2013),) if signal == "gdp" else (years(2014, 2018),), 12, 81, 6)
        if place in PRODUCERS:
            yield Series(("export", place), TRADE, (i, 20, 10),
                         (place, "International exports", "Mineral fuels"),
                         (years(2010, 2013),), 12, 81, 6)
        for j, purchaser in enumerate(PROVINCES, 2):
            # From regional supplier to the region whose resource firms buy its goods.
            if purchaser in PRODUCERS and place != purchaser:
                yield Series(("supplier", purchaser, place), TRADE, (i, j + 2, 1),
                             (place, f"To {purchaser}", "Total products"),
                             (years(2010, 2013),), 12, 81, 6)


SPECS = tuple(specifications())


def _discovery():
    return {
        "cubes": (WDS + "getCubeMetadata", [{"productId": table} for table in TABLES]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": s.table, "coordinate": s.coord} for s in SPECS]),
    }


def _vectors(get):
    cubes, vectors = get("cubes"), get("vectors")
    if len(cubes) != len(TABLES) or len(vectors) != len(SPECS):
        raise ValueError("unexpected regional metadata count")
    keys = {}
    for spec in SPECS:
        cube = unique(cubes, lambda x: int(x["productId"]) == spec.table)
        labels = tuple(
            unique(dimension["member"], lambda m: m["memberId"] == member)["memberNameEn"]
            for dimension, member in zip(cube["dimension"], spec.members, strict=True)
        )
        row = unique(vectors, lambda x: (int(x["productId"]), x["coordinate"]) == (spec.table, spec.coord))
        if (labels, row["frequencyCode"], row["memberUomCode"], row["scalarFactorCode"]) != (
                spec.labels, spec.frequency, spec.unit, spec.scale):
            raise ValueError(f"changed series metadata for {spec.key}: {labels}, {row}")
        if (row["terminated"] != 0
                or tuple(part.strip() for part in row["SeriesTitleEn"].split(";")) != labels):
            raise ValueError(f"changed or discontinued regional vector {spec.key}")
        if row["vectorId"] in keys:
            raise ValueError(f"duplicate regional vector for {spec.key}")
        keys[row["vectorId"]] = spec
    return keys


def _groups(vectors):
    grouped = {}
    for vector, spec in vectors.items():
        for dates in spec.intervals:
            grouped.setdefault(dates, []).append(vector)
    for dates, group in grouped.items():
        for offset in range(0, len(group), 20):
            ids = group[offset:offset + 20]
            query = urlencode({"vectorIds": ",".join(map(str, ids)),
                               "startRefPeriod": dates[0], "endReferencePeriod": dates[-1]})
            name = f"observations-{dates[0]}-{dates[-1]}-{offset}"
            yield name, (WDS + "getDataFromVectorByReferencePeriodRange?" + query, None), ids, dates


def read_points(row, spec, dates):
    if (int(row["productId"]), row["coordinate"]) != (spec.table, spec.coord):
        raise ValueError(f"changed regional data identity for {spec.key}")
    levels = {}
    for point in row["vectorDataPoint"]:
        period = point["refPer"]
        if period not in dates or period in levels:
            raise ValueError(f"unexpected or duplicate regional period {period}")
        day = date.fromisoformat(period)
        raw_month = day.month + 2 if spec.frequency == 9 else day.month
        if (date.fromisoformat(point["refPerRaw"]) != day.replace(month=raw_month)
                or point["refPer2"] or point["refPerRaw2"]):
            raise ValueError(f"inconsistent raw period for {spec.key} in {period}")
        fields = ("frequencyCode", "scalarFactorCode", "symbolCode", "securityLevelCode")
        value = point["value"]
        if (tuple(point[name] for name in fields) != (spec.frequency, spec.scale, 0, 0)
                or point["statusCode"] not in (0, 3, 4, 5, 6, 7)
                or type(value) not in (int, float, Decimal) or not isfinite(value) or value < 0
                or spec.table == HOUSING and value != int(value)):
            raise ValueError(f"unusable regional observation for {spec.key} in {period}")
        end_month = raw_month if spec.frequency == 9 else 12
        end = day.replace(month=end_month, day=monthrange(day.year, end_month)[1])
        if datetime.fromisoformat(point["releaseTime"]).date() < end:
            raise ValueError(f"inconsistent release for {spec.key} in {period}")
        levels[period] = int(value) if spec.table == HOUSING else float(value)
    if set(levels) != set(dates):
        raise ValueError(f"missing observations for {spec.key}")
    return levels


def _panel(get, vectors):
    out = {s.key: {} for s in SPECS}
    for name, _, ids, dates in _groups(vectors):
        rows = get(name)
        if len(rows) != len(ids):
            raise ValueError("unexpected count of regional observation series")
        for vector in ids:
            row = unique(rows, lambda x: x["vectorId"] == vector)
            spec = vectors[vector]
            out[spec.key].update(read_points(row, spec, dates))
    return out


def load(folder: Path, *, capture=False):
    for_part = wds.capture if capture else partial(wds.replay, require_timezone=True)
    metadata = folder / "metadata"
    discover = wds.capture if capture and not metadata.exists() else partial(wds.replay, require_timezone=True)
    vectors = discover(metadata, _discovery(), _vectors)
    requests = {name: request for name, request, _, _ in _groups(vectors)}
    return for_part(folder / "panel", requests, partial(_panel, vectors=vectors))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--capture", action="store_true")
    arguments = parser.parse_args()
    data = load(**vars(arguments))
    print(json.dumps({"series": len(data), "observations": sum(map(len, data.values()))}))
