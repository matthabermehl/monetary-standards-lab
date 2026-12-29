"""Capture and replay Canada's 1995–2018 non-residential capital series."""
import argparse
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations

from . import wds


TABLE = 36100098
PERIODS = tuple(f"{year}-01-01" for year in range(1995, 2019))
UNIT = "millions of constant 2017 CAD"
LICENCE = "https://www.statcan.gc.ca/en/terms-conditions/open-licence"
SERIES = {
    key: Spec(TABLE, (1, 2, 1, item, 1),
              ("Canada", "2017 constant prices", "Total all industries", label,
               "Total non-residential"), 12, 6, 81, vector)
    for key, item, label, vector in (
        ("stock", 8, "Geometric end-year net stock", 91658457),
        ("investment", 1, "Investment", 91658324),
    )
}
VECTORS = ",".join(str(spec.vector) for spec in SERIES.values())
REQUESTS = {
    "cube": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                [{"productId": TABLE, "coordinate": coordinate(spec.members)}
                 for spec in SERIES.values()]),
    "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTORS}"
               f"&startRefPeriod={PERIODS[0]}&endReferencePeriod={PERIODS[-1]}", None),
}


def _resolve(cubes, vectors):
    if len(cubes) != 1 or len(vectors) != len(SERIES):
        raise ValueError("unexpected number of capital metadata entries")
    return {
        name: resolve_wds((name, spec.table, spec.vector, spec.members, spec.labels,
                           spec.frequency, spec.scale, spec.uom, UNIT), cubes, vectors)
        for name, spec in SERIES.items()
    }


def _levels(objects):
    if len(objects) != len(SERIES):
        raise ValueError("unexpected number of capital series")
    result = {}
    for name, spec in SERIES.items():
        record = unique(objects, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError(f"unexpected series identity for {name}")
        levels = observations(spec, record["vectorDataPoint"], PERIODS)
        if any(level <= 0 for level in levels.values()):
            raise ValueError(f"nonpositive capital level for {name}")
        result[name] = {period[:4]: float(levels[period]) for period in PERIODS}
    return result


def _read(get):
    series = _resolve(get("cube"), get("vectors"))
    levels = get("levels")
    result = _levels(levels)
    revision_times = sorted({row["releaseTime"] for obj in levels for row in obj["vectorDataPoint"]})
    return result, series, revision_times


def _receipt(requests, result):
    _, series, revision_times = result
    return {
        "data_class": "revised historical levels",
        "licence": LICENCE,
        "series": series,
        "reference_periods": [PERIODS[0], PERIODS[-1]],
        "observation_revision_times": revision_times,
        "requests": requests,
    }


def capture(folder: Path) -> None:
    """Acquire and validate one fixed historical slice before saving it privately."""
    if folder.exists():
        raise FileExistsError(f"capture directory already exists: {folder}")
    wds.capture(folder, REQUESTS, _read, receipt=_receipt)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Replay positive annual levels by year in millions of constant 2017 CAD."""
    wds.outside_repository(folder)
    result, _, _ = wds.replay(folder, REQUESTS, _read, request_key="requests")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="private capture directory")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    panel = load(args.folder)
    print(json.dumps({"unit": UNIT, "reference_periods": [PERIODS[0], PERIODS[-1]],
                      "observations": {name: len(series) for name, series in panel.items()}}))


if __name__ == "__main__":
    main()
