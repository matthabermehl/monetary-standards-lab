"""Track installed capital by buyer and fit quarterly wear from Canadian training data."""
from argparse import ArgumentParser
import json
from math import isfinite
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, observations
from studies.fit.formation.assets import COMPONENTS
from studies.fit.growing.model import WEAR
from studies.fit.labour import wds
from studies.fit.network.allocation import split


RATE_SCALE = 1_000_000
NEUTRAL_RATES = (round(WEAR * RATE_SCALE),) * len(COMPONENTS)
_BUSINESS_ASSETS = tuple(COMPONENTS.index(name) for name in ("business_structures_equipment", "business_ip"))


def _opening_weights(weights):
    if len(weights) != len(COMPONENTS) or any(
            type(value) not in (int, float) or not isfinite(value) or value <= 0 for value in weights):
        raise ValueError("expected positive opening weights for the five capital categories")
    total = sum(weights)
    result = tuple(round(value / total * 1_000_000) for value in weights)
    if not all(result):
        raise ValueError("an opening category rounds to zero weight")
    return result


def opening(totals, weights):
    """Use the common opening composition and preserve each buyer's imposed total."""
    allocation = _opening_weights(weights)
    return tuple(split(total, allocation) for total in totals)


def installations(delivered_by_buyer, weights, intentions=None):
    """Use delivered lots and, when present, the buyer's current asset intentions."""
    if intentions is None:
        return opening(delivered_by_buyer, weights)
    if any(len(row) != len(COMPONENTS) or not any(row) for row in intentions.weights):
        raise ValueError("expected intentions for the five capital categories")
    return tuple(split(delivered, requested) for delivered, requested in
                 zip(delivered_by_buyer, intentions.weights, strict=True))


def _validate_stocks(row):
    if len(row) != len(COMPONENTS) or any(type(value) is not int or value < 0 for value in row):
        raise ValueError("expected five nonnegative integer stocks by buyer")


def _round_ratio(numerator, denominator):
    whole, remainder = divmod(numerator, denominator)
    twice = 2 * remainder
    return whole + (twice > denominator or (twice == denominator and whole % 2 != 0))


def _wear(row, rates):
    _validate_stocks(row)
    quotas = tuple(stock * rate for stock, rate in zip(row, rates))
    wear, remainders = map(list, zip(*(divmod(quota, RATE_SCALE) for quota in quotas)))
    excess = _round_ratio(sum(quotas), RATE_SCALE) - sum(wear)
    if excess:
        priority = sorted(range(len(row)), key=remainders.__getitem__, reverse=True)
        for index in priority[:excess]:
            wear[index] += 1
    return tuple(wear)


def depreciation(stocks, *, rates):
    """Round each buyer's total expected wear once and apportion to categories."""
    if len(rates) != len(COMPONENTS) or any(
            type(rate) is not int or not 0 <= rate <= RATE_SCALE for rate in rates):
        raise ValueError("expected five quarterly rates in integer millionths")
    return tuple(_wear(row, rates) for row in stocks)


def close(stocks, wear, installed):
    """Post depreciation to opening stock before counting completed installations."""
    result = []
    for prior, lost, paid in zip(stocks, wear, installed, strict=True):
        for values in (prior, lost, paid):
            _validate_stocks(values)
        if any(discarded > capital for capital, discarded in zip(prior, lost)):
            raise ValueError("wear exceeds opening capital in this buyer and category")
        result.append(tuple(capital - discarded + added for capital, discarded, added in
                            zip(prior, lost, paid)))
    return tuple(result)


def buyer_totals(matrix):
    return tuple(map(sum, matrix))


def asset_totals(matrix):
    return tuple(map(sum, zip(*matrix, strict=True))) if matrix else (0,) * len(COMPONENTS)


def productive_by_buyer(stocks):
    """Report business structures, equipment and IP, excluding other sectors' stocks."""
    equipment, ip = _BUSINESS_ASSETS
    return tuple(row[equipment] + row[ip] for row in stocks)


