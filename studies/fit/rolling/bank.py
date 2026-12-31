"""Replay bounded Bank of Canada quarterly staff projection vintages."""
import argparse
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urlencode

from studies.fit.labour.wds import outside_repository

URL = "https://www.bankofcanada.ca/valet/observations/"
SOURCE = "https://www.bankofcanada.ca/rates/staff-economic-projections/"
START, END = "1996Q1", "2019Q3"


def quarter_index(quarter):
    if not re.fullmatch(r"[1-9]\d{3}Q[1-4]", quarter):
        raise ValueError("invalid quarter")
    return 4 * int(quarter[:4]) + int(quarter[-1]) - 1


def period(index):
    year, offset = divmod(index, 4)
    return f"{year:04d}Q{1 + offset}"


def quarters(first, last):
    return tuple(map(period, range(quarter_index(first), quarter_index(last) + 1)))


def quarter_end(quarter):
    year, offset = divmod(quarter_index(quarter), 4)
    month = 3 * (offset + 1)
    return date(year, month, monthrange(year, month)[1])


VINTAGES = quarters("2010Q1", END)
PERIODS = quarters(START, END)
# Source code, derived measure, lag in quarters (0 preserves the reported
# unit), first vintage requested. Other vintages are unavailable.
MEASURES = {
    "GDP": ("real_gdp_growth_qoq", 1, "2010Q1"),
    "GDPN": ("nominal_gdp_growth_qoq", 1, "2010Q1"),
    "PGDP": ("gdp_deflator_growth_yoy", 4, "2010Q1"),
    "C": ("real_personal_consumption_growth_qoq", 1, "2011Q2"),
    "PC": ("personal_consumption_deflator_growth_yoy", 4, "2011Q2"),
    "I": ("real_staff_investment_growth_qoq", 1, "2010Q1"),
    "IINVT": ("real_inventory_investment_level", 0, "2011Q1"),
    "IRES": ("real_residential_investment_growth_qoq", 1, "2011Q2"),
    "G": ("real_staff_government_expenditure_growth_qoq", 1, "2010Q1"),
    "X": ("real_exports_growth_qoq", 1, "2010Q1"),
    "M": ("real_imports_growth_qoq", 1, "2010Q1"),
    "LYGAP": ("staff_output_gap_level", 0, "2010Q1"),
    "PCPI": ("cpi_growth_yoy", 4, "2010Q1"),
    "URATE": ("unemployment_rate_level", 0, "2010Q1"),
    "USCANPFX": ("staff_nominal_exchange_rate_level", 0, "2010Q1"),
    "R1N": ("staff_projection_bank_rate_level", 0, "2010Q1"),
    "R20N": ("staff_five_year_federal_yield_level", 0, "2011Q1"),
}


def symbols(vintage):
    if vintage not in VINTAGES:
        raise ValueError("vintage is outside the historical research window")
    return {f"SWP-{prefix}{vintage}": prefix for prefix, (_, _, since) in MEASURES.items()
            if vintage >= since}


def request(vintage):
    params = urlencode({"start_date": "1996-01-01", "end_date": quarter_end(END).isoformat()})
    return URL + ",".join(symbols(vintage)) + "/json?" + params


def read_vintage(raw, vintage):
    """Check source identity and date bounds, retaining absence as missing."""
    payload = json.loads(raw)
    expected = symbols(vintage)
    details = payload["seriesDetail"]
    if set(details) != set(expected):
        raise ValueError(f"{vintage}: unexpected Valet series")
    for series, detail in details.items():
        if detail["dateFormat"] != "quarterly" or detail["label"] != (
                f"{expected[series]} - Staff Projection {vintage}"):
            raise ValueError(f"{series}: changed series label or frequency")

    dates = {quarter_end(ref).isoformat(): ref for ref in PERIODS}
    output = {}
    for row in payload["observations"]:
        try:
            reference = dates[row["d"]]
        except KeyError as exc:
            raise ValueError(f"{vintage}: observation outside bounded quarter ends") from exc
        if reference in output or not set(row) <= set(expected) | {"d"}:
            raise ValueError(f"{vintage}: duplicate quarter or unknown series")
        levels = {}
        for name, field in row.items():
            if name == "d":
                continue
            value = field["v"]
            if value is None:
                continue
            try:
                number = Decimal(value)
            except (InvalidOperation, TypeError) as exc:
                raise ValueError(f"{name}: invalid level at {reference}") from exc
            if not number.is_finite():
                raise ValueError(f"{name}: nonfinite level at {reference}")
            levels[expected[name]] = number
        output[reference] = levels

    for ref in (period(quarter_index(vintage) - 1), vintage):
        if "GDP" not in output.get(ref, {}):
            raise ValueError(f"{vintage}: missing GDP nowcast or previous observation")
    return dict(sorted(output.items()))


