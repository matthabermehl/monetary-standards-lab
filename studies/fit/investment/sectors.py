"""Capture and replay Canadian fixed-price investment by industry."""
import argparse
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations
from studies.fit.labour import wds


TABLE = 36100096
PERIODS = tuple(f"{year}-01-01" for year in range(1995, 2019))
UNIT = "millions of constant 2017 CAD"
SERIES = {
    key: Spec(TABLE, (1, 2, member, 1, 1),
              ("Canada", "2017 constant prices", label, "Investment",
               "Total non-residential"), 12, 6, 81, vector)
    for key, member, label, vector in (
        ("total", 1, "Total all industries", 90970612),
        ("mining_group", 8, "Mining, quarrying and oil and gas extraction", 90970892),
        ("conventional", 9, "Conventional oil and gas extraction", 90970932),
        ("nonconventional", 10, "Non-conventional oil extraction", 90970972),
        ("mining", 11, "Mining and quarrying (except oil and gas)", 90971012),
        ("support", 12, "Support activities for mining and oil and gas extraction", 90971052),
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


def _read(get):
    cubes, vectors = get("cube"), get("vectors")
    if len(cubes) != 1 or len(vectors) != len(SERIES):
        raise ValueError("unexpected investment metadata count")
    for name, spec in SERIES.items():
        resolve_wds((name, spec.table, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, UNIT), cubes, vectors)

    objects = get("levels")
    if len(objects) != len(SERIES):
        raise ValueError("unexpected investment series count")
    panel = {}
    for name, spec in SERIES.items():
        record = unique(objects, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (TABLE, coordinate(spec.members)):
            raise ValueError(f"unexpected investment series identity for {name}")
        levels = observations(spec, record["vectorDataPoint"], PERIODS)
        panel[name] = {period[:4]: float(levels[period]) for period in PERIODS}

    panel["extraction"], panel["other"] = {}, {}
    for year, total in panel["total"].items():
        extraction = panel["conventional"][year] + panel["nonconventional"][year]
        mining_group = panel["mining_group"][year]
        combined = extraction + panel["mining"][year] + panel["support"][year]
        # A parent plus four independently rounded whole-million children can
        # differ by at most two whole millions.
        if abs(combined - mining_group) > 2 or not 0 < extraction <= mining_group < total:
            raise ValueError(f"investment components fail to reconcile in {year}")
        panel["extraction"][year] = extraction
        panel["other"][year] = total - extraction
    return panel


def capture(folder: Path) -> None:
    """Acquire the six bounded series and save the verified raw responses."""
    wds.capture(folder, REQUESTS, _read)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Read annual investment flows in millions of 2017 constant CAD."""
    wds.outside_repository(folder)
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="external capture directory")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    panel = load(args.folder)
    print(json.dumps({"unit": UNIT, "reference_periods": [PERIODS[0], PERIODS[-1]],
                      "observations": {name: len(series) for name, series in panel.items()}}))


if __name__ == "__main__":
    main()
