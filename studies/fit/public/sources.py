"""Capture and validate bounded Statistics Canada inputs for the public economy study."""

import argparse
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlencode

WDS = "https://www150.statcan.gc.ca/t1/wds/rest/"
REPOSITORY = Path(__file__).resolve().parents[3]
# Inclusive reference-date bounds, by WDS frequency code.
WINDOWS = {
    "training": {12: ("1997-01-01", "2013-01-01"), 9: ("1997-01-01", "2013-10-01")},
    "retrospective": {12: ("2014-01-01", "2018-01-01"), 9: ("2014-01-01", "2019-07-01")},
}
ANNUAL_LABOUR = 36100480
ADMIN_WAGES = 36100489
EXPENDITURE = 36100104
FISCAL = 36100477
DEBT = 36100467
DEBT_RATIOS = 38100237
SAAR = "Seasonally adjusted at annual rates"


@dataclass(frozen=True)
class Series:
    name: str
    pid: int
    ids: tuple[int, ...]
    labels: tuple[str, ...]
    vector: int
    frequency: int
    scale: int
    uom: int
    multiplier: int
    divisor: int = 1

    @property
    def coordinate(self):
        return ".".join(map(str, self.ids + (0,) * (10 - len(self.ids))))


LABOUR_MEASURES = (
    ("jobs", 1, "Total number of jobs", 190, 1),
    ("hours", 2, "Hours worked for all jobs", 153, 1000),
    ("compensation", 4, "Total compensation for all jobs", 284, 1000),
    ("nominal_value_added", 5, "Nominal value added", 284, 1000),
    ("real_value_added", 6, "Real value added", 445, 1000),
)
LABOUR_SECTORS = (
    ("economy", 1, "All industries", (111382180, 111382502, 111383146, 111383468, 111383790)),
    ("business", 2, "Business sector industries", (111382181, 111382503, 111383147, 111383469, 111383791)),
    ("nonbusiness", 297, "Non-business sector industries", (111382476, 111382798, 111383442, 111383764, 111384086)),
    ("government", 307, "Government sector", (111382486, 111382808, 111383452, 111383774, 111384096)),
    ("education", 308, "Government educational services", (111382487, 111382809, 111383453, 111383775, 111384097)),
    ("health", 313, "Government health services", (111382492, 111382814, 111383458, 111383780, 111384102)),
    ("federal", 316, "Federal government services", (111382495, 111382817, 111383461, 111383783, 111384105)),
    ("provincial", 319, "Provincial and territorial government services", (111382498, 111382820, 111383464, 111383786, 111384108)),
    ("local", 320, "Local, municipal and Indigenous government services", (111382499, 111382821, 111383465, 111383787, 111384109)),
)
EXPENDITURE_MEASURES = (
    ("government_consumption", 9, "General governments final consumption expenditure", 62305762, 62305731),
    ("government_investment", 18, "General governments gross fixed capital formation", 62305771, 62305740),
    ("gdp", 30, "Gross domestic product at market prices", 62305783, 62305752),
)
FISCAL_LEVELS = {
    1: "General governments", 2: "Federal general government", 4: "Local general governments",
    6: "Canada Pension Plan", 7: "Quebec Pension Plan",
}
FISCAL_MEASURES = (
    ("revenue", 1, 1, "General governments revenue", 62425528),
    ("expenditure", 1, 69, "General governments expenditure", 62425550),
    ("transfers", 1, 83, "Current transfers to households", 62425552),
    ("family_allowance", 2, 84, "Family and youth allowances", 62425640),
    ("child_benefit", 2, 158, "Canada Child Benefit", 110565452),
    ("child_tax_benefit", 2, 85, "Child Tax Benefit", 62425641),
    ("childcare_benefit", 2, 86, "Universal Childcare Benefit", 62425642),
    ("child_tax_credit", 2, 87, "Child Tax Credit", 62425643),
    ("ei", 2, 88, "Employment Insurance benefits", 62425644),
    ("oas", 2, 89, "Old age security", 62425645),
    ("social_assistance_local", 4, 97, "Social assistance", 62425807),
    ("cpp", 6, 83, "Current transfers to households", 62425902),
    ("qpp", 7, 83, "Current transfers to households", 62425910),
    ("debt_interest", 1, 145, "Interest on debt", 62425563),
    ("balance", 1, 146, "General governments surplus or deficit", 62425564),
    ("depreciation", 1, 147, "Plus: consumption of fixed capital", 62425565),
    ("net_lending", 1, 153, "Equals: net lending or net borrowing", 62425571),
)

