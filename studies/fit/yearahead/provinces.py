"""Ten provinces' dated nominal non-residential investment signals."""
import argparse
from datetime import date
from functools import partial
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from evidence.ingest.metadata import WDS, coordinate, unique
from studies.fit.canada.panel import english_date
from studies.fit.labour import wds
from studies.fit.rolling.bank import quarter_end
from studies.fit.rolling.regions_data import PROVINCES
from studies.fit.rolling.targets import DEVELOPMENT, quarter

TABLE = 34100278
DATES = {2015: date(2015, 7, 6), 2016: date(2016, 5, 10), 2017: date(2017, 2, 28),
         2018: date(2018, 2, 28), 2019: date(2019, 2, 28)}
ASSETS = ("Capital, construction", "Capital, machinery and equipment")
METHODS = ("flat", "raw", "pooled", "local", "others", "partial")


def latest(day):
    return max((year for year, released in DATES.items() if released <= day), default=None)


def _coordinates(year):
    return {coordinate((i, j, 1, year - 2014)): (province, asset)
            for i, province in enumerate(PROVINCES, 2) for j, asset in enumerate(ASSETS, 2)}


def _metadata(get):
    cube, = get("cube")
    if int(cube["productId"]) != TABLE:
        raise ValueError("unexpected capital survey table")
    ids = {}
    for year, released in DATES.items():
        rows = get(str(year))
        for coord, (province, asset) in _coordinates(year).items():
            labels = [unique(d["member"], lambda m: m["memberId"] == int(k))["memberNameEn"]
                      for d, k in zip(cube["dimension"], coord.split(".")[:4], strict=True)]
            row = unique(rows, lambda r: r["coordinate"] == coord)
            if (labels[:3] != [province, asset, "All Industries"]
                    or labels[3] != english_date(released.isoformat())
                    or row["SeriesTitleEn"].split(";") != labels
                    or (row["productId"], row["memberUomCode"], row["frequencyCode"],
                        row["scalarFactorCode"]) != (TABLE, 81, 12, 6)
                    or row["vectorId"] in ids):
                raise ValueError(f"unexpected capital series for {year} {province} {asset}")
            ids[row["vectorId"]] = (year, coord)
    return ids


def _observations(get, ids):
    data = {}
    for year in DATES:
        rows = get(str(year))
        for coord, (province, asset) in _coordinates(year).items():
            row = unique(rows, lambda r: r["coordinate"] == coord)
            if row["productId"] != TABLE or ids[row["vectorId"]] != (year, coord):
                raise ValueError("wrong province, asset or survey issue")
            levels = data[year, province, asset] = {}
            for point in row["vectorDataPoint"]:
                ref = date.fromisoformat(point["refPer"])
                if (ref.year not in range(max(2014, year - 2), year + 1)
                        or ref != date(ref.year, 1, 1) or ref.year in levels
                        or point["refPer"] != point["refPerRaw"]
                        or (point["frequencyCode"], point["scalarFactorCode"]) != (12, 6)):
                    raise ValueError("unexpected survey period or unit")
                value = point["value"]
                usable = (value is not None and isfinite(value) and value >= 0
                          and point["statusCode"] in (0, 3, 4, 5, 6, 7)
                          and point["symbolCode"] == point["securityLevelCode"] == 0)
                levels[ref.year] = float(value) if usable else None
    return data


def load(folder, *, capture=False):
    """Validate historical release members before requesting bounded reference years."""
    wds.outside_repository(folder)
    offline = partial(wds.replay, require_timezone=True)
    metadata = {"cube": (WDS + "getCubeMetadata", [{"productId": TABLE}])}
    for year in DATES:
        metadata[str(year)] = (WDS + "getSeriesInfoFromCubePidCoord",
                               [dict(productId=TABLE, coordinate=c) for c in _coordinates(year)])
    discover = wds.capture if capture and not (folder / "metadata").exists() else offline
    ids = discover(folder / "metadata", metadata, _metadata)
    requests = {}
    for year in DATES:
        vectors = ",".join(str(k) for k, (y, _) in ids.items() if y == year)
        url = (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds=" + vectors
               + f"&startRefPeriod={max(2014, year-2)}-01-01&endReferencePeriod={year}-01-01")
        requests[str(year)] = (url, None)
    return (wds.capture if capture else offline)(folder / "levels", requests,
                                                 partial(_observations, ids=ids))


def _factor(data, year, province, asset, method, lag):
    """Prior plan → preliminary (lag 1), or preliminary → first actual (lag 2)."""
    local, others = [], []
    for issue in DATES:
        if issue > year or issue - 1 not in DATES:
            continue
        ref = issue - lag
        for area in PROVINCES:
            base = data[issue - 1, area, asset].get(ref)
            observed = data[issue, area, asset].get(ref)
            if base is not None and base > 0 and observed is not None:
                (local if area == province else others).append((observed, base))

    def ratio(pairs):
        return sum(x for x, _ in pairs) / sum(b for _, b in pairs) if pairs else 1.0

    if method == "pooled":
        return ratio(local + others)
    if method == "others":
        return ratio(others)
    if method == "local" or not others:
        return ratio(local)
    # Two prior years of weight on the rest of the country. No outcome-based tuning.
    return (len(local) * ratio(local) + 2 * ratio(others)) / (len(local) + 2)


