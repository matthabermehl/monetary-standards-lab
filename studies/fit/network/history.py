"""Capture and replay Canadian non-residential investment for five industry groups."""
import argparse
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import observations
from studies.fit.investment import industries, sectors
from studies.fit.labour import wds


TABLE, UNIT, PERIODS = sectors.TABLE, sectors.UNIT, sectors.PERIODS
INDEPENDENT = ("construction", "manufacturing", "transportation")
EXTRACTION = ("conventional", "nonconventional")
SERIES = {
    "total": industries.SERIES["total"],
    "mining_group": industries.SERIES["mining_group"],
    **{key: industries.SERIES[key] for key in INDEPENDENT},
    **{key: sectors.SERIES[key] for key in EXTRACTION},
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
    cubes = get("cube")
    if len(cubes) != 1:
        raise ValueError("unexpected metadata count for investment table")
    industry = unique(cubes[0]["dimension"], lambda row: row["dimensionPositionId"] == 3)
    mining = SERIES["mining_group"].members[2]
    total = SERIES["total"].members[2]
    for key in ("mining_group", *INDEPENDENT, *EXTRACTION):
        member_id = SERIES[key].members[2]
        member = unique(industry["member"], lambda row: row["memberId"] == member_id)
        expected_parent = mining if key in EXTRACTION else total
        if member.get("parentMemberId") != expected_parent:
            raise ValueError(f"changed publisher industry hierarchy for {key}")

    vectors = get("vectors")
    if len(vectors) != len(SERIES):
        raise ValueError("unexpected count of investment vector metadata records")
    for key, spec in SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, UNIT), cubes, vectors)

    objects = get("levels")
    if len(objects) != len(SERIES):
        raise ValueError("unexpected count of investment level series")
    annual = {}
    for key, spec in SERIES.items():
        record = unique(objects, lambda row: row["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (TABLE, coordinate(spec.members)):
            raise ValueError(f"unexpected investment series identity for {key}")
        levels = observations(spec, record["vectorDataPoint"], PERIODS)
        if any(value <= 0 for value in levels.values()):
            raise ValueError(f"expected positive investment in {key}")
        annual[key] = levels

    panel = {key: {} for key in ("extraction", *INDEPENDENT, "other")}
    for period in PERIODS:
        year = period[:4]
        extraction = sum(annual[key][period] for key in EXTRACTION)
        mining_total = annual["mining_group"][period]
        all_industries = annual["total"][period]
        # Independent rounding of the parent and two children can add a
        # million to the sum of the two reported children.
        if extraction > mining_total + 1 or mining_total >= all_industries:
            raise ValueError(f"investment levels fail to reconcile with mining group in {year}")
        selected = {key: annual[key][period] for key in INDEPENDENT}
        other = all_industries - extraction - sum(selected.values())
        if other <= 0:
            raise ValueError(f"expected positive remainder after industry partition in {year}")
        for key, value in {"extraction": extraction, **selected, "other": other}.items():
            panel[key][year] = float(value)
    return panel


def capture(folder: Path) -> None:
    """Capture the seven bounded series and save the verified publisher responses."""
    wds.capture(folder, REQUESTS, _read)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Read five mutually exclusive groups in millions of 2017 Canadian dollars."""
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
                      "observations": {key: len(series) for key, series in panel.items()}}))


if __name__ == "__main__":
    main()
