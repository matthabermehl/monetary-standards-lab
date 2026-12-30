"""Capture bounded federal and provincial fiscal accounts, outside the repository."""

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
    "training": {9: ("1997-01-01", "2013-10-01")},
    "retrospective": {9: ("2014-01-01", "2019-07-01")},
}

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


SERIES = (
    Series('federal_balance', 36100477, (1, 1, 2, 146),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'General governments surplus or deficit'), 62425697, 9, 6, 81, 1, 4),
    Series('federal_bonds_book', 36100580, (1, 29, 2, 62),
           ('Canada', 'Federal general government', 'Book value', 'Government of Canada bonds'), 62695245, 9, 6, 81, 1, 1),
    Series('federal_bonds_market', 36100580, (1, 29, 1, 62),
           ('Canada', 'Federal general government', 'Market value', 'Government of Canada bonds'), 62695160, 9, 6, 81, 1, 1),
    Series('federal_capital_acquisition', 36100477, (1, 1, 2, 148),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Less: non-financial capital acquisition'), 62425699, 9, 6, 81, 1, 4),
    Series('federal_capital_transfers', 36100477, (1, 1, 2, 132),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Capital transfers'), 62425684, 9, 6, 81, 1, 4),
    Series('federal_debt_securities_book', 36100580, (1, 29, 2, 55),
           ('Canada', 'Federal general government', 'Book value', 'Debt securities'), 62695238, 9, 6, 81, 1, 1),
    Series('federal_debt_securities_market', 36100580, (1, 29, 1, 55),
           ('Canada', 'Federal general government', 'Market value', 'Debt securities'), 62695153, 9, 6, 81, 1, 1),
    Series('federal_depreciation', 36100477, (1, 1, 2, 147),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Plus: consumption of fixed capital'), 62425698, 9, 6, 81, 1, 4),
    Series('federal_expenditure', 36100477, (1, 1, 2, 69),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'General governments expenditure'), 62425630, 9, 6, 81, 1, 4),
    Series('federal_final_expenditure', 36100477, (1, 1, 2, 70),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Final expenditure on goods and services'), 62425631, 9, 6, 81, 1, 4),
    Series('federal_fixed_assets_book', 36100580, (1, 29, 2, 107),
           ('Canada', 'Federal general government', 'Book value', 'Fixed assets'), 1290927168, 9, 6, 81, 1, 1),
    Series('federal_fixed_assets_market', 36100580, (1, 29, 1, 107),
           ('Canada', 'Federal general government', 'Market value', 'Fixed assets'), 1290927153, 9, 6, 81, 1, 1),
    Series('federal_fixed_capital', 36100477, (1, 1, 2, 149),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Fixed capital'), 62425700, 9, 6, 81, 1, 4),
    Series('federal_government_transfers', 36100477, (1, 1, 2, 107),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Current transfers to general governments'), 62425661, 9, 6, 81, 1, 4),
    Series('federal_household_transfers', 36100477, (1, 1, 2, 83),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Current transfers to households'), 62425639, 9, 6, 81, 1, 4),
    Series('federal_income_taxes', 36100477, (1, 1, 2, 2),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Taxes on incomes'), 62425573, 9, 6, 81, 1, 4),
    Series('federal_interest', 36100477, (1, 1, 2, 145),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Interest on debt'), 62425696, 9, 6, 81, 1, 4),
    Series('federal_net_lending', 36100477, (1, 1, 2, 153),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Equals: net lending or net borrowing'), 62425704, 9, 6, 81, 1, 4),
    Series('federal_production_taxes', 36100477, (1, 1, 2, 11),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'Taxes on production and imports'), 62425582, 9, 6, 81, 1, 4),
    Series('federal_provincial_grants_paid', 36100477, (1, 1, 2, 109),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'To provincial and territorial general governments'), 62425662, 9, 6, 81, 1, 4),
    Series('federal_revenue', 36100477, (1, 1, 2, 1),
           ('Canada', 'Seasonally adjusted at annual rates', 'Federal general government', 'General governments revenue'), 62425572, 9, 6, 81, 1, 4),
    Series('federal_short_term_paper_book', 36100580, (1, 29, 2, 57),
           ('Canada', 'Federal general government', 'Book value', 'Government of Canada short-term paper'), 62695240, 9, 6, 81, 1, 1),
    Series('federal_short_term_paper_market', 36100580, (1, 29, 1, 57),
           ('Canada', 'Federal general government', 'Market value', 'Government of Canada short-term paper'), 62695155, 9, 6, 81, 1, 1),
    Series('federal_total_liabilities_book', 36100580, (1, 29, 2, 50),
           ('Canada', 'Federal general government', 'Book value', 'Total financial liabilities'), 62695233, 9, 6, 81, 1, 1),
    Series('federal_total_liabilities_market', 36100580, (1, 29, 1, 50),
           ('Canada', 'Federal general government', 'Market value', 'Total financial liabilities'), 62695148, 9, 6, 81, 1, 1),
    Series('provincial_balance', 36100477, (1, 1, 3, 146),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'General governments surplus or deficit'), 62425754, 9, 6, 81, 1, 4),
    Series('provincial_bonds_book', 36100580, (1, 31, 2, 63),
           ('Canada', 'Provincial and territorial general governments', 'Book value', 'Provincial and territorial government bonds'), 62695586, 9, 6, 81, 1, 1),
    Series('provincial_bonds_market', 36100580, (1, 31, 1, 63),
           ('Canada', 'Provincial and territorial general governments', 'Market value', 'Provincial and territorial government bonds'), 62695501, 9, 6, 81, 1, 1),
    Series('provincial_capital_acquisition', 36100477, (1, 1, 3, 148),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Less: non-financial capital acquisition'), 62425756, 9, 6, 81, 1, 4),
    Series('provincial_capital_transfers', 36100477, (1, 1, 3, 132),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Capital transfers'), 62425744, 9, 6, 81, 1, 4),
    Series('provincial_debt_securities_book', 36100580, (1, 31, 2, 55),
           ('Canada', 'Provincial and territorial general governments', 'Book value', 'Debt securities'), 62695578, 9, 6, 81, 1, 1),
    Series('provincial_debt_securities_market', 36100580, (1, 31, 1, 55),
           ('Canada', 'Provincial and territorial general governments', 'Market value', 'Debt securities'), 62695493, 9, 6, 81, 1, 1),
    Series('provincial_depreciation', 36100477, (1, 1, 3, 147),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Plus: consumption of fixed capital'), 62425755, 9, 6, 81, 1, 4),
    Series('provincial_expenditure', 36100477, (1, 1, 3, 69),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'General governments expenditure'), 62425732, 9, 6, 81, 1, 4),
    Series('provincial_federal_grants_received', 36100477, (1, 1, 3, 43),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'From federal general government'), 62425719, 9, 6, 81, 1, 4),
    Series('provincial_final_expenditure', 36100477, (1, 1, 3, 70),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Final expenditure on goods and services'), 62425733, 9, 6, 81, 1, 4),
    Series('provincial_fixed_assets_book', 36100580, (1, 31, 2, 107),
           ('Canada', 'Provincial and territorial general governments', 'Book value', 'Fixed assets'), 1290927228, 9, 6, 81, 1, 1),
    Series('provincial_fixed_assets_market', 36100580, (1, 31, 1, 107),
           ('Canada', 'Provincial and territorial general governments', 'Market value', 'Fixed assets'), 1290927213, 9, 6, 81, 1, 1),
    Series('provincial_fixed_capital', 36100477, (1, 1, 3, 149),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Fixed capital'), 62425757, 9, 6, 81, 1, 4),
    Series('provincial_government_transfers', 36100477, (1, 1, 3, 107),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Current transfers to general governments'), 62425739, 9, 6, 81, 1, 4),
    Series('provincial_household_transfers', 36100477, (1, 1, 3, 83),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Current transfers to households'), 62425734, 9, 6, 81, 1, 4),
    Series('provincial_income_taxes', 36100477, (1, 1, 3, 2),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Taxes on incomes'), 62425706, 9, 6, 81, 1, 4),
    Series('provincial_interest', 36100477, (1, 1, 3, 145),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Interest on debt'), 62425753, 9, 6, 81, 1, 4),
    Series('provincial_net_lending', 36100477, (1, 1, 3, 153),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Equals: net lending or net borrowing'), 62425760, 9, 6, 81, 1, 4),
    Series('provincial_production_taxes', 36100477, (1, 1, 3, 11),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'Taxes on production and imports'), 62425713, 9, 6, 81, 1, 4),
    Series('provincial_revenue', 36100477, (1, 1, 3, 1),
           ('Canada', 'Seasonally adjusted at annual rates', 'Provincial and territorial general governments', 'General governments revenue'), 62425705, 9, 6, 81, 1, 4),
    Series('provincial_short_term_paper_book', 36100580, (1, 31, 2, 58),
           ('Canada', 'Provincial and territorial general governments', 'Book value', 'Other short-term paper'), 62695581, 9, 6, 81, 1, 1),
    Series('provincial_short_term_paper_market', 36100580, (1, 31, 1, 58),
           ('Canada', 'Provincial and territorial general governments', 'Market value', 'Other short-term paper'), 62695496, 9, 6, 81, 1, 1),
    Series('provincial_total_liabilities_book', 36100580, (1, 31, 2, 50),
           ('Canada', 'Provincial and territorial general governments', 'Book value', 'Total financial liabilities'), 62695573, 9, 6, 81, 1, 1),
    Series('provincial_total_liabilities_market', 36100580, (1, 31, 1, 50),
           ('Canada', 'Provincial and territorial general governments', 'Market value', 'Total financial liabilities'), 62695488, 9, 6, 81, 1, 1),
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


def validate_accounts(values):
    """Verify published flow identities and bilateral current-grant cancellation.

    These are accounts identities, not a claim that government tiers exhaust the
    consolidated Canadian general-government sector. Stocks retain all issuer
    liabilities, including holdings by another government tier.
    """
    for level in ("federal", "provincial"):
        for period in values[level + "_revenue"]:
            def value(name):
                return values[level + "_" + name][period]
            if value("revenue") - value("expenditure") != value("balance"):
                raise ValueError(f"fiscal balance identity failed: {level} {period}")
            if (value("balance") + value("depreciation") - value("capital_acquisition")
                    != value("net_lending")):
                raise ValueError(f"net lending identity failed: {level} {period}")
    if values["federal_provincial_grants_paid"] != values["provincial_federal_grants_received"]:
        raise ValueError("bilateral current grants do not cancel")


def validate_split(payloads, split):
    result = {}
    for name, frequency in zip(observation_requests(split), WINDOWS[split], strict=True):
        result.update(parse_observations(payloads[name], frequency=frequency, bounds=WINDOWS[split][frequency]))
    validate_accounts(result)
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
            print(f"{split}: {len(values)} series, {counts.get(12, 0)} annual and {counts[9]} quarterly rows")
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Invalid government source inputs: {exc}")


if __name__ == "__main__":
    main()
