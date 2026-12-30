"""Measure opening investment composition and retrospective Canadian investment flows."""
import argparse
from collections.abc import Mapping
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import ANNUAL, Spec, observations, quarter
from studies.fit.labour import wds


TABLE = 36100104
OPENING_PERIOD = "1997-01-01"
DEVELOPMENT_PERIODS = tuple(f"{year}-{month:02d}-01" for year in range(2014, 2019)
                            for month in (1, 4, 7, 10))
COMPONENTS = ("residential", "business_structures_equipment", "business_ip", "government", "npish")
NOMINAL_UNIT = "millions of current CAD, seasonally adjusted at annual rates"
REAL_UNIT = "millions of chained 2017 CAD, seasonally adjusted at annual rates"

# Estimate member, label and vector IDs for current prices and chained 2017 dollars.
INVESTMENT = (
    ("broad", 10, "Gross fixed capital formation", 62305763, 62305732),
    ("business", 11, "Business gross fixed capital formation", 62305764, 62305733),
    ("residential", 12, "Residential structures", 62305765, 62305734),
    ("business_structures_equipment", 13, "Non-residential structures, machinery and equipment",
     62305766, 62305735),
    ("business_ip", 16, "Intellectual property products", 62305769, 62305738),
    ("npish", 17, "Non-profit institutions serving households' gross fixed capital formation",
     62305770, 62305739),
    ("government", 18, "General governments gross fixed capital formation", 62305771, 62305740),
)


def _spec(price, member, label, vector):
    price_label = {1: "Chained (2017) dollars", 2: "Current prices"}[price]
    return Spec(TABLE, (1, price, 1, member), ("Canada", price_label, ANNUAL, label), vector=vector)


OPENING_SERIES = {
    key: _spec(2, member, label, nominal)
    for key, member, label, nominal, _ in INVESTMENT
} | {
    key: _spec(2, member, label, vector)
    for key, member, label, vector in (
        ("household_consumption", 2, "Household final consumption expenditure", 62305755),
        ("npish_consumption", 8, "Non-profit institutions serving households' final consumption expenditure",
         62305761),
        ("government_consumption", 9, "General governments final consumption expenditure", 62305762),
        ("gdp", 30, "Gross domestic product at market prices", 62305783),
        ("final_domestic_demand", 31, "Final domestic demand", 62305784),
    )
}
DEVELOPMENT_SERIES = {key: _spec(1, member, label, real) for key, member, label, _, real in INVESTMENT}


def _requests(specs, periods):
    vectors = ",".join(str(spec.vector) for spec in specs.values())
    return {
        "cube": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": TABLE, "coordinate": coordinate(spec.members)}
                     for spec in specs.values()]),
        "levels": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={vectors}"
                   f"&startRefPeriod={periods[0]}&endReferencePeriod={periods[-1]}", None),
    }


