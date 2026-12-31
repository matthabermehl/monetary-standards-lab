"""Bounded opening observations for the Canadian rolling restart."""
import argparse
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from evidence.ingest.metadata import WDS, resolve_wds, unique
from studies.fit.fiscal.sources import Series, _check_release, expected_dates
from studies.fit.labour import wds
from studies.fit.labour.supply import quarter

# Two lags for the first available demand ratio. The last origin is 2019 Q2.
BOUNDS = ("2014-07-01", "2019-04-01")
SPECS = (
    Series("inventories", 36100580, (1, 7, 1, 9),
           ("Canada", "Non-financial corporations", "Market value", "Inventories"),
           62694242, 9, 6, 81, 1),
    Series("federal_cash", 36100580, (1, 29, 1, 17),
           ("Canada", "Federal general government", "Market value", "Canadian currency and deposits"),
           62695115, 9, 6, 81, 1),
    Series("regional_cash", 36100580, (1, 30, 1, 17),
           ("Canada", "Other levels of general government", "Market value", "Canadian currency and deposits"),
           62695285, 9, 6, 81, 1),
    Series("consumption", 36100104, (1, 2, 1, 2),
           ("Canada", "Current prices", "Seasonally adjusted at annual rates",
            "Household final consumption expenditure"),
           62305755, 9, 6, 81, 1, 4),
)
REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [{"productId": i} for i in sorted({s.pid for s in SPECS})]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                [{"productId": s.pid, "coordinate": s.coordinate} for s in SPECS]),
    "observations": (WDS + "getDataFromVectorByReferencePeriodRange?" + urlencode({
        "vectorIds": ",".join(str(s.vector) for s in SPECS),
        "startRefPeriod": BOUNDS[0], "endReferencePeriod": BOUNDS[1],
    }), None),
}


def parse_series(spec, rows):
    dates = expected_dates(BOUNDS, spec.frequency)
    result = {}
    seen = set()
    for row in rows:
        ref = date.fromisoformat(row["refPer"])
        if ref not in dates or ref in seen:
            raise ValueError(f"unexpected or duplicate reference period for {spec.name}: {ref}")
        seen.add(ref)
        _check_release(ref, spec.frequency, row["releaseTime"], spec.name)
        if (row["refPerRaw"] != ref.replace(month=ref.month+2).isoformat()
                or row["refPer2"] or row["refPerRaw2"]
                or (row["frequencyCode"], row["scalarFactorCode"], row["securityLevelCode"])
                != (spec.frequency, spec.scale, 0)
                or row["statusCode"] not in {0, 3, 4, 5, 6, 7}
                or type(row["value"]) not in {int, Decimal}):
            raise ValueError(f"invalid source cell for {spec.name}: {ref}")
        value = Decimal(row["value"])
        if not value.is_finite() or value <= 0:
            raise ValueError(f"nonpositive source cell for {spec.name}: {ref}")
        result[quarter((ref.year-1997)*4 + (ref.month-1)//3)] = value * 10**spec.scale / spec.divisor
    if seen != dates:
        raise ValueError(f"source coverage gap for {spec.name}")
    return result


def read(get):
    cubes, vectors, data = (get(name) for name in REQUESTS)
    if len(cubes) != 2 or len(vectors) != len(SPECS) or len(data) != len(SPECS):
        raise ValueError("unexpected source coverage")
    output = {}
    for spec in SPECS:
        prefix = (spec.name, spec.pid, spec.vector, spec.ids, spec.labels,
                  spec.frequency, spec.scale, spec.uom, "")
        resolve_wds(prefix, cubes, vectors)
        info = unique(vectors, lambda row: row["vectorId"] == spec.vector)
        if info["terminated"] or tuple(info["SeriesTitleEn"].split(";")) != spec.labels:
            raise ValueError(f"changed source for {spec.name}")
        record = unique(data, lambda row: row["vectorId"] == spec.vector)
        if int(record["productId"]) != spec.pid or record["coordinate"] != spec.coordinate:
            raise ValueError(f"changed response identity for {spec.name}")
        output[spec.name] = parse_series(spec, record["vectorDataPoint"])
    return output


def load(cache):
    wds.outside_repository(cache)
    return wds.replay(cache, REQUESTS, read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    panel = wds.capture(args.cache, REQUESTS, read) if args.capture else load(args.cache)
    for key, values in panel.items():
        print(f"{key}: {len(values)} quarters, {min(values)} to {max(values)}")


if __name__ == "__main__":
    main()
