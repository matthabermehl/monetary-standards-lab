"""Capture and replay revised Canadian business-sector productivity, hours and jobs."""
import argparse
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique

from . import wds


TABLE = 36100206
TITLE = "Indexes of business sector labour productivity, unit labour cost and related measures, seasonally adjusted"
SERIES = {
    "productivity": (1, 1409153, "Labour productivity"),
    "hours": (3, 1409155, "Hours worked"),
    "jobs": (5, 1409157, "Total number of jobs"),
}
DATES = tuple(f"{year}-{month:02d}-01" for year in range(1994, 2020)
              for month in (1, 4, 7, 10) if (year, month) <= (2019, 7))
VECTOR_IDS = ",".join(str(vector) for _, vector, _ in SERIES.values())
REQUESTS = {
    "cube": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord", [
        {"productId": TABLE, "coordinate": coordinate((1, 1, member))}
        for member, _, _ in SERIES.values()
    ]),
    "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTOR_IDS}"
               f"&startRefPeriod={DATES[0]}&endReferencePeriod={DATES[-1]}", None),
}


def _validate_metadata(cubes, vectors):
    if len(cubes) != 1 or len(vectors) != len(SERIES) or cubes[0]["cubeTitleEn"] != TITLE:
        raise ValueError("unexpected productivity table or series metadata")
    for key, (member, vector, label) in SERIES.items():
        resolve_wds((key, TABLE, vector, (1, 1, member), ("Canada", "Business sector", label),
                     9, 0, 373, "index, 2017=100"), cubes, vectors)
        series = unique(vectors, lambda row: row["vectorId"] == vector)
        if series["decimals"] != 3:
            raise ValueError(f"unexpected precision for {key}")


def _quarter(period):
    return f"{period.year}Q{(period.month - 1) // 3 + 1}"


def _index_levels(objects):
    if len(objects) != len(SERIES):
        raise ValueError("unexpected number of productivity series returned")
    levels = {}
    for key, (member, vector, _) in SERIES.items():
        obj = unique(objects, lambda row: row["vectorId"] == vector)
        if (obj["productId"], obj["coordinate"]) != (TABLE, coordinate((1, 1, member))):
            raise ValueError(f"unexpected vector identity for {key}")
        result = {}
        for row in obj["vectorDataPoint"]:
            period = row["refPer"]
            if period not in DATES or period in result:
                raise ValueError(f"wrong or duplicate reference period for {key}")
            raw_period = date.fromisoformat(row["refPerRaw"])
            if _quarter(raw_period) != _quarter(date.fromisoformat(period)):
                raise ValueError(f"mismatched raw reference period for {key} at {period}")
            if (row["frequencyCode"], row["scalarFactorCode"], row["decimals"],
                    row["symbolCode"], row["securityLevelCode"], row["statusCode"]) != (9, 0, 3, 0, 0, 0):
                raise ValueError(f"unusable unit or status for {key} at {period}")
            value = row["value"]
            if (type(value) not in (Decimal, int) or not Decimal(value).is_finite()
                    or value <= 0 or Decimal(value) != Decimal(value).quantize(Decimal(".001"))):
                raise ValueError(f"invalid index level for {key} at {period}")
            if datetime.fromisoformat(row["releaseTime"]).date() < raw_period:
                raise ValueError(f"release precedes the reference period for {key} at {period}")
            result[period] = float(value)
        if len(result) != len(DATES):
            raise ValueError(f"incomplete historical slice for {key}")
        levels[key] = {_quarter(date.fromisoformat(period)): result[period] for period in DATES}
    return levels


def _read(get):
    _validate_metadata(get("cube"), get("vectors"))
    return _index_levels(get("levels"))


def capture(folder: Path):
    """Request metadata, then download only the fixed pre-2019Q4 data slice."""
    wds.capture(folder, REQUESTS, _read, allow_existing=True)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Verify a saved capture and return positive index levels keyed by YYYYQn."""
    return wds.replay(folder, REQUESTS, _read)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--check", action="store_true", help="replay an existing capture offline")
    args = parser.parse_args()
    if not args.check:
        capture(args.folder)
    levels = load(args.folder)
    print(json.dumps({
        "table": "36-10-0206-01",
        "revision_basis": "currently published history",
        "first_quarter": _quarter(date.fromisoformat(DATES[0])),
        "last_quarter": _quarter(date.fromisoformat(DATES[-1])),
        "observations": {key: len(values) for key, values in levels.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
