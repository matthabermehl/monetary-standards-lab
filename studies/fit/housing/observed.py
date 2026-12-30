"""Capture and replay Canadian housing indicators with a 2019Q3 reference cutoff."""
from argparse import ArgumentParser
from datetime import datetime
from decimal import Decimal
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds


NHPI = 18100205
CPI = 18100004
STARTS = 34100143
VACANCY = 34100130
TABLES = {
    NHPI: "New housing price index, monthly",
    CPI: "Consumer Price Index, monthly, not seasonally adjusted",
    STARTS: ("Canada Mortgage and Housing Corporation, housing starts, under construction and "
             "completions in centres 10,000 and over, Canada, provinces, selected census metropolitan areas"),
    VACANCY: ("Canada Mortgage and Housing Corporation, vacancy rates, row and apartment structures "
              "of three units and over, privately initiated in census metropolitan areas, weighted average"),
}
GROUPS = {
    "canada": ("Canada", "Canada", "Census metropolitan areas",
               (1, 111955442), (2, 41690973), (2, 41691052, 41690973), (1, 729949), (1, 1930301)),
    "toronto": ("Toronto, Ontario", "Ontario", "Toronto, Ontario",
                (20, 111955499), (16, 41692888), (14, 41691954, 41691919), (13, 729961), (24, 1930324)),
    "vancouver": ("Vancouver, British Columbia", "British Columbia", "Vancouver, British Columbia",
                  (39, 111955556), (27, 41692930), (26, 41692497, 41692462), (21, 729969), (26, 1930326)),
}


def _specs():
    specs = {}
    for market, (local, rent_geo, vacancy_geo, home, cpi, rent, starts, vacancy) in GROUPS.items():
        specs[market] = {
            "home_price": (NHPI, home[1], (home[0], 1), (local, "Total (house and land)"),
                           6, 0, 347, "index (December 2016=100)"),
            "home_cpi": (CPI, cpi[1], (cpi[0], 2), (local, "All-items"), 6, 0, 17, "index (2002=100)"),
            "rent_cpi": (CPI, rent[1], (rent[0], 81), (rent_geo, "Rent"), 6, 0, 17, "index (2002=100)"),
            "rent_deflator": (CPI, rent[2], (rent[0], 2), (rent_geo, "All-items"),
                              6, 0, 17, "index (2002=100)"),
            "starts": (STARTS, starts[1], (starts[0], 1, 1), (local, "Housing starts", "Total units"),
                       6, 0, 300, "dwelling units started during the month"),
            "vacancy": (VACANCY, vacancy[1], (vacancy[0],), (vacancy_geo,), 12, 0, 257, "percent"),
        }
    return specs


SPECS = _specs()
# The Canada all-items vector is reused for both price and rent deflation.
VECTORS = {spec[1]: spec for metrics in SPECS.values() for spec in metrics.values()}
TRAIN_MONTHS = tuple(f"{year}-{month:02d}-01" for year in range(1997, 2014) for month in range(1, 13))
DEVELOPMENT_MONTHS = tuple(f"{year}-{month:02d}-01" for year in range(2014, 2020)
                           for month in range(1, 10 if year == 2019 else 13))
TRAIN_YEARS = tuple(f"{year}-01-01" for year in range(1996, 2014))
DEVELOPMENT_YEARS = tuple(f"{year}-01-01" for year in range(2014, 2019))
PERIODS = {
    "training_monthly": (6, TRAIN_MONTHS),
    "development_monthly": (6, DEVELOPMENT_MONTHS),
    "training_vacancy": (12, TRAIN_YEARS),
    "development_vacancy": (12, DEVELOPMENT_YEARS),
}


def _request_range(frequency, dates):
    vectors = ",".join(str(vector) for vector, spec in VECTORS.items() if spec[4] == frequency)
    return (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={vectors}"
            f"&startRefPeriod={dates[0]}&endReferencePeriod={dates[-1]}", None)


REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [{"productId": table} for table in TABLES]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                [{"productId": row[0], "coordinate": coordinate(row[2])} for row in VECTORS.values()]),
} | {key: _request_range(freq, dates) for key, (freq, dates) in PERIODS.items()}


def _points(rows, dates, frequency):
    values, releases = {}, {}
    for row in rows:
        date = row["refPer"]
        # WDS maps an October annual survey to January in the range API.
        raw_date = f"{date[:4]}-10-01" if frequency == 12 else date
        if date not in dates or date in values or row["refPerRaw"] != raw_date:
            raise ValueError("unexpected or duplicate WDS reference period")
        fields = ("frequencyCode", "scalarFactorCode", "symbolCode", "statusCode", "securityLevelCode")
        value = row["value"]
        if (tuple(row[name] for name in fields) != (frequency, 0, 0, 0, 0)
                or type(value) not in (int, float, Decimal) or not isfinite(value) or value < 0):
            raise ValueError("unusable WDS observation")
        released = row["releaseTime"]
        if "T" not in released or datetime.fromisoformat(released).date().isoformat() < raw_date:
            raise ValueError("invalid WDS observation release time")
        values[date] = float(value)
        releases[date] = released
    if set(values) != set(dates):
        raise ValueError("missing WDS reference period")
    return values, releases