def _read(get, specs, periods, unit):
    cube, vectors = get("cube"), get("vectors")
    if len(cube) != 1 or len(vectors) != len(specs):
        raise ValueError("unexpected expenditure metadata count")
    for name, spec in specs.items():
        resolve_wds((name, TABLE, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, unit), cube, vectors)

    objects = get("levels")
    if len(objects) != len(specs):
        raise ValueError("unexpected expenditure series count")
    values = {}
    for name, spec in specs.items():
        record = unique(objects, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (TABLE, coordinate(spec.members)):
            raise ValueError(f"unexpected expenditure series identity for {name}")
        levels = observations(spec, record["vectorDataPoint"], periods)
        values[name] = {quarter(period).replace("-", ""): int(levels[period]) for period in periods}
    return values


def _opening(get):
    values = {name: series["1997Q1"] for name, series in
              _read(get, OPENING_SERIES, (OPENING_PERIOD,), NOMINAL_UNIT).items()}
    values["business_nonresidential"] = values["business_structures_equipment"] + values["business_ip"]
    for parent, children in (
        ("business", ("residential", "business_structures_equipment", "business_ip")),
        ("broad", ("business", "government", "npish")),
        ("final_domestic_demand", ("household_consumption", "government_consumption",
                                   "npish_consumption", "broad")),
    ):
        discrepancy = values[parent] - sum(values[name] for name in children)
        # Each child and its parent are independently rounded to millions of CAD.
        if 2 * abs(discrepancy) > len(children) + 1:
            raise ValueError(f"nominal {parent} components fail to reconcile")
    return values


def _development(get):
    return _read(get, DEVELOPMENT_SERIES, DEVELOPMENT_PERIODS, REAL_UNIT)


def load_opening(folder: Path) -> dict[str, int]:
    """Replay only the 1997 Q1 current-price capture."""
    folder = folder / "opening"
    wds.outside_repository(folder)
    return wds.replay(folder, _requests(OPENING_SERIES, (OPENING_PERIOD,)), _opening,
                      require_timezone=True)


def load_development(folder: Path) -> dict[str, dict[str, int]]:
    """Replay only the 2014–18 revised chained-volume observations."""
    folder = folder / "development"
    wds.outside_repository(folder)
    return wds.replay(folder, _requests(DEVELOPMENT_SERIES, DEVELOPMENT_PERIODS), _development,
                      require_timezone=True)


def opening_summary(opening: Mapping[str, int]) -> dict:
    """Return opening-period ratios with explicit nominal denominators."""
    basket = opening["household_consumption"] + opening["government_consumption"] + opening["broad"]
    investment = (*COMPONENTS, "broad", "business", "business_nonresidential")
    return {
        "period": "1997Q1",
        "unit": NOMINAL_UNIT,
        "opening_nominal": dict(opening),
        "closed_basket": basket,
        "opening_shares": {name: opening[name] / basket for name in investment},
        "gdp_shares": {name: opening[name] / opening["gdp"] for name in investment},
        "asset_weights": {name: opening[name] / opening["broad"] for name in COMPONENTS},
    }


@dataclass(frozen=True)
class AssetInputs:
    opening_nominal: dict[str, int]
    development_real: dict[str, dict[str, int]]

    @property
    def opening_shares(self):
        return opening_summary(self.opening_nominal)["opening_shares"]

    @property
    def asset_weights(self):
        return opening_summary(self.opening_nominal)["asset_weights"]


def load(folder: Path) -> AssetInputs:
    """Load both separately bounded captures for retrospective reporting."""
    return AssetInputs(load_opening(folder), load_development(folder))


def annual_comparison(inputs: AssetInputs, employment: Mapping[str, float],
                      old_nonresidential: Mapping[str, float]) -> dict:
    """Use annual mean employment in thousands for each 2014–16 source series."""
    years = ("2014", "2015", "2016")
    quarters = {year: tuple(f"{year}Q{q}" for q in range(1, 5)) for year in years}

    def mean_year(series, year, name):
        levels = [series.get(period) for period in quarters[year]]
        if any(level is None or not isfinite(level) or level <= 0 for level in levels):
            raise ValueError(f"invalid or missing {name} in {year}")
        return fmean(levels)

    workers = {year: mean_year(employment, year, "employment") for year in years}
    annual = {name: {year: mean_year(series, year, name) for year in years}
              for name, series in inputs.development_real.items()}
    old = {year: old_nonresidential.get(year) for year in years}
    if any(level is None or not isfinite(level) or level <= 0 for level in old.values()):
        raise ValueError("invalid or missing annual investment in the older nonresidential series")
    annual["old_nonresidential"] = old

    comparisons = {}
    for name, levels in annual.items():
        per_worker = {year: 1000 * levels[year] / workers[year] for year in years}

        def growth(values):
            return {f"{start}-{end}": 100 * (values[end] / values[start] - 1)
                    for start, end in (("2014", "2015"), ("2015", "2016"), ("2014", "2016"))}

        comparisons[name] = {
            "annual_unit": ("millions of constant 2017 CAD" if name == "old_nonresidential"
                            else "millions of chained 2017 CAD"),
            "annual_millions": levels,
            "annual_growth_pct": growth(levels),
            "per_worker_cad": per_worker,
            "per_worker_growth_pct": growth(per_worker),
        }
    return {"employment_thousands": workers, "series": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="external capture root")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    parser.add_argument("--scope", choices=("opening", "development", "both"), default="both")
    args = parser.parse_args()
    summary = {}
    if args.scope in ("opening", "both"):
        if not args.offline:
            wds.capture(args.folder / "opening", _requests(OPENING_SERIES, (OPENING_PERIOD,)), _opening)
        summary["opening"] = opening_summary(load_opening(args.folder))
    if args.scope in ("development", "both"):
        if not args.offline:
            wds.capture(args.folder / "development", _requests(DEVELOPMENT_SERIES, DEVELOPMENT_PERIODS),
                        _development)
        panel = load_development(args.folder)
        summary["development"] = {"unit": REAL_UNIT, "years": [2014, 2018],
                                  "observations": {name: len(series) for name, series in panel.items()}}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
