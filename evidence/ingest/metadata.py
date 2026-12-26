"""Resolve the baseline series using publisher metadata endpoints only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
WDS = "https://www150.statcan.gc.ca/t1/wds/rest/"
VALET = "https://www.bankofcanada.ca/valet/series/V39079/json"
# Member labels are in dimension order. Codes and vectors identify those exact series.
WDS_SERIES = (
    ("cpi", 18100004, 41690973, (2, 2), ("Canada", "All-items"), 6, 0, 17,
     "index (2002=100)"),
    ("gdp", 36100104, 62305783, (1, 2, 1, 30),
     ("Canada", "Current prices", "Seasonally adjusted at annual rates",
      "Gross domestic product at market prices"), 9, 6, 81, "CAD at current prices"),
    ("gdp_real", 36100104, 62305752, (1, 1, 1, 30),
     ("Canada", "Chained (2017) dollars", "Seasonally adjusted at annual rates",
      "Gross domestic product at market prices"), 9, 6, 81, "chained 2017 CAD"),
    ("unemployment", 14100287, 2062815, (1, 7, 1, 1, 1, 1),
     ("Canada", "Unemployment rate", "Total - Gender", "15 years and over",
      "Estimate", "Seasonally adjusted"), 6, 0, 239, "percent"),
)


def coordinate(ids):
    return ".".join(str(n) for n in (*ids, *((0,) * (10 - len(ids)))))


def request_metadata(url, body=None):
    command = ["curl", "--fail", "--silent", "--show-error", "--max-time", "20", url]
    if body is not None:
        command.extend(["--header", "Content-Type: application/json", "--data", json.dumps(body)])
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise ValueError(f"publisher metadata request failed for {url}")
    raw = result.stdout
    provenance = {
        "url": url,
        "method": "GET" if body is None else "POST",
        "body_sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return json.loads(raw), provenance


def wds_objects(payload):
    for entry in payload:
        if entry["status"] != "SUCCESS" or entry["object"]["responseStatusCode"] != 0:
            raise ValueError("WDS metadata request returned an unsuccessful entry")
        yield entry["object"]


def unique(items, match):
    matches = [item for item in items if match(item)]
    if len(matches) != 1:
        raise ValueError("expected exactly one matching publisher metadata entry")
    return matches[0]


def resolve_wds(spec, cubes, series):
    key, pid, vector, ids, labels, frequency, scale, uom, unit = spec
    cube = unique(cubes, lambda obj: int(obj["productId"]) == pid)
    observed_labels = []
    dimensions = sorted(cube["dimension"], key=lambda item: item["dimensionPositionId"])
    for dimension, member_id in zip(dimensions, ids, strict=True):
        member = unique(dimension["member"], lambda item: item["memberId"] == member_id)
        observed_labels.append(member["memberNameEn"])
    if tuple(observed_labels) != labels or cube["frequencyCode"] != frequency:
        raise ValueError(f"WDS cube member labels or frequency changed for {key}")
    coord = coordinate(ids)
    data = unique(series, lambda row: int(row["productId"]) == pid and row["coordinate"] == coord)
    fields = ("vectorId", "frequencyCode", "scalarFactorCode", "memberUomCode", "terminated")
    if tuple(data[field] for field in fields) != (vector, frequency, scale, uom, 0):
        raise ValueError(f"WDS series identity or unit changed for {key}")
    if tuple(part.strip() for part in data["SeriesTitleEn"].split(";")) != labels:
        raise ValueError(f"WDS series labels changed for {key}")
    return {
        "measure": key, "publisher": "Statistics Canada", "product_id": pid,
        "coordinate": coord, "vector": vector, "member_labels": observed_labels,
        "frequency_code": frequency, "scalar_factor_code": scale, "publisher_unit_code": uom,
        "unit": unit, "cube_release_local_time": cube["releaseTime"],
    }


def retrieve():
    cube_query = [{"productId": pid} for pid in sorted({spec[1] for spec in WDS_SERIES})]
    series_query = [{"productId": spec[1], "coordinate": coordinate(spec[3])} for spec in WDS_SERIES]
    cubes, cube_request = request_metadata(WDS + "getCubeMetadata", cube_query)
    vectors, vector_request = request_metadata(WDS + "getSeriesInfoFromCubePidCoord", series_query)
    policy, policy_request = request_metadata(VALET)
    cubes, vectors = list(wds_objects(cubes)), list(wds_objects(vectors))
    result = [resolve_wds(spec, cubes, vectors) for spec in WDS_SERIES]
    details = policy["seriesDetails"]
    if (details["name"], details["label"], details["metadata"]["frequency"],
        details["metadata"]["unit"]) != (
            "V39079", "Target for the overnight rate (business daily)", "Business daily", "Percent"):
        raise ValueError("Valet policy series identity, frequency or unit changed")
    result.append({
        "measure": "policy", "publisher": "Bank of Canada", "series_id": details["name"],
        "label": details["label"], "frequency": details["metadata"]["frequency"],
        "unit": details["metadata"]["unit"],
    })
    return {
        "data_class": "publisher_metadata", "series": result,
        "requests": [cube_request, vector_request, policy_request],
    }


def validate_snapshot(snapshot):
    if snapshot["data_class"] != "publisher_metadata":
        raise ValueError("invalid publisher metadata snapshot classification")
    entries = snapshot["series"]
    for spec in WDS_SERIES:
        key, pid, vector, ids, labels, frequency, scale, uom, unit = spec
        row = unique(entries, lambda item: item["measure"] == key)
        fields = ("product_id", "vector", "coordinate", "member_labels", "frequency_code",
                  "scalar_factor_code", "publisher_unit_code", "unit")
        if tuple(row[field] for field in fields) != (
            pid, vector, coordinate(ids), list(labels), frequency, scale, uom, unit
        ):
            raise ValueError(f"unexpected snapshot identity or unit for {key}")
    policy = unique(entries, lambda row: row["measure"] == "policy")
    if (policy["series_id"], policy["frequency"], policy["unit"]) != ("V39079", "Business daily", "Percent"):
        raise ValueError("unexpected policy snapshot identity, frequency or unit")
    expected_urls = {WDS + "getCubeMetadata", WDS + "getSeriesInfoFromCubePidCoord", VALET}
    for url in expected_urls:
        source = unique(snapshot["requests"], lambda request: request["url"] == url)
        if (not re.fullmatch(r"[0-9a-f]{64}", source["body_sha256"])
                or datetime.fromisoformat(source["retrieved_at"]).utcoffset() is None):
            raise ValueError("missing metadata capture provenance")
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--live", action="store_true")
    group.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    try:
        result = retrieve() if args.live else json.loads((HERE / "metadata-snapshot.json").read_text())
        print(json.dumps(validate_snapshot(result), indent=2))
    except (ValueError, KeyError, OSError, TypeError) as exc:
        sys.exit(f"Invalid metadata: {exc}")


if __name__ == "__main__":
    main()