SERIES = (
    *(Series(f"{sector}_{measure}", ANNUAL_LABOUR, (1, mid, sid),
             ("Canada", label, sector_label), vector, 12, 0, uom, multiplier)
      for sector, sid, sector_label, vectors in LABOUR_SECTORS
      for (measure, mid, label, uom, multiplier), vector in zip(LABOUR_MEASURES, vectors, strict=True)),
    *(Series(f"{measure}_{basis}", EXPENDITURE, (1, bid, 1, mid), ("Canada", price, SAAR, label),
             vector, 9, 6, 81, 1, 4)
      for measure, mid, label, nominal, real in EXPENDITURE_MEASURES
      for basis, bid, price, vector in (("nominal", 2, "Current prices", nominal),
                                       ("real", 1, "Chained (2017) dollars", real))),
    *(Series(f"government_{name}", FISCAL, (1, 1, level, mid),
             ("Canada", SAAR, FISCAL_LEVELS[level], label), vector, 9, 6, 81, 1, 4)
      for name, level, mid, label, vector in FISCAL_MEASURES),
    Series("government_gross_debt", DEBT, (1, 1), ("Canada", "Debt"), 111463452, 9, 6, 81, 1),
    Series("government_gross_debt_percent_gdp", DEBT_RATIOS, (1, 1),
           ("Canada", "General government gross debt to gross domestic product (GDP)"), 62698056, 9, 0, 239, 1),
    Series("government_net_liabilities_percent_gdp", DEBT_RATIOS, (1, 4),
           ("Canada", "General government net financial liabilities to gross domestic product (GDP)"), 62698059, 9, 0, 239, 1),
    Series("government_admin_wages", ADMIN_WAGES, (1, 16, 288),
           ("Canada", "Wages and Salaries", "Public administration"), 1304571980, 12, 0, 284, 1000),
    Series("government_admin_paid_compensation", ADMIN_WAGES, (1, 11, 288),
           ("Canada", "Compensation of paid workers", "Public administration"), 65524990, 12, 0, 284, 1000),
)


def objects(payload, key):
    """Index successful publisher objects and reject duplicate returned identities."""
    result = {}
    for entry in payload:
        obj = entry["object"]
        if entry["status"] != "SUCCESS" or obj["responseStatusCode"] != 0:
            raise ValueError("unsuccessful WDS response")
        identity = key(obj)
        if identity in result:
            raise ValueError(f"duplicate WDS response for {identity}")
        result[identity] = obj
    return result


def series_identity(row):
    return int(row["productId"]), row["coordinate"]


def validate_metadata(cube_payload, vector_payload):
    cubes = objects(cube_payload, lambda row: int(row["productId"]))
    vectors = objects(vector_payload, series_identity)
    if cubes.keys() != {spec.pid for spec in SERIES} or vectors.keys() != {
        (spec.pid, spec.coordinate) for spec in SERIES
    }:
        raise ValueError("unexpected WDS metadata coverage")
    for spec in SERIES:
        cube = cubes[spec.pid]
        dimensions = sorted(cube["dimension"], key=lambda row: row["dimensionPositionId"])
        labels = []
        for dimension, mid in zip(dimensions, spec.ids, strict=True):
            matches = [member["memberNameEn"] for member in dimension["member"] if member["memberId"] == mid]
            if len(matches) != 1:
                raise ValueError(f"ambiguous cube member for {spec.name}")
            labels.append(matches[0])
        if tuple(labels) != spec.labels or cube["frequencyCode"] != spec.frequency:
            raise ValueError(f"unexpected cube labels or frequency for {spec.name}")
        row = vectors[(spec.pid, spec.coordinate)]
        fields = ("vectorId", "frequencyCode", "scalarFactorCode", "memberUomCode", "terminated")
        if tuple(row[field] for field in fields) != (spec.vector, spec.frequency, spec.scale, spec.uom, 0):
            raise ValueError(f"unexpected vector identity or units for {spec.name}")
        if tuple(label.strip() for label in row["SeriesTitleEn"].split(";")) != spec.labels:
            raise ValueError(f"unexpected vector labels for {spec.name}")


