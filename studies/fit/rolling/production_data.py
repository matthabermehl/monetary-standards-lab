"""Historical inventory contribution series from Statistics Canada table 36-10-0104."""
import argparse
from datetime import date as Date, datetime
from decimal import Decimal
import json
from pathlib import Path
from statistics import fmean, pstdev

from evidence.ingest.metadata import WDS, resolve_wds, unique
from studies.fit.labour import wds


TABLE = 36100104
PRICES = {3: "Contributions to percent change",
          7: "Chained (2017) dollars percentage change"}
SERIES = {
    "inventory": (3, 19, "Investment in inventories", 62305834),
    "business_inventory": (3, 20, "Of which: business investment in inventories", 62305835),
    "gdp_growth": (7, 30, "Gross domestic product at market prices", 1594571783),
}
DATES = tuple(f"{year}-{month:02d}-01" for year in range(1997, 2020)
              for month in (1, 4, 7, 10) if (year, month) <= (2019, 7))


def coordinate(price, measure):
    return f"1.{price}.1.{measure}.0.0.0.0.0.0"


def requests():
    vector_ids = ",".join(str(row[3]) for row in SERIES.values())
    return {
        "table": (WDS + "getCubeMetadata", [{"productId": TABLE}]),
        "series": (WDS + "getSeriesInfoFromCubePidCoord", [
            {"productId": TABLE, "coordinate": coordinate(price, measure)}
            for price, measure, _, _ in SERIES.values()
        ]),
        "values": (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={vector_ids}"
                   f"&startRefPeriod={DATES[0]}&endReferencePeriod={DATES[-1]}", None),
    }


def read(get):
    table, metadata, values = get("table"), get("series"), get("values")
    if (len(table), len(metadata), len(values)) != (1, len(SERIES), len(SERIES)):
        raise ValueError("wrong inventory source coverage")
    series = {}
    for key, (price, measure, label, vector) in SERIES.items():
        members = (1, price, 1, measure)
        titles = ("Canada", PRICES[price], "Seasonally adjusted at annual rates", label)
        resolve_wds((label, TABLE, vector, members, titles, 9, 0, 239,
                     "nonannualized quarterly percentage points"), table, metadata)
        rec = unique(values, lambda item: item["vectorId"] == vector)
        if (rec["productId"], rec["coordinate"]) != (TABLE, coordinate(price, measure)):
            raise ValueError("unexpected inventory observation series")
        dates = {}
        precision = 3 if price == 3 else 1
        for record in rec["vectorDataPoint"]:
            period, value = record["refPer"], record["value"]
            raw = Date.fromisoformat(record["refPerRaw"])
            reference = Date.fromisoformat(period)
            release = datetime.fromisoformat(record["releaseTime"])
            if (period not in DATES or period in dates or release.date() < raw
                    or raw.year != reference.year or (raw.month - 1)//3 != (reference.month - 1)//3 or
                    (record["frequencyCode"], record["scalarFactorCode"], record["symbolCode"],
                     record["securityLevelCode"], record["statusCode"], record["decimals"])
                    != (9, 0, 0, 0, 0, precision)
                    or type(value) not in (int, Decimal) or not Decimal(value).is_finite()
                    or Decimal(value) != Decimal(value).quantize(Decimal(10) ** -precision)):
                raise ValueError("unusable inventory or growth observation")
            dates[period] = float(value)
        if set(dates) != set(DATES):
            raise ValueError("incomplete inventory history")
        series[key] = dates
    return series


def load(cache):
    return wds.replay(cache, requests(), read, require_timezone=True)


def summarize(data, start, stop):
    rows = {key: [series[date] for date in DATES if start <= date <= stop]
            for key, series in data.items()}
    return {"quarters": len(rows["inventory"]),
            "mean_pp": {key: fmean(series) for key, series in rows.items()},
            "sd_pp": {key: pstdev(series) for key, series in rows.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    data = (wds.capture(args.cache, requests(), read) if args.capture else load(args.cache))
    print(json.dumps({"development": summarize(data, "2015-01-01", "2019-07-01")}, indent=2))
