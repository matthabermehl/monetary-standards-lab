"""Map pre-2014 Canadian investment by asset into a supplier allocation proxy."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations
from studies.fit.investment import industries, sectors
from studies.fit.labour import wds


TABLE = sectors.TABLE
UNIT = sectors.UNIT
PERIODS = tuple(f"{year}-01-01" for year in range(1997, 2014))
PURCHASERS = {
    "canada": industries.SERIES["total"],
    "conventional": sectors.SERIES["conventional"],
    "nonconventional": sectors.SERIES["nonconventional"],
    **{key: industries.SERIES[key] for key in ("construction", "manufacturing", "transportation")},
}
ASSETS = {
    1: "Total non-residential",
    2: "Non-residential buildings",
    3: "Engineering construction",
    4: "Machinery and equipment",
    5: "Intellectual property products",
}
SERIES = {
    (key, asset): Spec(TABLE, (*source.members[:-1], asset), (*source.labels[:-1], label),
                       source.frequency, source.scale, source.uom, source.vector + asset - 1)
    for key, source in PURCHASERS.items()
    for asset, label in ASSETS.items()
}
VECTORS = ",".join(str(spec.vector) for spec in SERIES.values())
REQUESTS = {
    "cube": sectors.REQUESTS["cube"],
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
    cubes = get("cube")
    cube = unique(cubes, lambda record: int(record["productId"]) == TABLE)
    assets = unique(cube["dimension"], lambda dim: dim["dimensionPositionId"] == 5)
    children = {member["memberId"] for member in assets["member"] if member.get("parentMemberId") == 1}
    if children != set(ASSETS) - {1}:
        raise ValueError("publisher investment asset partition changed")
    vectors = get("vectors")
    if len(vectors) != len(SERIES):
        raise ValueError("unexpected investment vector metadata count")
    for key, spec in SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, UNIT), cubes, vectors)

    levels = get("levels")
    if len(levels) != len(SERIES):
        raise ValueError("unexpected investment vector count")
    panel = {}
    for key, spec in SERIES.items():
        record = unique(levels, lambda row: row["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (TABLE, coordinate(spec.members)):
            raise ValueError(f"unexpected investment series identity for {key}")
        rows = record["vectorDataPoint"]
        if key == ("nonconventional", 2):
            # The source leaves these early building entries unpublished. The
            # asset reconciliation below bounds the resulting implicit amount.
            rows = [
                dict(row, value=0, statusCode=0)
                if ("1997-01-01" <= row["refPer"] <= "2008-01-01"
                    and row["value"] is None and row["statusCode"] == 1)
                else row
                for row in rows
            ]
        panel[key] = observations(spec, rows, PERIODS)

    named = ("extraction", "construction", "manufacturing", "transportation")
    totals = {purchaser: dict.fromkeys(ASSETS, 0) for purchaser in (*named, "other")}
    for period in PERIODS:
        year = {key: {asset: int(panel[key, asset][period]) for asset in ASSETS} for key in PURCHASERS}
        for key, assets in year.items():
            if abs(assets[1] - sum(assets[a] for a in ASSETS if a != 1)) > 2:
                # A total and four independent whole-million values can differ by at most two.
                raise ValueError(f"asset investment fails to reconcile for {key} in {period}")
        year["extraction"] = {a: year["conventional"][a] + year["nonconventional"][a] for a in ASSETS}
        year["other"] = {a: year["canada"][a] - sum(year[key][a] for key in named) for a in ASSETS}
        for key, pooled in totals.items():
            for asset in ASSETS:
                value = year[key][asset]
                if value < 0:
                    raise ValueError(f"negative remaining investment for {key} in {period}")
                pooled[asset] += value

    rows = {}
    for purchaser, assets in totals.items():
        construction = assets[2] + assets[3]
        manufacturing = assets[4]
        # Keep the published total and allocate its small rounding residual to other.
        other = assets[1] - construction - manufacturing
        if assets[1] <= 0 or other < 0:
            raise ValueError(f"nonpositive total or negative other allocation for {purchaser}")
        rows[purchaser] = dict(extraction=0, construction=construction, manufacturing=manufacturing,
                               transportation=0, other=other)
    return rows


def capture(folder: Path) -> None:
    """Acquire only 1997–2013 reference periods and archive source responses."""
    wds.capture(folder, REQUESTS, _read)


def purchases(folder: Path) -> dict[str, dict[str, int]]:
    """Return pooled asset allocations in whole millions of constant 2017 CAD."""
    wds.outside_repository(folder)
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Return normalized purchaser rows and proxy supplier columns."""
    rows = purchases(folder)
    return {purchaser: {supplier: value / sum(row.values()) for supplier, value in row.items()}
            for purchaser, row in rows.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="external capture directory")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    print(json.dumps({
        "unit": UNIT,
        "reference_periods": [PERIODS[0], PERIODS[-1]],
        "levels_sha256": sha256((args.folder / "levels.json").read_bytes()).hexdigest(),
        "purchases": purchases(args.folder),
        "weights": load(args.folder),
    }, indent=2))


if __name__ == "__main__":
    main()