_TABLE = 34100163
_DATES = tuple(f"{year}-{month:02d}-01" for year in range(2009, 2014) for month in (1, 4, 7, 10))
_FLOWS = ("Investment", "Geometric depreciation", "Geometric end-year net stock")
_GROUPS = (
    (2, 7, "Business sector", "Total residential construction", (103844291, 103844298, 103844305)),
    (2, 2, "Business sector", "Total non-residential", (103844286, 103844293, 103844300)),
    (2, 6, "Business sector", "Intellectual property products", (103844290, 103844297, 103844304)),
    (3, 1, "Government sector", "Total assets", (103844306, 103844313, 103844320)),
    (4, 1, "Non-profit institutions serving households sector", "Total assets",
     (103844327, 103844334, 103844341)),
)
_SPECS = tuple(tuple(Spec(_TABLE, (1, 2, sector, flow, asset),
                          ("Canada", "2017 constant prices", sector_name, label, asset_name),
                          vector=vector)
                     for flow, (label, vector) in enumerate(zip(_FLOWS, vectors), 1))
               for sector, asset, sector_name, asset_name, vectors in _GROUPS)


def _requests():
    specs = tuple(spec for group in _SPECS for spec in group)
    ids = ",".join(str(spec.vector) for spec in specs)
    return {
        "cube": (WDS + "getCubeMetadata", [{"productId": _TABLE}]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": _TABLE, "coordinate": coordinate(spec.members)} for spec in specs]),
        "training": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={ids}"
                     f"&startRefPeriod={_DATES[0]}&endReferencePeriod={_DATES[-1]}", None),
    }


def _estimate(investment, depreciation, stock):
    if min(stock) <= 0 or min(investment) < 0 or min(depreciation) <= 0:
        raise ValueError("nonpositive capital stock or depreciation, or negative investment")
    for old, new, added, lost in zip(stock[:-1], stock[1:], investment[1:], depreciation[1:], strict=True):
        if lost > old or abs(new - old - added + lost) > max(3, (added + lost) // 20):
            raise ValueError("incompatible stock and flow series or quarterly scale")
    # Ratio of sums across the fixed training span, with midpoint investment exposure.
    numerator = 2 * sum(depreciation[1:])
    exposure = 2 * sum(stock[:-1]) + sum(investment[1:])
    return _round_ratio(numerator * RATE_SCALE, exposure)


def _groups(get):
    cubes, vectors, levels = get("cube"), get("vectors"), get("training")
    if len(cubes) != 1 or len(vectors) != 15 or len(levels) != 15:
        raise ValueError("unexpected capital stock series count")

    def dated(spec):
        resolve_wds((spec.labels[-1], _TABLE, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, "million CAD in 2017 constant prices"),
                    cubes, vectors)
        record = unique(levels, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (_TABLE, coordinate(spec.members)):
            raise ValueError("capital observations have the wrong series identity")
        observed = observations(spec, record["vectorDataPoint"], _DATES)
        return tuple(int(observed[date]) for date in _DATES)

    residential, nonresidential, ip, government, npish = (
        tuple(dated(spec) for spec in group) for group in _SPECS)
    # These are additive constant-price measures within the same institutional sector.
    structures_equipment = tuple(tuple(a - b for a, b in zip(total, intellectual, strict=True))
                                 for total, intellectual in zip(nonresidential, ip, strict=True))
    return residential, structures_equipment, ip, government, npish


def _read(get):
    return tuple(_estimate(*group) for group in _groups(get))


def stock_comparison(first, last):
    """Cumulative real growth and composition over the common stock calendar."""
    values = {}
    for name, initial, final in zip(COMPONENTS, first, last, strict=True):
        values[f"stock_{name}_growth_2009_2013"] = 100 * (final / initial - 1) if initial else None
        values[f"stock_{name}_share_2013"] = 100 * final / sum(last) if sum(last) else None
    return values


def observed(folder):
    wds.outside_repository(folder)
    groups = wds.replay(folder, _requests(), _groups, require_timezone=True)
    return stock_comparison(tuple(group[2][0] for group in groups),
                            tuple(group[2][-1] for group in groups))


def load(folder: Path):
    """Replay the public training-period capture and return rates in integer millionths."""
    wds.outside_repository(folder)
    return wds.replay(folder, _requests(), _read, require_timezone=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="external capture folder")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.offline:
        wds.capture(args.folder, _requests(), _read)
    print(json.dumps(load(args.folder)))


if __name__ == "__main__":
    main()