def transform(levels):
    """Compute percentage growth from two levels in one vintage."""
    output = {}
    for reference, row in levels.items():
        index = quarter_index(reference)
        measures = {}
        for prefix, value in row.items():
            measure, lags, _ = MEASURES[prefix]
            if not lags:
                measures[measure] = float(value)
                continue
            previous = levels.get(period(index - lags), {}).get(prefix)
            if previous is None:
                continue
            if previous <= 0 or value <= 0:
                raise ValueError(f"{prefix}: nonpositive level in growth ratio at {reference}")
            measures[measure] = float(100 * (value / previous - 1))
        output[reference] = measures
    return output


def receipt(vintage, raw):
    return {"url": request(vintage), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def capture(folder):
    """Publish the local snapshot only after validating every raw response."""
    outside_repository(folder)
    if folder.exists():
        raise FileExistsError(folder)
    folder.parent.mkdir(exist_ok=True, parents=True)
    manifest = {}
    with TemporaryDirectory(prefix=f"{folder.name}-", dir=folder.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir(mode=0o700)
        for vintage in VINTAGES:
            raw = subprocess.check_output(
                ["curl", "-fsSL", "--max-time", "30", "--retry", "2",
                 "--max-filesize", "750000", request(vintage)]
            )
            transform(read_vintage(raw, vintage))
            (stage / f"{vintage}.json").write_bytes(raw)
            manifest[vintage] = {
                **receipt(vintage, raw),
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            }
            sleep(.25)
        (stage / "capture.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if folder.exists():
            raise FileExistsError(folder)
        stage.rename(folder)


def load_levels(folder):
    """Replay verified original levels as panel[vintage][period][source_code]."""
    outside_repository(folder)
    manifest = json.loads((folder / "capture.json").read_text(encoding="utf-8"))
    if set(manifest) != set(VINTAGES):
        raise ValueError("unexpected vintage manifest")
    output = {}
    for vintage in VINTAGES:
        raw = (folder / f"{vintage}.json").read_bytes()
        entry = manifest[vintage]
        if (any(entry.get(key) != value for key, value in receipt(vintage, raw).items())
                or datetime.fromisoformat(entry["retrieved_utc"]).utcoffset() is None):
            raise ValueError(f"{vintage}: changed capture identity")
        output[vintage] = read_vintage(raw, vintage)
    return output


def load(folder):
    """Return panel[vintage][period][measure]. Staff history precedes vintage."""
    return {vintage: transform(levels) for vintage, levels in load_levels(folder).items()}


def coverage(panel):
    output = {}
    for vintage, rows in panel.items():
        fields = {}
        for measure, _, _ in MEASURES.values():
            dates = [ref for ref, row in rows.items() if measure in row]
            groups = {"history": [ref for ref in dates if ref < vintage],
                      "projection": [ref for ref in dates if ref >= vintage]}
            for name, refs in groups.items():
                if refs:
                    fields.setdefault(measure, {})[name] = {
                        "first": refs[0], "last": refs[-1], "count": len(refs),
                        "gaps": sorted(set(quarters(refs[0], refs[-1])) - set(refs)),
                    }
        output[vintage] = fields
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        capture(args.folder)
    print(json.dumps(coverage(load(args.folder)), indent=2, allow_nan=False))
