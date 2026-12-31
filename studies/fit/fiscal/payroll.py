"""Training-only household income tax and social-contribution diagnostics."""
import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from urllib.parse import urlencode

from studies.fit.labour.wds import outside_repository
from studies.fit.public import sources


TABLE = sources.FISCAL
YEARS = tuple(str(year) for year in range(1997, 2014))
PERIODS = tuple(f"{year}-Q{quarter}" for year in YEARS for quarter in range(1, 5))
LEVELS = ("General governments", "Federal general government",
          "Provincial and territorial general governments")
SERIES = {
    "income_tax": (62425531, 1, 4, "Income taxes"),
    "federal_income_tax": (62425575, 2, 4, "Income taxes"),
    "provincial_income_tax": (62425708, 3, 4, "Income taxes"),
    "social": (62425536, 1, 9, "Contributions to social insurance plans"),
}


def coordinate(level, item):
    return f"1.1.{level}.{item}.0.0.0.0.0.0"


def requests():
    query = urlencode(dict(vectorIds=",".join(str(v[0]) for v in SERIES.values()),
                           startRefPeriod="1997-01-01", endReferencePeriod="2013-10-01"))
    return {"vectors": (sources.WDS + "getSeriesInfoFromCubePidCoord",
                        [{"productId": TABLE, "coordinate": coordinate(level, item)}
                         for _, level, item, _ in SERIES.values()]),
            "observations": (sources.WDS + "getDataFromVectorByReferencePeriodRange?" + query, None)}


def parse(metadata, observations):
    vectors = sources.objects(metadata, lambda row: row["coordinate"])
    records = sources.objects(observations, lambda row: row["vectorId"])
    if set(vectors) != {coordinate(level, item) for _, level, item, _ in SERIES.values()} or set(
            records) != {series[0] for series in SERIES.values()}:
        raise ValueError("unexpected payroll source coverage")
    expected = sources.expected_dates(sources.WINDOWS["training"][9], 9)
    panel = {}
    for name, (vector, level, item, label) in SERIES.items():
        key = coordinate(level, item)
        m = vectors[key]
        fields = ("productId", "vectorId", "frequencyCode", "scalarFactorCode", "memberUomCode", "terminated")
        if (tuple(m[field] for field in fields) != (TABLE, vector, 9, 6, 81, 0)
                or m["SeriesTitleEn"].split(";") != ["Canada", sources.SAAR, LEVELS[level - 1], label]
                or sources.series_identity(records[vector]) != (TABLE, key)):
            raise ValueError(f"unexpected payroll metadata for {name}")
        values, seen = {}, set()
        for row in records[vector]["vectorDataPoint"]:
            day = date.fromisoformat(row["refPer"])
            if (day not in expected or day in seen
                    or date.fromisoformat(row["refPerRaw"]) != day.replace(month=day.month + 2)
                    or row["refPer2"] or row["refPerRaw2"]):
                raise ValueError(f"unexpected or duplicate period for {name}: {day}")
            fields = ("frequencyCode", "scalarFactorCode", "securityLevelCode", "statusCode")
            if tuple(row[field] for field in fields) != (9, 6, 0, 0):
                raise ValueError(f"unexpected payroll observation units or status: {name} {day}")
            sources._check_release(day, 9, row["releaseTime"], name)
            value = row["value"]
            if type(value) not in (int, Decimal) or not Decimal(value).is_finite() or value < 0:
                raise ValueError(f"invalid payroll observation: {name} {day}")
            seen.add(day)
            values[f"{day.year}-Q{(day.month - 1)//3 + 1}"] = Decimal(value) * 250_000
        if seen != expected:
            raise ValueError(f"missing payroll observations for {name}")
        panel[name] = values
    return panel


def capture(directory):
    outside_repository(directory)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("choose a fresh payroll cache")
    entries, receipts = {}, {}
    for name, (url, body) in requests().items():
        raw = entries[name] = sources.download(url, body)
        receipts[name] = dict(url=url, body=body, sha256=sources.digest(raw),
                              retrieved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    parse(*(sources.decode(entries[k]) for k in ("vectors", "observations")))
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    for name, raw in entries.items():
        (directory/f"{name}.json").write_bytes(raw)
    (directory/"capture.json").write_text(json.dumps(receipts, indent=2) + "\n")


def load(directory):
    outside_repository(directory)
    manifest = json.loads((directory/"capture.json").read_bytes())
    entries = {}
    for name, (url, body) in requests().items():
        receipt = manifest[name]
        raw = (directory/f"{name}.json").read_bytes()
        if (receipt["url"] != url or receipt["body"] != body
                or receipt["sha256"] != sources.digest(raw)
                or datetime.fromisoformat(receipt["retrieved_at"]).utcoffset() is None):
            raise ValueError(f"invalid payroll source receipt: {name}")
        entries[name] = sources.decode(raw)
    return parse(entries["vectors"], entries["observations"])


def summary(panel, government):
    if set(panel) != set(SERIES) or any(set(v) != set(PERIODS) for v in panel.values()):
        raise ValueError("expected only 1997–2013 training quarters")
    rows = {}
    previous_gdp = None
    for year in YEARS:
        quarters = [f"{year}-Q{i}" for i in range(1, 5)]
        tax, federal, provincial, social = (sum(panel[key][t] for t in quarters) for key in SERIES)
        wages = government["economy_compensation"][year]
        business = government["business_compensation"][year]
        gdp = sum(government["gdp_real"][t] for t in quarters)
        if min(tax, wages, business, gdp) <= 0 or not all(
                Decimal(x).is_finite() for x in (tax, federal, provincial, social, wages, business, gdp)):
            raise ValueError("invalid source base for payroll ratios")
        rows[year] = dict(
            household_income_tax_pct_compensation=float(100*tax/wages),
            social_pct_compensation=float(100*social/wages),
            combined_pct_compensation=float(100*(tax+social)/wages),
            combined_pct_business_compensation_mismatched=float(100*(tax+social)/business),
            federal_pct_federal_plus_provincial=float(100*federal/(federal+provincial)),
            real_gdp_growth_pct=None if previous_gdp is None else float(100*(gdp/previous_gdp-1)),
        )
        previous_gdp = gdp
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("government", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    if args.capture:
        capture(args.cache)
    print(json.dumps(summary(load(args.cache), sources.load_inputs(args.government)),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
