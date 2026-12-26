"""Report publisher metadata and proposed evidence gaps without acquiring values."""
import argparse
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from capture_cpi_keys import DEVELOPMENT_URL, development_dates

CATALOG = Path(__file__).resolve().parent
STUDY = CATALOG.parents[1] / "protocol" / "study.json"
ARTIFACTS = {"metadata", "instructions"}
RIGHTS = {"open_with_conditions", "terms_apply", "restricted", "unresolved"}
TABLE_ID = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}-01")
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


def public_artifact(source, requested):
    rights = source.get("rights")
    allowed = source.get("public_artifacts")
    if not isinstance(rights, str) or rights not in RIGHTS:
        raise ValueError("invalid source rights")
    if (not isinstance(allowed, list)
            or any(not isinstance(item, str) or item not in ARTIFACTS for item in allowed)
            or len(set(allowed)) != len(allowed)):
        raise ValueError("invalid source rights or public artifact policy")
    # The restricted-source response remains an access-instructions fallback.
    effective = "instructions" if rights == "restricted" else requested
    return effective if effective in allowed else None


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def is_https_url(value):
    if not has_text(value):
        return False
    url = urlsplit(value)
    return url.scheme == "https" and bool(url.hostname)


def has_digest(source, field):
    value = source.get(field)
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def validate_source(source):
    source_id = source["source_id"]
    if not all(has_text(source.get(key)) for key in ("source_id", "parameter_role", "gap")):
        raise ValueError("missing or invalid source identity, parameter role or gap description")
    for key in (*PUBLIC_SOURCE_FIELDS, "instructions"):
        if key not in source or key in {"public_artifacts", "frequency_code"}:
            continue
        if source[key] is None and source["rights"] == "unresolved" and key in {"publisher", "url", "terms"}:
            continue
        if not has_text(source[key]):
            raise ValueError(f"invalid text field {key}")
    if source["rights"] != "unresolved":
        if (not all(has_text(source.get(key)) for key in ("publisher", "publisher_id"))
                or not all(is_https_url(source.get(key)) for key in ("url", "terms"))):
            raise ValueError(f"missing or invalid source provenance for {source_id}")
    if source["rights"] == "restricted" and not has_text(source.get("instructions")):
        raise ValueError(f"missing access instructions for {source_id}")

    resolution = source.get("series_resolution")
    publisher_id = source.get("publisher_id")
    is_table = isinstance(publisher_id, str) and TABLE_ID.fullmatch(publisher_id)
    has_cube_fields = any(field in source for field in ("cube_start", "cube_end", "cube_release",
                                                         "frequency_code", "wds_response_sha256"))
    if resolution is not None or is_table or has_cube_fields:
        table_root = "https://www150.statcan.gc.ca/n1/en/catalogue/"
        if (not is_table or source.get("publisher") != "Statistics Canada"
                or source.get("url") != table_root + publisher_id.replace("-", "")
                or not has_digest(source, "wds_response_sha256")
                or resolution not in {"table_only", "verified_vector"}
                or not all(has_text(source.get(key)) for key in ("cube_start", "cube_end", "cube_release"))
                or type(source.get("frequency_code")) is not int
                or source["frequency_code"] not in {6, 9, 12}):
            raise ValueError(f"missing or inconsistent WDS table provenance or identity for {source_id}")
        cube_range(source)
        datetime.fromisoformat(source["cube_release"])

    if source_id == "policy-rate" or publisher_id == "V39079":
        if (publisher_id != "V39079" or source.get("publisher") != "Bank of Canada"
                or source.get("url") != "https://www.bankofcanada.ca/valet/series/V39079/json"
                or not has_digest(source, "metadata_response_sha256")):
            raise ValueError("missing or inconsistent V39079 provenance or identity")
        if (source.get("unit"), source.get("frequency")) != ("Percent", "Business daily"):
            raise ValueError("unexpected V39079 unit or frequency")


def cpi_metadata(path, keys_path, source, development_years):
    meta = read(path)
    provenance = ("cube_url", "series_url", "unit_reference", "cube_release", "retrieved_utc")
    if (not all(has_text(meta.get(key)) for key in provenance)
            or not all(is_https_url(meta.get(key)) for key in ("cube_url", "series_url", "unit_reference"))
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
    publisher_id = f"{meta['product_id'][:2]}-{meta['product_id'][2:4]}-{meta['product_id'][4:]}-01"
    if (source.get("publisher_id") != publisher_id or source.get("publisher") != meta["publisher"]
            or source.get("series_resolution") != "verified_vector"
            or source.get("url") != meta["unit_reference"]):
        raise ValueError("CPI catalog and publisher metadata disagree on series identity")
    unit = (meta.get("unit"), meta.get("member_uom_code"), meta.get("scalar_factor_code"),
            meta.get("frequency_code"), meta.get("seasonal_basis"))
    if unit != ("index (2002=100)", 17, 0, 6, "unadjusted"):
        raise ValueError("unexpected CPI unit, scale, frequency or seasonal basis")
    if "unit" in source and source["unit"] != meta["unit"]:
        raise ValueError("CPI catalog and publisher metadata disagree on unit")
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
    prompt = source.get("instructions") or source["gap"]
    if not source.get("instructions") and source.get("url"):
        prompt = f"Start at {source['url']}. {prompt}"
    return {"source_id": source["source_id"], "access": source["rights"], "instructions": prompt}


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
        if args.artifact not in ARTIFACTS:
            raise ValueError("requested artifact is not eligible for public output")
        if args.source_id and args.source_id not in sources:
            raise ValueError("unknown source ID")
        selected = [sources[args.source_id]] if args.source_id else sources.values()
        entries = []
        cpi_development_verified = False
        for source in selected:
            artifact = public_artifact(source, args.artifact)
            if artifact is None:
                if args.source_id:
                    raise ValueError("requested artifact is not eligible for public output")
                continue
            validate_source(source)
            cpi = None
            if source["source_id"] == "cpi-ca-all" and source["rights"] != "restricted":
                cpi = cpi_metadata(args.cpi_metadata, args.cpi_keys, source, calendar["development"])
                cpi_development_verified = artifact == "metadata"
            if artifact == "instructions":
                entry = instructions(source)
            elif args.source_id:
                entry = {key: source[key] for key in PUBLIC_SOURCE_FIELDS if key in source}
                if cpi is not None:
                    entry.update(cpi)
            else:
                entry = {"source_id": source["source_id"], "gap": source["gap"],
                         **{split: coverage(source, years) for split, years in calendar.items()}}
            entries.append(entry)

        if args.source_id:
            result = entries[0]
        elif args.artifact == "instructions":
            result = {"sources": entries}
        else:
            checked_date = catalog.get("metadata_checked_date")
            if not has_text(checked_date):
                raise ValueError("invalid catalog metadata checked date")
            date.fromisoformat(checked_date)
            result = {
                "metadata_checked_date": checked_date,
                "coverage_basis": "publisher cube range; individual observation or release-vintage coverage unverified",
                "sources": entries,
            }
            if cpi_development_verified:
                result["cpi_development_status"] = "keys_verified_values_discarded"
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(1, f"Invalid evidence catalog: {exc}\n")


if __name__ == "__main__":
    main()
