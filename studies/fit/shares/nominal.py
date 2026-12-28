"""Replay a private capture of Canada's November 2014 nominal expenditure shares."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique, wds_objects
from studies.fit.canada.panel import ANNUAL, VINTAGE, Spec, english_date, observations, periods, quarter

RELEASE = "2014-11-28"
PERIODS = periods(count=71)
SERIES = {
    key: Spec(VINTAGE, (1, 2, 1, member, 9),
              ("Canada", "Current prices", ANNUAL, label, english_date(RELEASE)), vector=vector)
    for key, member, label, vector in (
        ("household_consumption", 2, "Household final consumption expenditure", 98200706),
        ("fixed_investment", 10, "Gross fixed capital formation", 98200794),
        ("government_consumption", 9, "General governments final consumption expenditure", 98200783),
        ("gdp", 30, "Gross domestic product at market prices", 98201014),
    )
}
VECTOR_IDS = ",".join(str(spec.vector) for spec in SERIES.values())
REQUESTS = {
    "cube": ("getCubeMetadata", [{"productId": VINTAGE}]),
    "vectors": ("getSeriesInfoFromCubePidCoord", [
        {"productId": VINTAGE, "coordinate": coordinate(spec.members)} for spec in SERIES.values()
    ]),
    "levels": (f"getDataFromVectorByReferencePeriodRange?vectorIds={VECTOR_IDS}"
               f"&startRefPeriod={PERIODS[0]}&endReferencePeriod={PERIODS[-1]}", None),
}


def _objects(directory, manifest, name, live):
    method, body = REQUESTS[name]
    url = WDS + method
    path = directory / f"{name}.json"
    if live:
        command = ["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                   "--max-time", "45", "--max-filesize", "5000000", url]
        if body is not None:
            command.extend(["-H", "Content-Type: application/json", "--data", json.dumps(body)])
        raw = subprocess.check_output(command)
        path.write_bytes(raw)
    else:
        raw = path.read_bytes()
    identity = dict(url=url, body=body, sha256=sha256(raw).hexdigest())
    if live:
        manifest[name] = identity | {"retrieved_utc": datetime.now(timezone.utc).isoformat()}
    elif any(manifest[name][key] != value for key, value in identity.items()):
        raise ValueError(f"changed input or request for {name}")
    payload = json.loads(raw, parse_float=Decimal)
    return list(wds_objects(payload if isinstance(payload, list) else [payload]))


def _levels(directory, manifest, live=False):
    cubes = _objects(directory, manifest, "cube", live)
    series = _objects(directory, manifest, "vectors", live)
    if len(cubes) != 1 or len(series) != len(SERIES):
        raise ValueError("unexpected number of publisher metadata entries")
    for key, spec in SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, "CAD at current prices"), cubes, series)

    objects = _objects(directory, manifest, "levels", live)
    if len(objects) != len(SERIES):
        raise ValueError("unexpected number of publisher series")
    levels = {}
    for key, spec in SERIES.items():
        obj = unique(objects, lambda row: row["vectorId"] == spec.vector)
        if (obj["productId"], obj["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError("unexpected WDS series")
        levels[key] = observations(spec, obj["vectorDataPoint"], PERIODS)
    return levels


def capture(directory):
    """Acquire only the fixed historical slice and save the responses outside Git."""
    if directory.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("choose a cache outside the repository")
    directory.mkdir(mode=0o700, exist_ok=False)
    manifest = {}
    _levels(directory, manifest, live=True)
    (directory / "capture.json").write_text(json.dumps(manifest, indent=2) + "\n")


def summary(directory):
    """Return a JSON-serializable summary of shares as fractions, without network access."""
    manifest = json.loads((directory / "capture.json").read_text())
    levels = _levels(directory, manifest)
    gdp = levels.pop("gdp")
    shares = []
    for period in PERIODS:
        row = {key: values[period] / gdp[period] for key, values in levels.items()}
        row["residual"] = (gdp[period] - sum(values[period] for values in levels.values())) / gdp[period]
        shares.append(row)
    return {
        "release": RELEASE,
        "first_quarter": quarter(PERIODS[0]),
        "last_quarter": quarter(PERIODS[-1]),
        "quarters": len(PERIODS),
        "table": "36-10-0431",
        "opening": {key: float(value) for key, value in shares[0].items()},
        "closing": {key: float(value) for key, value in shares[-1].items()},
        "mean": {key: float(sum(row[key] for row in shares) / len(shares)) for key in shares[0]},
        "vectors": {key: spec.vector for key, spec in SERIES.items()},
        "sources": {name: {key: manifest[name][key] for key in ("sha256", "retrieved_utc")}
                    for name in REQUESTS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--live", action="store_true", help="create a new private capture")
    args = parser.parse_args()
    if args.live:
        capture(args.cache)
    print(json.dumps(summary(args.cache), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