def expected_dates(bounds, frequency):
    start, end = map(date.fromisoformat, bounds)
    months = (1,) if frequency == 12 else (1, 4, 7, 10)
    return {day for year in range(start.year, end.year + 1) for month in months
            if start <= (day := date(year, month, 1)) <= end}


def _check_release(day, frequency, released, series):
    """WDS dates mark the first day of a month, quarter or year."""
    months = {6: 1, 9: 3, 12: 12}[frequency]
    final_month = day.month + months - 1
    end = date(day.year, final_month, monthrange(day.year, final_month)[1])
    if datetime.fromisoformat(released).date() < end:
        raise ValueError(f"invalid release chronology for {series}: {day}")


def parse_observations(payload, *, frequency, bounds):
    specs = {spec.vector: spec for spec in SERIES if spec.frequency == frequency}
    vectors = objects(payload, lambda row: row["vectorId"])
    if vectors.keys() != specs.keys():
        raise ValueError("unexpected WDS vector coverage")
    expected = expected_dates(bounds, frequency)
    result = {}
    for vector, spec in specs.items():
        obj = vectors[vector]
        if series_identity(obj) != (spec.pid, spec.coordinate):
            raise ValueError(f"unexpected observation identity for {spec.name}")
        values = {}
        seen = set()
        for row in obj["vectorDataPoint"]:
            day = date.fromisoformat(row["refPer"])
            if day not in expected or day in seen:
                raise ValueError(f"unexpected or duplicate reference period for {spec.name}: {day}")
            seen.add(day)
            raw_month = day.month if frequency == 12 else day.month + 2
            if (date.fromisoformat(row["refPerRaw"]) != day.replace(month=raw_month)
                    or row["refPer2"] or row["refPerRaw2"]):
                raise ValueError(f"unexpected raw reference period for {spec.name}: {day}")
            if (row["frequencyCode"], row["scalarFactorCode"], row["securityLevelCode"]) != (
                spec.frequency, spec.scale, 0
            ):
                raise ValueError(f"unexpected observation units or security for {spec.name}: {day}")
            _check_release(day, frequency, row["releaseTime"], spec.name)
            period = str(day.year) if frequency == 12 else f"{day.year}-Q{(day.month - 1) // 3 + 1}"
            if spec.name == "government_child_benefit" and day < date(2016, 7, 1):
                if row["statusCode"] != 1 or row["value"] is not None:
                    raise ValueError(f"unexpected pre-launch Canada Child Benefit value: {day}")
                values[period] = None
                continue
            if row["statusCode"] not in {0, 3, 4, 5, 6, 7} or type(row["value"]) not in {int, Decimal}:
                raise ValueError(f"unusable observation for {spec.name}: {day}")
            value = Decimal(row["value"])
            if not value.is_finite():
                raise ValueError(f"nonfinite observation for {spec.name}: {day}")
            values[period] = value * 10 ** spec.scale * spec.multiplier / spec.divisor
        if seen != expected:
            raise ValueError(f"incomplete reference-period coverage for {spec.name}")
        result[spec.name] = dict(sorted(values.items()))
    return result


def metadata_requests():
    return {
        "cubes": (WDS + "getCubeMetadata", [{"productId": pid} for pid in sorted({s.pid for s in SERIES})]),
        "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": s.pid, "coordinate": s.coordinate} for s in SERIES]),
    }


