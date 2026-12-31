"""Capture bounded national income, import prices, and U.S. expenditure data."""
import argparse
import csv
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.adaptive import trade as history
from studies.fit.labour import wds
from studies.fit.public.sources import _check_release
from studies.fit.public import trade_data


PERIODS = history.periods(1997, 2019, 7, 3)
DATES = tuple(map(history.quarter, PERIODS))
FRED = {
    symbol: f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={symbol}&cosd=1997-01-01&coed=2019-09-30"
    for symbol in ("Y033RA3Q086SBEA", "IMPGSC1")
}

# Verify vector, coordinate and metadata on every new capture and offline replay.
LEDGER = {
    "investment_ca": (history.national(62305735, 1, 13, "Non-residential structures, machinery and equipment"), 81),
    "imports_ca": (history.national(62305748, 1, 26, "Less: imports of goods and services"), 81),
    "imports_nominal_ca": (history.national(62305779, 2, 26, "Less: imports of goods and services"), 81),
}
for key, vector, member, uom, decimals, label in (
    ("gdp_index", 61992650, 1, 402, 1, "Real gross domestic product, volume index 2017=100"),
    ("gdi_index", 61992652, 3, 402, 1, "Real gross domestic income, volume index 2017=100"),
    ("gni_index", 61992657, 8, 402, 1, "Real gross national income, volume index 2017=100"),
    ("terms", 61992664, 15, 402, 1, "Terms of trade, index 2017=100"),
    ("terms_contribution", 61992656, 7, 239, 3, "Terms of trade, contribution to real gross domestic income percent change"),
):
    LEDGER[key] = history.Spec(36100105, vector, (1, member), ("Canada", label), 9, 0, decimals, PERIODS), uom
LEDGER = {key: (replace(spec, periods=PERIODS), uom) for key, (spec, uom) in LEDGER.items()}
REQUESTS = {
    "cubes": (WDS+"getCubeMetadata", [{"productId": pid} for pid in sorted({s.table for s, _ in LEDGER.values()})]),
    "vectors": (WDS+"getSeriesInfoFromCubePidCoord",
                [{"productId": s.table, "coordinate": coordinate(s.members)} for s, _ in LEDGER.values()]),
    "levels": (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds="
               + ",".join(str(s.vector) for s, _ in LEDGER.values())
               + f"&startRefPeriod={PERIODS[0]}&endReferencePeriod={PERIODS[-1]}", None),
}


def _read_canada(get):
    cubes, vectors, levels = get("cubes"), get("vectors"), get("levels")
    if len(cubes) != 2 or len(vectors) != len(LEDGER) or len(levels) != len(LEDGER):
        raise ValueError("unexpected national income archive coverage")
    panel = {}
    for key, (spec, uom) in LEDGER.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency, spec.scale, uom, ""),
                    cubes, vectors)
        record = unique(levels, lambda item: item["vectorId"] == spec.vector)
        if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
            raise ValueError("changed national income row identity")
        rows = record["vectorDataPoint"]
        prepared = []
        for row in rows:
            _check_release(date.fromisoformat(row["refPer"]), spec.frequency, row["releaseTime"], spec.vector)
            # Convert the magnitude to a positive level to reuse the existing
            # timing and precision validation. Keep the original signed value.
            if key == "terms_contribution":
                value = row["value"]
                if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
                    raise ValueError("invalid signed terms of trade contribution")
                row = dict(row, value=abs(value)+1)
            prepared.append(row)
        levels_by_period = history._values(spec, prepared)
        if key == "terms_contribution":
            levels_by_period = {row["refPer"]: row["value"] for row in rows}
        panel[key] = {history.quarter(stamp): float(value) for stamp, value in levels_by_period.items()}
    return panel


def _read_us(symbol, raw):
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""))
    if next(reader, None) != ["observation_date", symbol]:
        raise ValueError("wrong BEA series identity")
    result = {}
    remaining = set(PERIODS)
    for row in reader:
        if len(row) != 2 or row[0] not in remaining:
            raise ValueError("duplicate or out-of-window BEA observation")
        stamp, printed = row
        try:
            value = Decimal(printed)
        except InvalidOperation as error:
            raise ValueError("unavailable or invalid BEA expenditure value") from error
        if not value.is_finite() or value <= 0:
            raise ValueError("unavailable or invalid BEA expenditure value")
        remaining.remove(stamp)
        result[history.quarter(stamp)] = float(value)
    if remaining:
        raise ValueError("incomplete BEA expenditure calendar")
    return {quarter: result[quarter] for quarter in DATES}


def _identity(symbol, raw):
    return {"url": FRED[symbol], "sha256": sha256(raw).hexdigest()}


def capture(folder: Path):
    """Verify bounded raw responses before atomically publishing a private cache."""
    wds.outside_repository(folder)
    if folder.exists():
        raise ValueError("choose a new foreign data cache")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".foreign-", dir=folder.parent) as temp:
        stage = Path(temp)/"capture"
        wds.capture(stage/"statcan", REQUESTS, _read_canada)
        receipt = {}
        for symbol, url in FRED.items():
            raw = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                                           "--max-time", "45", "--max-filesize", "100000", url])
            _read_us(symbol, raw)
            receipt[symbol] = _identity(symbol, raw) | {"retrieved_utc": datetime.now(timezone.utc).isoformat()}
            (stage/f"{symbol}.csv").write_bytes(raw)
        (stage/"fred.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
        if folder.exists():
            raise ValueError("foreign data cache appeared during capture")
        stage.rename(folder)


def load(folder: Path, aggregate_trade: Path | None = None, historical_trade: Path | None = None):
    """Read the new data, optionally joining the original verified PR19 inputs."""
    wds.outside_repository(folder)
    panel = wds.replay(folder/"statcan", REQUESTS, _read_canada, require_timezone=True)
    receipt = json.loads((folder/"fred.json").read_text(encoding="utf-8"))
    if receipt.keys() != FRED.keys():
        raise ValueError("unexpected BEA expenditure manifest")
    for symbol in FRED:
        raw = (folder/f"{symbol}.csv").read_bytes()
        entry = receipt[symbol]
        if (any(entry.get(key) != value for key, value in _identity(symbol, raw).items())
                or datetime.fromisoformat(entry["retrieved_utc"]).utcoffset() is None):
            raise ValueError("changed BEA expenditure request or response")
        panel[symbol] = _read_us(symbol, raw)
    if aggregate_trade is not None:
        aggregate = trade_data.load(aggregate_trade)
        panel |= {key: {q: aggregate[key][q] for q in DATES} for key in ("GDPC1", "cad_per_usd")}
    if historical_trade is not None:
        exports = history.load(historical_trade)["exports_real"]
        panel["exports_ca"] = {q: exports[q] for q in DATES}
    return panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    print(json.dumps({key: [len(values), next(iter(values)), next(reversed(values))]
                      for key, values in load(args.folder).items()}, indent=2))


if __name__ == "__main__":
    main()
