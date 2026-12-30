"""Fit five asset demand responses from quarterly Canadian training data."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
import json
from math import exp, fsum, isclose, isfinite, log
from pathlib import Path
from statistics import fmean

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import ANNUAL, Spec, observations, periods
from studies.fit.continuity import assets as continuity
from studies.fit.growing.model import WAGE_SHARE
from studies.fit.labour import wds
from studies.fit.network.allocation import KEYS, split


COMPONENTS = continuity.COMPONENTS
TRAINING = tuple(periods(count=68))
OPENING = {name: continuity.OPENING_SERIES[name] for name in (*COMPONENTS, "broad")}
INCOME = 36100103
PROXIES = ("consumption", "real_gdp", "operating_surplus", "public_consumption", "wages")
DRIVERS = {
    "consumption": continuity._spec(1, 2, "Household final consumption expenditure", 62305724),
    "real_gdp": continuity._spec(1, 30, "Gross domestic product at market prices", 62305752),
    "nominal_gdp": continuity.OPENING_SERIES["gdp"],
    "public_consumption": continuity._spec(1, 9, "General governments final consumption expenditure", 62305731),
    "wages": Spec(INCOME, (1, 1, 2), ("Canada", ANNUAL, "Wages and salaries"), vector=62295550),
    "operating_surplus": Spec(INCOME, (1, 1, 5), ("Canada", ANNUAL, "Net operating surplus: corporations"),
                             vector=62295553),
}
TRAINING_SERIES = {name: continuity.DEVELOPMENT_SERIES[name] for name in COMPONENTS} | DRIVERS

# Elasticities of each industry's intentions to the five asset signals.
# The large and small firms in each industry share this treatment.
EXPOSURE = (
    (.5, 1.5, 1., .5, .5),   # Extraction
    (1.5, 1., .5, 1.5, .5),   # Construction
    (.5, 1.5, 1., .5, .5),    # Manufacturing
    (.5, 1.5, 1., 1., .5),    # Transportation
    (1., .5, 1.5, 1., 1.5),   # Other
)


def _requests():
    specs = TRAINING_SERIES | {f"opening_{name}": spec for name, spec in OPENING.items()}

    def range_request(series, first, last):
        vectors = ",".join(str(spec.vector) for spec in series.values())
        return (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={vectors}"
                f"&startRefPeriod={first}&endReferencePeriod={last}", None)

    return {
        "cubes": (WDS + "getCubeMetadata",
                  [{"productId": pid} for pid in sorted({spec.table for spec in specs.values()})]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": spec.table, "coordinate": coordinate(spec.members)}
                     for spec in specs.values()]),
        "opening": range_request(OPENING, TRAINING[0], TRAINING[0]),
        "training": range_request(TRAINING_SERIES, TRAINING[0], TRAINING[-1]),
    }


def _levels(objects, specs, dates):
    if len(objects) != len(specs):
        raise ValueError("unexpected asset demand series count")
    result = {}
    for name, spec in specs.items():
        record = unique(objects, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError(f"unexpected asset demand series identity for {name}")
        values = observations(spec, record["vectorDataPoint"], dates)
        if any(value <= 0 for value in values.values()):
            raise ValueError(f"nonpositive training level for {name}")
        result[name] = tuple(int(values[date]) for date in dates)
    return result


def _read(get):
    cubes, vectors = get("cubes"), get("vectors")
    if len(cubes) != 2 or len(vectors) != len(OPENING) + len(TRAINING_SERIES):
        raise ValueError("unexpected asset demand metadata count")
    for name, spec in (TRAINING_SERIES | {f"opening_{k}": v for k, v in OPENING.items()}).items():
        resolve_wds((name, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, "million CAD at seasonally adjusted annual rates"),
                    cubes, vectors)
    opening = _levels(get("opening"), OPENING, TRAINING[:1])
    training = _levels(get("training"), TRAINING_SERIES, TRAINING)
    total = sum(opening[name][0] for name in COMPONENTS)
    if 2 * abs(total - opening["broad"][0]) > len(COMPONENTS) + 1:
        raise ValueError("opening nominal asset flows do not reconcile to broad GFCF")
    return _fit(tuple(opening[name][0] / total for name in COMPONENTS), training)


@dataclass(frozen=True, slots=True)
class Response:
    center: float
    slope: float
    low: float
    high: float
    mean_target: float
    r_squared: float
    count: int

    def factor(self, growth):
        level = self.center if growth is None else min(self.high, max(self.low, growth))
        shift = 4 * self.slope * (level - self.center)
        return exp(max(log(.8), min(log(1.2), shift)))


@dataclass(frozen=True, slots=True)
class AssetDemand:
    weights: tuple[float, ...]
    fits: tuple[Response, ...]


@dataclass(frozen=True, slots=True)
class Intentions:
    multipliers: tuple[float, ...]
    weights: tuple[tuple[int, ...], ...]
    index: tuple[float, ...]


def fit_response(driver, target):
    x, y = fmean(driver), fmean(target)
    xx = fsum((a - x)**2 for a in driver)
    yy = fsum((b - y)**2 for b in target)
    xy = fsum((a - x) * (b - y) for a, b in zip(driver, target, strict=True))
    if xx <= 0 or yy <= 0:
        raise ValueError("undefined variation in asset demand training response")
    return Response(x, xy / xx, min(driver), max(driver), y, min(1., xy**2 / (xx * yy)), len(driver))


def _fit(weights, training):
    def growth(name):
        levels = training[name]
        return tuple(log(b / a) for a, b in zip(levels, levels[1:]))

    gdp = growth("real_gdp")
    deflator = tuple(a - b for a, b in zip(growth("nominal_gdp"), gdp, strict=True))
    fits = []
    for component, proxy in zip(COMPONENTS, PROXIES, strict=True):
        driver = growth(proxy)
        if proxy in ("wages", "operating_surplus"):
            driver = tuple(a - b for a, b in zip(driver, deflator, strict=True))
        # A closed-quarter proxy growth predicts the following asset growth
        # above aggregate real GDP growth, which the economy already models.
        target = tuple(a - b for a, b in zip(growth(component), gdp, strict=True))
        fits.append(fit_response(driver[:-1], target[1:]))
    return AssetDemand(weights, tuple(fits))


def load(folder: Path) -> AssetDemand:
    """Replay the bounded opening and training captures only."""
    wds.outside_repository(folder)
    return wds.replay(folder, _requests(), _read, require_timezone=True)


def _proxies(row):
    # The imposed opening reports no posted payroll. Its production recipe
    # supplies the implied wage bill until there is a completed set of trades.
    wage_lots = ((row.payroll_low + row.payroll_high) / row.quote if row.period
                 else WAGE_SHARE * row.produced)
    return (row.consumption, row.output, max(0., row.produced - wage_lots),
            row.public, wage_lots)


def _growth(current, previous):
    if previous > 0:
        return log(current / previous) if current > 0 else -float("inf")
    return float("inf") if current > 0 else None


def plan(model: AssetDemand, old, older, buyer_count: int) -> Intentions:
    """Form the next orders using only closed quarters, across all monetary arms."""
    if buyer_count != 2 * len(KEYS):
        raise ValueError("expected two buyers in each industry")
    if len(model.weights) != len(COMPONENTS) or not isclose(fsum(model.weights), 1.) or any(
            not isfinite(weight) or weight <= 0 for weight in model.weights):
        raise ValueError("invalid opening asset weights")
    if len(model.fits) != len(COMPONENTS):
        raise ValueError("expected one training response for every asset")
    if older is None:
        if old.period != 0:
            raise ValueError("asset demand history is missing")
        factors = (1.,) * len(COMPONENTS)
    else:
        if older.period + 1 != old.period:
            raise ValueError("asset demand requires adjacent closed quarters")
        changes = (_growth(a, b) for a, b in zip(_proxies(old), _proxies(older), strict=True))
        factors = tuple(response.factor(change) for response, change in
                        zip(model.fits, changes, strict=True))
    exposures = (row for row in EXPOSURE for _ in range(2))
    weights, multipliers = [], []
    for exposures_by_asset in exposures:
        requests = tuple(w * factor ** exposure for w, factor, exposure in
                         zip(model.weights, factors, exposures_by_asset, strict=True))
        multipliers.append(fsum(requests))
        weights.append(tuple(round(w * 1_000_000) for w in requests))
    return Intentions(tuple(multipliers), tuple(weights), factors)


def allocate(delivered_by_buyer, intentions: Intentions) -> tuple[int, ...]:
    """Split only finished installations and keep each buyer's whole-lot total."""
    rows = tuple(split(delivered, weights) for delivered, weights in
                 zip(delivered_by_buyer, intentions.weights, strict=True))
    return tuple(map(sum, zip(*rows, strict=True)))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="external capture folder")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.offline:
        wds.capture(args.folder, _requests(), _read)
    print(json.dumps(asdict(load(args.folder)), indent=2))


if __name__ == "__main__":
    main()
