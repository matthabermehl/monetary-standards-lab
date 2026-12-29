"""Capture non-residential investment in Canada's top-level industries, 2014–16."""
import argparse
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations
from studies.fit.labour import wds
from .sectors import TABLE, UNIT


PERIODS = ("2014-01-01", "2015-01-01", "2016-01-01")
SERIES = {
    key: Spec(TABLE, (1, 2, member, 1, 1),
              ("Canada", "2017 constant prices", label, "Investment",
               "Total non-residential"), 12, 6, 81, vector)
    for key, member, label, vector in (
        ("total", 1, "Total all industries", 90970612),
        ("agriculture", 2, "Agriculture, forestry, fishing and hunting", 90970652),
        ("mining_group", 8, "Mining, quarrying and oil and gas extraction", 90970892),
        ("utilities", 13, "Utilities", 90971092),
        ("construction", 14, "Construction", 90971132),
        ("manufacturing", 15, "Manufacturing", 90971172),
        ("wholesale", 35, "Wholesale trade", 90971972),
        ("retail", 36, "Retail trade", 90972012),
        ("transportation", 37, "Transportation and warehousing", 90972052),
        ("information", 38, "Information and cultural industries", 90972092),
        ("finance_real_estate", 39, "Finance, insurance, real estate, rental and leasing", 90972132),
        ("professional", 43, "Professional, scientific and technical services", 90972292),
        ("administrative", 44, "Administrative and support, waste management and remediation services",
         90972332),
        ("education", 45, "Educational services", 90972372),
        ("health", 46, "Health care and social assistance", 90972412),
        ("arts", 47, "Arts, entertainment and recreation", 90972452),
        ("accommodation", 48, "Accommodation and food services", 90972492),
        ("other_services", 49, "Other services (except public administration)", 90972532),
        ("nonprofit", 50, "Non-profit institutions serving households", 90972572),
        ("government", 56, "Government sector", 90972812),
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
    cubes = get("cube")
    cube = unique(cubes, lambda obj: int(obj["productId"]) == TABLE)
    industry = unique(cube["dimension"], lambda row: row["dimensionPositionId"] == 3)
    published = {member["memberId"] for member in industry["member"]
                 if member.get("parentMemberId") == 1}
    selected = {spec.members[2] for key, spec in SERIES.items() if key != "total"}
    if published != selected:
        raise ValueError("publisher industry partition changed")

    vectors = get("vectors")
    if len(vectors) != len(SERIES):
        raise ValueError("unexpected investment metadata count")
    for name, spec in SERIES.items():
        resolve_wds((name, spec.table, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, UNIT), cubes, vectors)

    objects = get("levels")
    if len(objects) != len(SERIES):
        raise ValueError("unexpected count of investment industry series")
    panel = {}
    for name, spec in SERIES.items():
        record = unique(objects, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (TABLE, coordinate(spec.members)):
            raise ValueError(f"unexpected investment series identity for {name}")
        levels = observations(spec, record["vectorDataPoint"], PERIODS)
        panel[name] = {period[:4]: float(levels[period]) for period in PERIODS}

    residual = {}
    for year, total in panel["total"].items():
        residual[year] = total - sum(values[year] for key, values in panel.items() if key != "total")
        # Each of the 19 components and the published total can be rounded by
        # half a million dollars. Keep the observed residual within that bound.
        if total <= 0 or abs(residual[year]) > len(SERIES) / 2:
            raise ValueError(f"investment industries fail to reconcile in {year}")
    panel["rounding_residual"] = residual
    return panel


def capture(folder: Path) -> None:
    """Acquire the three reference years and archive the original responses."""
    wds.capture(folder, REQUESTS, _read)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Read annual investment in millions of 2017 constant CAD."""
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
                      "industry_count": len(panel) - 2,
                      "rounding_residual": panel["rounding_residual"]}))


if __name__ == "__main__":
    main()