def observation_requests(split):
    requests = {}
    for frequency, bounds in WINDOWS[split].items():
        query = urlencode({
            "vectorIds": ",".join(str(spec.vector) for spec in SERIES if spec.frequency == frequency),
            "startRefPeriod": bounds[0],
            "endReferencePeriod": bounds[1],
        })
        name = f"{split}-{'annual' if frequency == 12 else 'quarterly'}"
        requests[name] = (WDS + "getDataFromVectorByReferencePeriodRange?" + query, None)
    return requests


def decode(raw):
    return json.loads(raw, parse_float=Decimal)


def download(url, body):
    command = ["curl", "--fail", "--silent", "--show-error", "--max-time", "60", url]
    if body is not None:
        command.extend(["--header", "Content-Type: application/json", "--data", json.dumps(body)])
    return subprocess.run(command, capture_output=True, check=True).stdout


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_split(payloads, split):
    result = {}
    for name, frequency in zip(observation_requests(split), WINDOWS[split], strict=True):
        result.update(parse_observations(payloads[name], frequency=frequency, bounds=WINDOWS[split][frequency]))
    return result


def capture(directory, *, splits):
    """Retrieve only the requested reference windows into a fresh external cache."""
    directory = Path(directory).resolve()
    if directory.is_relative_to(REPOSITORY):
        raise ValueError("source cache must be outside the repository")
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("select a fresh directory for a new capture")
    requests = metadata_requests()
    for split in splits:
        requests.update(observation_requests(split))
    raw, receipts = {}, {}
    for name, (url, body) in requests.items():
        raw[name] = download(url, body)
        receipts[name] = {
            "url": url, "body": body, "body_sha256": digest(raw[name]),
            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    payloads = {name: decode(data) for name, data in raw.items()}
    validate_metadata(payloads["cubes"], payloads["vectors"])
    for split in splits:
        validate_split(payloads, split)
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in raw.items():
        (directory / f"{name}.json").write_bytes(data)
    (directory / "capture.json").write_text(json.dumps({
        "data_class": "statcan_revised_reference_bounded",
        "requests": receipts,
    }, indent=2) + "\n", encoding="utf-8")


def load_inputs(directory, *, split="training"):
    """Return {series_name: {reference_period: Decimal or None}} for one study split."""
    directory = Path(directory)
    requests = metadata_requests() | observation_requests(split)
    manifest = json.loads((directory / "capture.json").read_bytes())
    if manifest["data_class"] != "statcan_revised_reference_bounded":
        raise ValueError("unexpected source cache classification")
    payloads = {}
    for name, (url, body) in requests.items():
        receipt = manifest["requests"][name]
        if receipt["url"] != url or receipt["body"] != body:
            raise ValueError(f"unexpected request identity for {name}")
        retrieved = datetime.fromisoformat(receipt["retrieved_at"])
        raw = (directory / f"{name}.json").read_bytes()
        if retrieved.utcoffset() is None or digest(raw) != receipt["body_sha256"]:
            raise ValueError(f"invalid capture provenance for {name}")
        payloads[name] = decode(raw)
    validate_metadata(payloads["cubes"], payloads["vectors"])
    return validate_split(payloads, split)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--split", choices=tuple(WINDOWS), action="append",
                        help="Repeat for both splits. Default is training.")
    parser.add_argument("--capture", action="store_true", help="Retrieve a fresh external cache before checking.")
    args = parser.parse_args()
    splits = tuple(dict.fromkeys(args.split or ["training"]))
    try:
        if args.capture:
            capture(args.directory, splits=splits)
        for split in splits:
            values = load_inputs(args.directory, split=split)
            counts = {frequency: sum(len(v) for s, v in values.items() if ("-Q" in next(iter(v))) == (frequency == 9))
                      for frequency in WINDOWS[split]}
            print(f"{split}: {len(values)} series, {counts[12]} annual and {counts[9]} quarterly rows")
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Invalid government source inputs: {exc}")


if __name__ == "__main__":
    main()
