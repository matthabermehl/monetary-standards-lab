"""Capture and replay the revised Canadian annual business-sector indices."""
import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique

from . import wds


TABLE = 36100208
YEARS = range(1994, 2019)
PERIODS = {f"{year}-01-01" for year in YEARS}
SERIES = {
    "mfp": (1, "Multifactor productivity", 41712881),
    "labour_input": (5, "Labour input", 41712949),
    "capital_services": (11, "Capital input", 41713051),
}
VECTOR_IDS = ",".join(str(vector) for _, _, vector in SERIES.values())
REQUESTS = {
    "cube": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord", [
        {"productId": TABLE, "coordinate": coordinate((1, member, 1))}
        for member, _, _ in SERIES.values()
    ]),
    "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTOR_IDS}"
               f"&startRefPeriod={YEARS.start}-01-01&endReferencePeriod={YEARS.stop - 1}-12-31", None),
}


def _annual_levels(points, latest_release):
    result = {}
    for point in points:
        period = point["refPer"]
        year = period[:4]
        if (year in result or period not in PERIODS or point["refPerRaw"] != period
                or point["refPer2"] or point["refPerRaw2"]):
            raise ValueError("duplicate, malformed or out-of-window MFP period")
        fields = ("frequencyCode", "scalarFactorCode", "decimals", "statusCode",
                  "symbolCode", "securityLevelCode")
        if tuple(point[field] for field in fields) != (12, 0, 3, 0, 0, 0):
            raise ValueError(f"unusable MFP status, scale or frequency for {period}")
        released = datetime.fromisoformat(point["releaseTime"])
        if released > latest_release or released.date() <= date(int(year), 12, 31):
            raise ValueError(f"invalid MFP release chronology for {period}")
        value = point["value"]
        if (type(value) not in (Decimal, int) or not Decimal(value).is_finite()
                or value <= 0 or Decimal(value) != Decimal(value).quantize(Decimal("0.001"))):
            raise ValueError(f"unusable index value for {period}")
        result[year] = float(value)
    if set(result) != {str(year) for year in YEARS}:
        raise ValueError("incomplete annual MFP slice")
    if result["2017"] != 100:
        raise ValueError("MFP table index base changed")
    return dict(sorted(result.items()))


def _levels(get):
    cubes = get("cube")
    vectors = get("vectors")
    if len(cubes) != 1 or len(vectors) != len(SERIES):
        raise ValueError("unexpected number of MFP metadata entries")
    for key, (member, label, vector) in SERIES.items():
        resolve_wds((key, TABLE, vector, (1, member, 1), ("Canada", label, "Business sector"),
                     12, 0, 373, "index (2017=100)"), cubes, vectors)
    latest_release = datetime.fromisoformat(cubes[0]["releaseTime"])

    rows = get("levels")
    if len(rows) != len(SERIES):
        raise ValueError("unexpected number of MFP data series")
    result = {}
    for key, (member, _, vector) in SERIES.items():
        row = unique(rows, lambda obj: obj["vectorId"] == vector)
        if (row["productId"], row["coordinate"]) != (TABLE, coordinate((1, member, 1))):
            raise ValueError(f"changed MFP series identity for {key}")
        result[key] = _annual_levels(row["vectorDataPoint"], latest_release)
    return result


def capture(folder: Path) -> None:
    """Acquire only the declared historical window into a new external cache."""
    wds.capture(folder, REQUESTS, _levels)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Replay previously captured annual index levels and verify their provenance."""
    return wds.replay(folder, REQUESTS, _levels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="new private cache folder")
    args = parser.parse_args()
    capture(args.folder)
    values = load(args.folder)
    print(f"Captured {len(values)} revised indices, each covering {YEARS.start}–{YEARS.stop - 1}.")


if __name__ == "__main__":
    main()