def predict(data, year, province, asset, method):
    levels = data[year, province, asset]
    provisional, plan = levels.get(year - 1), levels.get(year)
    if provisional is None or plan is None:
        return None
    if method not in METHODS:
        raise ValueError("unknown execution rule")
    if method == "flat":
        plan = provisional
    execution = revision = 1.0
    if method not in ("raw", "flat"):
        execution = _factor(data, year, province, asset, method, 1)
        revision = _factor(data, year, province, asset, method, 2)
    first = plan * execution
    return dict(opening=provisional * revision, first=first, actual=first * revision)


def _aggregate(rows):
    """Only sum complete non-overlapping components. Preserve missing targets."""
    if any(row is None for row in rows):
        return None

    def total(key):
        values = [row[key] for row in rows]
        return None if None in values else sum(values)

    result = {key: total(key) for key in ("opening", "first", "actual")}
    if result["actual"] is not None and result["opening"]:
        result["growth"] = 100 * (result["actual"] / result["opening"] - 1)
    else:
        result["growth"] = None
    return result


def _outcomes(data, year, province, asset):
    """Score using the first actual for each year, never feeding scores to predict."""
    def value(issue, ref):
        if issue not in DATES:
            return None
        return data[issue, province, asset].get(ref)

    return dict(opening=value(year + 1, year - 1), first=value(year + 1, year),
                actual=value(year + 2, year))


def _annual(data, year):
    areas = {}
    for province in PROVINCES:
        assets = {}
        for asset in ASSETS:
            assets[asset] = {m: predict(data, year, province, asset, m) for m in METHODS}
            assets[asset]["observed"] = _outcomes(data, year, province, asset)
        areas[province] = {m: _aggregate([row[m] for row in assets.values()])
                           for m in (*METHODS, "observed")}
        areas[province]["assets"] = assets
    aggregate = {m: _aggregate([row[m] for row in areas.values()])
                 for m in (*METHODS, "observed")}
    dates = {stage: DATES[y].isoformat() if y in DATES else None
             for stage, y in (("opening_and_first", year + 1), ("actual", year + 2))}
    return dict(issue=DATES[year].isoformat(), outcome_dates=dates, provinces=areas,
                aggregate=aggregate)


def replay(data):
    annual = {year: _annual(data, year) for year in DATES}
    features = {}
    for index in DEVELOPMENT:
        label = quarter(index)
        year = latest(quarter_end(label))
        features[label] = {}
        if year is not None:
            for key, method in (("province_execution", "partial"), ("province_intentions", "raw")):
                row = annual[year]["aggregate"][method]
                if row and row["growth"] is not None:
                    features[label][key] = row["growth"]
    return features, annual


def _components(row):
    """Signed contributions to the error in the dollar change, outturn minus plan."""
    raw, observed = row["raw"], row["observed"]
    if raw is None:
        return None
    opening = observed["opening"]
    first = observed["first"]
    actual = observed["actual"]
    return {
        "opening_revision": None if opening is None else opening - raw["opening"],
        "first_less_plan": None if first is None else first - raw["first"],
        "revision": None if actual is None or first is None else actual - first,
        "change_surprise": None if actual is None or opening is None else
            (actual - opening) - (raw["actual"] - raw["opening"]),
    }


def scores(rows):
    """One observation per resolved survey year and area, all methods matched."""
    output = {}
    for key in ("opening", "first", "actual", "growth"):
        matched = [r for r in rows if all(r[m] is not None and r[m][key] is not None
                                          for m in (*METHODS, "observed"))]
        values = [r["observed"][key] for r in matched]
        result = output[key] = dict(n=len(values))
        if not values:
            continue
        for method in METHODS:
            errors = [r[method][key] - v for r, v in zip(matched, values, strict=True)]
            metrics = result[method] = dict(mae=fmean(map(abs, errors)), bias=fmean(errors))
            if key == "growth":
                metrics["correct_decline_or_not"] = sum(
                    (r[method][key] < 0) == (r["observed"][key] < 0) for r in matched)
            elif sum(values):
                metrics["wape"] = 100 * sum(map(abs, errors)) / sum(values)
    return output


def diagnostics(annual):
    by_place = {p: [row["provinces"][p] for row in annual.values()] for p in PROVINCES}
    province_rows = [row for group in by_place.values() for row in group]
    aggregate = [row["aggregate"] for row in annual.values()]
    components = {year: {p: _components(row) for p, row in item["provinces"].items()}
                  | {"aggregate": _components(item["aggregate"])} for year, item in annual.items()}
    return dict(annual=annual, components=components, provinces=scores(province_rows),
                aggregate=scores(aggregate), by_province={p: scores(rows) for p, rows in by_place.items()},
                after_cold_start=scores([row for y, item in annual.items() if y != 2015
                                         for row in item["provinces"].values()]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="private output folder")
    parser.add_argument("--capture", action="store_true", help="capture public historical releases")
    args = parser.parse_args()
    wds.outside_repository(args.folder)
    workspace = args.folder / "provinces"
    features, annual = replay(load(workspace / "inputs", capture=args.capture))
    for path, result in ((args.folder / "provinces.json", features),
                         (workspace / "diagnostics.json", diagnostics(annual))):
        path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