def _read(get):
    cubes, vectors = get("cubes"), get("vectors")
    if len(cubes) != len(TABLES) or len(vectors) != len(VECTORS):
        raise ValueError("unexpected housing metadata series count")
    for table, title in TABLES.items():
        if unique(cubes, lambda row: int(row["productId"]) == table)["cubeTitleEn"] != title:
            raise ValueError("changed housing cube title")
    sources = {market: {metric: resolve_wds((metric, *spec), cubes, vectors)
                        for metric, spec in metrics.items()} for market, metrics in SPECS.items()}
    values_by_period, releases_by_period = {}, {}
    for period, (frequency, dates) in PERIODS.items():
        rows = get(period)
        eligible = {vector: spec for vector, spec in VECTORS.items() if spec[4] == frequency}
        if len(rows) != len(eligible):
            raise ValueError(f"unexpected number of WDS series for {period}")
        values, releases = {}, {}
        for vector, (table, _, members, *_) in eligible.items():
            row = unique(rows, lambda item: item["vectorId"] == vector)
            if (row["productId"], row["coordinate"]) != (table, coordinate(members)):
                raise ValueError(f"changed WDS series identity for {vector}")
            values[vector], releases[vector] = _points(row["vectorDataPoint"], dates, frequency)
            if table in (NHPI, CPI) and min(values[vector].values()) <= 0:
                raise ValueError(f"nonpositive index for {vector}")
            if table == STARTS and any(not value.is_integer() for value in values[vector].values()):
                raise ValueError(f"fractional dwelling count for {vector}")
            if table == VACANCY and max(values[vector].values()) > 100:
                raise ValueError(f"invalid vacancy percent for {vector}")
        values_by_period[period], releases_by_period[period] = values, releases
    return sources, values_by_period, releases_by_period


def _quarterly(dates, levels, specs):
    quarters = {}
    for start in range(0, len(dates), 3):
        months = dates[start:start + 3]
        first = months[0]
        quarter = (int(first[5:7]) + 2) // 3
        rows = {key: [levels[spec[1]][date] for date in months]
                for key, spec in specs.items() if key != "vacancy"}
        quarters[f"{first[:4]}Q{quarter}"] = {
            key: int(sum(values)) if key == "starts" else mean(values) for key, values in rows.items()
        }
    return quarters


def _changes(first, last):
    house = last["home_price"] / first["home_price"]
    rent = last["rent_cpi"] / first["rent_cpi"]
    return {
        "nominal_home_price_growth": house - 1,
        "real_home_price_growth": house / (last["home_cpi"] / first["home_cpi"]) - 1,
        "nominal_rent_growth": rent - 1,
        "real_rent_growth": rent / (last["rent_deflator"] / first["rent_deflator"]) - 1,
    }


def _report(sources, values, releases):
    training, development = {}, {}
    for market, specs in SPECS.items():
        vector = specs["vacancy"][1]
        train_vacancy = values["training_vacancy"][vector]
        dev_vacancy = values["development_vacancy"][vector]
        train = _quarterly(TRAIN_MONTHS, values["training_monthly"], specs)
        dev = _quarterly(DEVELOPMENT_MONTHS, values["development_monthly"], specs)
        starts = {quarter: row["starts"] for quarter, row in dev.items()}
        start_year = sum(starts[f"2014Q{q}"] for q in range(1, 5))
        end_year = starts["2018Q4"] + sum(starts[f"2019Q{q}"] for q in range(1, 4))
        training[market] = {
            "opening_vacancy_reference_month": "1996-10",
            "opening_vacancy_rate": train_vacancy[TRAIN_YEARS[0]] / 100,
            "opening_vacancy_wds_release_local_time": releases["training_vacancy"][vector][TRAIN_YEARS[0]],
            "median_annual_vacancy_rate": median([value / 100 for value in train_vacancy.values()]),
            "median_quarterly_starts": median([row["starts"] for row in train.values()]),
            "quarterly": train,
            "october_vacancy_rates": {date[:4]: value / 100 for date, value in train_vacancy.items()},
        }
        development[market] = _changes(dev["2014Q4"], dev["2019Q3"]) | {
            "quarterly": dev,
            "starts_trailing_four_quarters_2014Q4": start_year,
            "starts_trailing_four_quarters_2019Q3": end_year,
            "starts_trailing_four_quarters_growth": end_year / start_year - 1,
            "october_vacancy_rates": {date[:4]: value / 100 for date, value in dev_vacancy.items()},
            "vacancy_rate_change_2014_to_2018": (dev_vacancy["2018-01-01"] - dev_vacancy["2014-01-01"]) / 100,
        }

    endpoint_releases = {
        period: {str(vector): {date: dates[date] for date in (min(dates), max(dates))}
                 for vector, dates in series.items()}
        for period, series in releases.items()
    }
    return {
        "vintage": "current publisher vintage, split by observation reference date",
        "series": sources,
        "endpoint_wds_release_local_times": endpoint_releases,
        "training": {"start": "1997Q1", "end": "2013Q4", "markets": training},
        "development": {"start": "2014Q1", "growth_start": "2014Q4", "end": "2019Q3", "markets": development},
    }


def load(folder: Path):
    """Read a verified, date-bounded capture without network access."""
    wds.outside_repository(folder)
    result = wds.replay(folder, REQUESTS, lambda get: _report(*_read(get)), require_timezone=True)
    manifest = json.loads((folder / "capture.json").read_text())
    result["fingerprints"] = {key: manifest[key]["sha256"] for key in REQUESTS}
    result["retrieved_utc"] = {key: manifest[key]["retrieved_utc"] for key in REQUESTS}
    return result


def capture(folder: Path):
    """Save validated official WDS responses with a deterministic request manifest."""
    wds.capture(folder, REQUESTS, lambda get: _report(*_read(get)))
    return load(folder)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    run = load if args.offline else capture
    print(json.dumps(run(args.folder), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
