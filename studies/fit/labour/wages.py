"""Capture and replay Statistics Canada's revised historical real hourly wage series."""
import argparse
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, WDS_SERIES, coordinate, resolve_wds, unique

from . import wds


MONTHS = tuple(f"{year}-{month:02d}-01" for year in range(1997, 2020)
               for month in range(1, 10 if year == 2019 else 13))
SERIES = (
    ("wage", 14100063, 2132579, (1, 2, 1, 1, 1, 1),
     ("Canada", "Average hourly wage rate", "Both full- and part-time employees",
      "Total employees, all industries", "Total - Gender", "15 years and over"),
     6, 0, 75, "CAD per hour at current prices"),
    next(spec for spec in WDS_SERIES if spec[0] == "cpi"),
)
TITLES = (
    "Employee wages by industry, monthly, unadjusted for seasonality",
    "Consumer Price Index, monthly, not seasonally adjusted",
)
VECTORS = ",".join(str(spec[2]) for spec in SERIES)
REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [{"productId": spec[1]} for spec in SERIES]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord", [
        {"productId": spec[1], "coordinate": coordinate(spec[3])} for spec in SERIES
    ]),
    "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTORS}"
               f"&startRefPeriod={MONTHS[0]}&endReferencePeriod={MONTHS[-1]}", None),
}


def _monthly_values(obj, spec, places):
    _, pid, _, ids, _, frequency, scalar, _, _ = spec
    if (obj["productId"], obj["coordinate"]) != (pid, coordinate(ids)):
        raise ValueError("wrong wage or CPI coordinate")
    expected = set(MONTHS)
    result = {}
    for row in obj["vectorDataPoint"]:
        period = row["refPer"]
        if (period not in expected or row["refPerRaw"] != period or period in result
                or row.get("refPer2") or row.get("refPerRaw2")):
            raise ValueError("wrong, duplicate or out-of-window wage or CPI reference period")
        fields = ("frequencyCode", "scalarFactorCode", "statusCode", "symbolCode",
                  "securityLevelCode", "decimals")
        if tuple(row[key] for key in fields) != (frequency, scalar, 0, 0, 0, places):
            raise ValueError(f"unusable wage or CPI status, scale or precision in {period}")
        value = row["value"]
        if (type(value) not in (Decimal, int) or not Decimal(value).is_finite() or value <= 0
                or value != Decimal(value).quantize(Decimal(1).scaleb(-places))):
            raise ValueError(f"invalid wage or CPI value in {period}")
        if datetime.fromisoformat(row["releaseTime"]).date() < date.fromisoformat(period):
            raise ValueError(f"invalid wage or CPI release chronology in {period}")
        result[period] = Decimal(value)
    if result.keys() != expected:
        raise ValueError("incomplete wage or CPI historical slice")
    return result


def _panel(get):
    cubes = get("cubes")
    vectors = get("vectors")
    if len(cubes) != len(vectors) or len(cubes) != len(SERIES):
        raise ValueError("unexpected wage metadata entries")
    for spec, title in zip(SERIES, TITLES, strict=True):
        cube = unique(cubes, lambda row: int(row["productId"]) == spec[1])
        if cube["cubeTitleEn"] != title:
            raise ValueError("wage or CPI table title changed")
        resolve_wds(spec, cubes, vectors)
    levels = get("levels")
    if len(levels) != len(SERIES):
        raise ValueError("unexpected wage or CPI series")
    nominal, cpi = [
        _monthly_values(unique(levels, lambda row: row["vectorId"] == spec[2]), spec, places)
        for spec, places in zip(SERIES, (2, 1), strict=True)
    ]
    quarterly = {}
    for index in range(0, len(MONTHS), 3):
        months = MONTHS[index:index + 3]
        quarter = f"{months[0][:4]}Q{1 + (int(months[0][5:7]) - 1) // 3}"
        quarterly[quarter] = float(sum(100 * nominal[month] / cpi[month] for month in months) / 3)
    return {"real_wage": quarterly}


def capture(folder: Path) -> dict[str, dict[str, float]]:
    """Create a new private capture and return the verified panel."""
    return wds.capture(folder, REQUESTS, _panel)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Return CPI-deflated quarterly average hourly wages in 2002 purchasing power."""
    return wds.replay(folder, REQUESTS, _panel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--offline", action="store_true", help="validate and replay an existing cache")
    args = parser.parse_args()
    result = load(args.cache) if args.offline else capture(args.cache)
    series = result["real_wage"]
    print(json.dumps({"quarters": len(series), "first": min(series), "last": max(series)}))


if __name__ == "__main__":
    main()
