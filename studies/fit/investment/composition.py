"""Capture and compare provincial and asset changes in non-residential investment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations
from studies.fit.labour import capital, wds


TABLE = capital.TABLE
UNIT = capital.UNIT
PERIODS = tuple(f"{year}-01-01" for year in range(2014, 2017))
GEOGRAPHIES = (
    ("newfoundland_labrador", 2, "Newfoundland and Labrador", 91658780),
    ("prince_edward_island", 3, "Prince Edward Island", 91659236),
    ("nova_scotia", 4, "Nova Scotia", 91659692),
    ("new_brunswick", 5, "New Brunswick", 91660148),
    ("quebec", 6, "Quebec", 91660604),
    ("ontario", 7, "Ontario", 91661060),
    ("manitoba", 8, "Manitoba", 91661516),
    ("saskatchewan", 9, "Saskatchewan", 91661972),
    ("alberta", 10, "Alberta", 91662428),
    ("british_columbia", 11, "British Columbia", 91662884),
    ("yukon", 12, "Yukon", 91663340),
    ("northwest_territories", 14, "Northwest Territories", 91664252),
    ("nunavut", 15, "Nunavut", 91664708),
)
ASSETS = (
    ("nonresidential_buildings", 2, "Non-residential buildings", 91658325),
    ("engineering", 3, "Engineering construction", 91658326),
    ("machinery_equipment", 4, "Machinery and equipment", 91658327),
    ("intellectual_property", 16, "Intellectual property products", 91658339),
)
SERIES = {"canada": capital.SERIES["investment"]}
for key, geo, label, vector in GEOGRAPHIES:
    SERIES[key] = Spec(TABLE, (geo, 2, 1, 1, 1),
                       (label, *SERIES["canada"].labels[1:]), 12, 6, 81, vector)
for key, asset, label, vector in ASSETS:
    SERIES[key] = Spec(TABLE, (1, 2, 1, 1, asset),
                       (*SERIES["canada"].labels[:-1], label), 12, 6, 81, vector)

PARTITIONS = {"geographies": tuple(key for key, *_ in GEOGRAPHIES),
              "assets": tuple(key for key, *_ in ASSETS)}
VECTORS = ",".join(str(spec.vector) for spec in SERIES.values())
REQUESTS = {
    "cube": capital.REQUESTS["cube"],
    "vectors": (
        WDS + "getSeriesInfoFromCubePidCoord",
        [{"productId": TABLE, "coordinate": coordinate(spec.members)} for spec in SERIES.values()],
    ),
    "levels": (
        WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTORS}"
        f"&startRefPeriod={PERIODS[0]}&endReferencePeriod={PERIODS[-1]}",
        None,
    ),
}


def _read(get):
    cubes, vectors = get("cube"), get("vectors")
    if len(cubes) != 1 or len(vectors) != len(SERIES):
        raise ValueError("unexpected number of investment metadata entries")
    series = {
        key: resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels,
                          spec.frequency, spec.scale, spec.uom, UNIT), cubes, vectors)
        for key, spec in SERIES.items()
    }
    levels = get("levels")
    if len(levels) != len(SERIES):
        raise ValueError("unexpected number of investment vectors")
    panel = {}
    for key, spec in SERIES.items():
        record = unique(levels, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError(f"unexpected series identity for {key}")
        values = observations(spec, record["vectorDataPoint"], PERIODS)
        panel[key] = {period[:4]: float(values[period]) for period in PERIODS}
    for period in PERIODS:
        year = period[:4]
        if not panel["canada"][year] > 0:
            raise ValueError(f"nonpositive national investment level for {year}")
        members = PARTITIONS["assets"]
        residual = panel["canada"][year] - sum(panel[key][year] for key in members)
        # National assets sum at constant prices, within independent rounding.
        if abs(residual) > (len(members) + 1) / 2:
            raise ValueError(f"assets do not reconcile to national investment for {year}")
    revision_times = sorted({observation["releaseTime"] for obj in levels
                             for observation in obj["vectorDataPoint"]})
    return panel, series, revision_times


def capture(folder: Path) -> None:
    """Fetch only the dated reference slice after validating its metadata."""
    def receipt(requests, result):
        _, series, revision_times = result
        return {
            "data_class": "revised historical levels",
            "licence": capital.LICENCE,
            "series": series,
            "reference_periods": [PERIODS[0], PERIODS[-1]],
            "observation_revision_times": revision_times,
            "requests": requests,
        }

    wds.capture(folder, REQUESTS, _read, receipt=receipt)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Replay investment in millions of constant 2017 CAD by series and year."""
    wds.outside_repository(folder)
    panel, _, _ = wds.replay(folder, REQUESTS, _read, request_key="requests", require_timezone=True)
    return panel


def contributions(levels, start, end):
    """Report change in each partition and the unallocated national residual."""
    total = levels["canada"][end] - levels["canada"][start]
    partitions = {
        name: {key: levels[key][end] - levels[key][start] for key in members}
        for name, members in PARTITIONS.items()
    }
    residuals = {name: total - sum(changes.values()) for name, changes in partitions.items()}
    return dict(total=total, residuals=residuals, **partitions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="private capture directory")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    levels = load(args.folder)
    report = {
        "unit": UNIT,
        "levels_sha256": sha256((args.folder / "levels.json").read_bytes()).hexdigest(),
        "national_levels": levels["canada"],
        "national_less_provinces_and_territories": {
            year: national - sum(levels[key][year] for key in PARTITIONS["geographies"])
            for year, national in levels["canada"].items()
        },
        "changes": {f"{a}:{b}": contributions(levels, a, b)
                    for a, b in (("2014", "2015"), ("2015", "2016"), ("2014", "2016"))},
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
