"""Capture the revised historical Statistics Canada Labour Force Survey inputs."""
import argparse
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations

from . import wds


TABLE = 14100287
PERIODS = tuple(f"{1996 + index // 12}-{index % 12 + 1:02d}-01" for index in range(285))
SERIES = {
    key: Spec(TABLE, (1, member, 1, 1, 1, 1),
              ("Canada", label, "Total - Gender", "15 years and over", "Estimate", "Seasonally adjusted"),
              6, scale, unit, vector)
    for key, member, label, scale, unit, vector in (
        ("population", 1, "Population", 3, 428, 2062809),
        ("participation", 8, "Participation rate", 0, 239, 2062816),
        ("employment", 3, "Employment", 3, 428, 2062811),
    )
}
VECTOR_IDS = ",".join(str(spec.vector) for spec in SERIES.values())
REQUESTS = {
    "cube": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord", [
        {"productId": TABLE, "coordinate": coordinate(spec.members)} for spec in SERIES.values()
    ]),
    "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTOR_IDS}"
               f"&startRefPeriod={PERIODS[0]}&endReferencePeriod={PERIODS[-1]}", None),
}


def _metadata(cubes, vectors):
    if len(cubes) != 1 or len(vectors) != len(SERIES):
        raise ValueError("unexpected number of publisher metadata entries")
    for key, spec in SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, ""), cubes, vectors)


def _quarterly(objects):
    if len(objects) != len(SERIES):
        raise ValueError("unexpected number of Labour Force Survey series")
    levels = {}
    for key, spec in SERIES.items():
        item = unique(objects, lambda row: row["vectorId"] == spec.vector)
        if (item["productId"], item["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError("unexpected Labour Force Survey series")
        levels[key] = observations(spec, item["vectorDataPoint"], PERIODS)

    for month in PERIODS:
        if not (0 < levels["employment"][month] <= levels["population"][month]
                and 0 < levels["participation"][month] <= 100):
            raise ValueError(f"invalid Labour Force Survey values for {month}")

    return {
        key: {
            f"{stamp[:4]}Q{(int(stamp[5:7]) - 1) // 3 + 1}":
            float(sum(values[m] for m in PERIODS[index:index + 3]) / 3)
            for index, stamp in enumerate(PERIODS) if index % 3 == 0
        } for key, values in levels.items()
    }


def _read(get):
    _metadata(get("cube"), get("vectors"))
    return _quarterly(get("levels"))


def capture(folder: Path):
    """Retrieve only the fixed historical window and keep publisher bytes outside Git."""
    return wds.capture(folder, REQUESTS, _read, allow_existing=True)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Read quarterly means, keeping persons in thousands and participation in percent."""
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--replay", action="store_true", help="verify an existing capture offline")
    args = parser.parse_args()
    result = load(args.folder) if args.replay else capture(args.folder)
    periods = tuple(result["population"])
    print(json.dumps({"quarters": len(periods), "first": periods[0], "last": periods[-1],
                      "vectors": {key: spec.vector for key, spec in SERIES.items()}}, indent=2))


if __name__ == "__main__":
    main()
