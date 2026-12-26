"""Report publisher metadata and proposed evidence gaps without acquiring values."""
import argparse
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re

from capture_cpi_keys import DEVELOPMENT_URL, development_dates

CATALOG = Path(__file__).resolve().parent
STUDY = CATALOG.parents[1] / "protocol" / "study.json"
PUBLIC_SOURCE_FIELDS = (
    "source_id", "publisher_id", "publisher", "url", "terms", "rights",
    "parameter_role", "gap", "public_artifacts", "series_resolution", "cube_start",
    "cube_end", "cube_release", "frequency_code", "wds_response_sha256", "frequency",
    "unit", "metadata_response_sha256",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def month_floor(day):
    return date(day.year, day.month, 1)


def bounds(years):
    return date(years[0], 1, 1), date(years[1], 12, 31)


def cube_range(source):
    start, end = (date.fromisoformat(source[key]) for key in ("cube_start", "cube_end"))
    if end < start:
        raise ValueError("reversed cube coverage")
    # Cube endpoints are period labels. Expand only the last period's label.
    period_months = {6: 1, 9: 3, 12: 12}[source["frequency_code"]]
    after_last_period = date(end.year + (end.month - 1 + period_months) // 12,
                             (end.month - 1 + period_months) % 12 + 1, 1)
    return start, after_last_period - timedelta(days=1)


def coverage(source, years):
    if "cube_start" not in source:
        return "unknown"
    start, end = cube_range(source)
    first, last = bounds(years)
    if first > end or last < start:
        return "outside_cube_range"
    if start <= first and end >= last:
        return "within_cube_range"
    return "partial_cube_range"


def cpi_metadata(path, keys_path, source, development_years):
    meta = read(path)
    provenance = ("cube_url", "series_url", "unit_reference", "cube_release", "retrieved_utc")
    if (not all(meta.get(key) for key in provenance)
            or not all(re.fullmatch(r"[a-f0-9]{64}", meta.get(key, ""))
                       for key in ("cube_sha256", "series_sha256"))
            or meta["cube_sha256"] != source["wds_response_sha256"]):
        raise ValueError("missing or inconsistent CPI metadata provenance")
    datetime.fromisoformat(meta["retrieved_utc"])
    identity = (
        "cpi-ca-all", "Statistics Canada", "18100004", "2.2.0.0.0.0.0.0.0.0",
        41690973, 2, "Canada", 2, "All-items",
    )
    identity_fields = ("source_id", "publisher", "product_id", "coordinate", "vector",
                       "geo_id", "geo_name", "product_group_id", "product_group_name")
    if tuple(meta.get(key) for key in identity_fields) != identity:
        raise ValueError("unexpected CPI series identity")
    unit = (meta.get("unit"), meta.get("member_uom_code"), meta.get("scalar_factor_code"),
            meta.get("frequency_code"), meta.get("seasonal_basis"))
    if unit != ("index (2002=100)", 17, 0, 6, "unadjusted"):
        raise ValueError("unexpected CPI unit, scale, frequency or seasonal basis")
    for field in ("cube_start", "cube_end", "cube_release", "frequency_code"):
        if meta[field] != source[field]:
            raise ValueError(f"CPI metadata disagrees with catalog on {field}")
    if coverage(meta, development_years) != "within_cube_range":
        raise ValueError("CPI cube dates do not cover the proposed development window")
    start, end = bounds(development_years)
    first, last = month_floor(start), month_floor(end)
    expected = [
        f"{year:04d}-{month:02d}-01"
        for year in range(first.year, last.year + 1) for month in range(1, 13)
        if first <= date(year, month, 1) <= last
    ]
    snapshot = read(keys_path)
    if (snapshot["request_url"] != DEVELOPMENT_URL
            or not re.fullmatch(r"[a-f0-9]{64}", snapshot["response_sha256"])):
        raise ValueError("missing or unexpected CPI development-slice provenance")
    datetime.fromisoformat(snapshot["retrieved_utc"])
    slice_fields = ("product_id", "coordinate", "vector", "frequency_code", "scalar_factor_code")
    if any(snapshot[key] != meta[key] for key in slice_fields) or snapshot["decimals"] != 1:
        raise ValueError("unexpected CPI development-slice identity, scale or precision")
    dates = development_dates(snapshot["reference_dates"], expected)
    keys = [
        {"month": ref_date[:7], "geo_id": meta["geo_id"],
         "product_group_id": meta["product_group_id"], "vector": meta["vector"], "unit": meta["unit"]}
        for ref_date in dates
    ]
    # Return an allowlist so an input carrying additional fields cannot leak them.
    public_fields = (*identity_fields, *provenance, "cube_sha256", "series_sha256",
                     "unit", "member_uom_code", "scalar_factor_code", "frequency_code",
                     "seasonal_basis", "cube_start", "cube_end")
    return {
        "metadata": {key: meta[key] for key in public_fields},
        "development_month_keys": keys,
        "development_slice_provenance": {
            key: snapshot[key] for key in ("request_url", "response_sha256", "retrieved_utc")
        },
        "observation_status": "development_keys_verified_values_discarded",
    }


def instructions(source):
    return {
        "source_id": source["source_id"],
        "access": source["rights"],
        "instructions": source.get("instructions") or f"Start at {source['url']}. {source['gap']}",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_id", nargs="?")
    parser.add_argument("--artifact", default="metadata")
    parser.add_argument("--cpi-metadata", type=Path, default=CATALOG / "cpi-metadata.json")
    parser.add_argument("--cpi-keys", type=Path, default=CATALOG / "cpi-development-keys.json")
    parser.add_argument("--sources", type=Path, default=CATALOG / "sources.json")
    args = parser.parse_args()
    try:
        catalog = read(args.sources)
        calendar = read(STUDY)["calendar"]
        sources = {s["source_id"]: s for s in catalog["sources"]}
        if len(sources) != len(catalog["sources"]):
            raise ValueError("duplicate catalog source ID")
        if args.artifact not in {"metadata", "instructions"}:
            raise ValueError("requested artifact is not eligible for public output")
        if args.source_id:
            if args.source_id not in sources:
                raise ValueError("unknown source ID")
            source = sources[args.source_id]
            if args.artifact == "instructions" or source["rights"] == "restricted":
                result = instructions(source)
            elif args.artifact not in source["public_artifacts"]:
                raise ValueError("requested artifact is not eligible for public output")
            else:
                result = {key: source[key] for key in PUBLIC_SOURCE_FIELDS if key in source}
                if args.source_id == "cpi-ca-all":
                    result.update(cpi_metadata(args.cpi_metadata, args.cpi_keys, source, calendar["development"]))
        elif args.artifact == "instructions":
            result = {"sources": [instructions(source) for source in sources.values()]}
        else:
            cpi_metadata(args.cpi_metadata, args.cpi_keys, sources["cpi-ca-all"], calendar["development"])
            result = {
                "metadata_checked_date": catalog["metadata_checked_date"],
                "coverage_basis": "publisher cube range; individual observation or release-vintage coverage unverified",
                "cpi_development_status": "keys_verified_values_discarded",
                "sources": [
                    {"source_id": source["source_id"], "gap": source["gap"],
                     **{split: coverage(source, years) for split, years in calendar.items()}}
                    for source in sources.values() if source["rights"] != "restricted"
                ] + [instructions(source) for source in sources.values() if source["rights"] == "restricted"],
            }
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(1, f"Invalid evidence catalog: {exc}\n")


if __name__ == "__main__":
    main()
