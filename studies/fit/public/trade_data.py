"""Bounded Canadian trade scales and external USD benchmarks for fiat replay."""
import argparse
import csv
from dataclasses import asdict, replace
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import StringIO
import json
from math import exp, log
from pathlib import Path
from statistics import fmean
import subprocess
from tempfile import TemporaryDirectory

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.adaptive import trade as prior
from studies.fit.labour.supply import quarter
from studies.fit.labour import wds
from .sources import _check_release
from .trade import Basis, Signal


TRAINING = prior.periods(1997, 2013, 12, 3)
MONTHS = prior.periods(1997, 2013, 12, 1)
EXTERNAL = prior.periods(1995, 2019, 7, 3)

SERIES = {
    "household": replace(prior.national(62305755, 2, 2, "Household final consumption expenditure"),
                         periods=TRAINING),
    "exports": replace(prior.SERIES["exports_nominal"], periods=TRAINING),
    "imports": replace(prior.national(62305779, 2, 26, "Less: imports of goods and services"),
                       periods=TRAINING),
    "gdp": replace(prior.SERIES["gdp_nominal"], periods=TRAINING),
    "fx_old": prior.SERIES["fx_old"],
    "fx_new": prior.SERIES["fx_new"],
}
for key, vector, member, label in (
    ("energy", 1566911351, 14, "Energy products"),
    ("crude", 1566911352, 15, "Crude oil and crude bitumen"),
    ("refined", 1566911363, 26, "Refined petroleum energy products"),
):
    SERIES[key] = prior.Spec(12100163, vector, (1, 2, 2, 2, member),
                             ("Canada", "Export", "Balance of payments", "Seasonally adjusted", label),
                             6, 6, 1, MONTHS)

REQUESTS = {
    "cubes": (WDS+"getCubeMetadata", [{"productId": pid} for pid in sorted({s.table for s in SERIES.values()})]),
    "vectors": (WDS+"getSeriesInfoFromCubePidCoord",
                [{"productId": s.table, "coordinate": coordinate(s.members)} for s in SERIES.values()]),
}
GROUPS = {
    "national": ("household", "exports", "imports", "gdp"),
    "energy": ("energy", "crude", "refined"),
    "fx_old": ("fx_old",),
    "fx_new": ("fx_new",),
}
for group, keys in GROUPS.items():
    dates = SERIES[keys[0]].periods
    ids = ",".join(str(SERIES[key].vector) for key in keys)
    REQUESTS[group] = (WDS+"getDataFromVectorByReferencePeriodRange?vectorIds="+ids+
                       f"&startRefPeriod={dates[0]}&endReferencePeriod={dates[-1]}", None)

FRED = {
    symbol: f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={symbol}&cosd=1995-01-01&coed=2019-09-30"
    for symbol in ("GDPC1", "GDPDEF")
}


def _values(spec, rows):
    values = prior._values(spec, rows)
    for row in rows:
        _check_release(date.fromisoformat(row["refPer"]), spec.frequency, row["releaseTime"], spec.vector)
    return values


def _read_canada(get):
    cubes = get("cubes")
    vectors = get("vectors")
    if len(cubes) != 4 or len(vectors) != len(SERIES):
        raise ValueError("unexpected trade metadata coverage")
    for key, s in SERIES.items():
        resolve_wds((key, s.table, s.vector, s.members, s.labels, s.frequency, s.scale, 81, ""),
                    cubes, vectors)
    values = {}
    for group, keys in GROUPS.items():
        records = get(group)
        if len(records) != len(keys):
            raise ValueError("unexpected trade vector count")
        for key in keys:
            s = SERIES[key]
            record = unique(records, lambda row: row["vectorId"] == s.vector)
            if (record["productId"], record["coordinate"]) != (s.table, coordinate(s.members)):
                raise ValueError("changed trade vector identity")
            values[key] = _values(s, record["vectorDataPoint"])
    result = {
        key: {prior.quarter(stamp): float(value) for stamp, value in values[key].items()}
        for key in GROUPS["national"]
    }
    for key in GROUPS["energy"]:
        months = values[key]
        result[key] = {prior.quarter(TRAINING[i//3]): float(sum(months[m] for m in MONTHS[i:i+3]))
                       for i in range(0, len(MONTHS), 3)}
    fx = values["fx_old"] | values["fx_new"]
    dates = (*prior.FX_OLD, *prior.FX_NEW)
    result["cad_per_usd"] = {prior.quarter(dates[i]): float(sum(fx[m] for m in dates[i:i+3])/3)
                             for i in range(0, len(dates), 3)}
    return result


def _read_us(symbol, raw):
    records = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""))
    if next(records, None) != ["observation_date", symbol]:
        raise ValueError("unexpected BEA quarterly series")
    values = {}
    remaining = set(EXTERNAL)
    for row in records:
        if len(row) != 2 or row[0] not in remaining:
            raise ValueError("out-of-window or duplicate BEA quarterly row")
        stamp, printed = row
        try:
            value = Decimal(printed)
        except InvalidOperation as error:
            raise ValueError("unpublished or invalid BEA value") from error
        if not value.is_finite() or value <= 0:
            raise ValueError("unpublished or invalid BEA value")
        remaining.remove(stamp)
        values[prior.quarter(stamp)] = float(value)
    if remaining:
        raise ValueError("missing BEA quarter")
    return values


def _identity(symbol, raw):
    return {"url": FRED[symbol], "sha256": sha256(raw).hexdigest()}


def capture(folder: Path):
    """Keep publisher responses outside Git and publish the cache as a unit."""
    wds.outside_repository(folder)
    if folder.exists():
        raise ValueError("choose a new trade cache")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".trade-", dir=folder.parent) as temp:
        stage = Path(temp)/"capture"
        canada = wds.capture(stage/"statcan", REQUESTS, _read_canada)
        receipts = {}
        for symbol, url in FRED.items():
            raw = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                                           "--max-time", "45", "--max-filesize", "100000", url])
            _read_us(symbol, raw)
            receipts[symbol] = _identity(symbol, raw) | {"retrieved_utc": datetime.now(timezone.utc).isoformat()}
            (stage/f"{symbol}.csv").write_bytes(raw)
        (stage/"fred.json").write_text(json.dumps(receipts, indent=2)+"\n", encoding="utf-8")
        basis(canada)
        if folder.exists():
            raise ValueError("trade cache appeared while capturing")
        stage.rename(folder)


def load(folder: Path) -> dict:
    """Replay privately captured releases with exact series and time bounds."""
    wds.outside_repository(folder)
    panel = wds.replay(folder/"statcan", REQUESTS, _read_canada, require_timezone=True)
    receipts = json.loads((folder/"fred.json").read_text(encoding="utf-8"))
    if receipts.keys() != FRED.keys():
        raise ValueError("unexpected BEA capture manifest")
    for symbol in FRED:
        raw = (folder/f"{symbol}.csv").read_bytes()
        receipt = receipts[symbol]
        if (any(receipt.get(k) != v for k, v in _identity(symbol, raw).items())
                or datetime.fromisoformat(receipt["retrieved_utc"]).utcoffset() is None):
            raise ValueError("changed BEA request or response fingerprint")
        panel[symbol] = _read_us(symbol, raw)
    basis(panel)
    return panel


def basis(panel) -> Basis:
    """Use nominal training shares to set baseline lot and spending scales."""
    quarters = tuple(map(prior.quarter, TRAINING))
    qexports = {q: panel["exports"][q]/4 for q in quarters}
    petroleum = {q: panel["crude"][q]+panel["refined"][q] for q in quarters}
    if any(not 0 < petroleum[q] <= panel["energy"][q] < qexports[q] for q in quarters):
        raise ValueError("inconsistent petroleum, energy or national exports")
    return Basis(
        export_share=fmean(panel["exports"][q]/panel["gdp"][q] for q in quarters),
        energy_share=fmean(panel["energy"][q]/qexports[q] for q in quarters),
        import_share=fmean(panel["imports"][q]/panel["household"][q] for q in quarters),
        fx=fmean(panel["cad_per_usd"][q] for q in quarters),
        petroleum_share=fmean(petroleum[q]/panel["energy"][q] for q in quarters),
    )


def signals(panel, prices, horizon) -> tuple[Signal, ...]:
    """First simulated transition uses 1997Q1 data to plan for 1997Q2."""
    if type(horizon) is not int or not 0 <= horizon <= 90:
        raise ValueError("trade signals beyond the development calendar")
    us, deflator, fx = (panel[key] for key in ("GDPC1", "GDPDEF", "cad_per_usd"))
    def us_growth(i):
        return log(us[quarter(i)]/us[quarter(i-4)])

    normal_growth = fmean(us_growth(i) for i in range(len(TRAINING)))
    normal_oil = fmean(log(prices[prior.quarter(stamp)]) for stamp in TRAINING)
    opening_prices = deflator[quarter(0)]
    return tuple(
        Signal(
            foreign_demand=exp(2*(us_growth(i)-normal_growth)),
            oil=exp(fmean(log(prices[quarter(j)]) for j in range(i-3, i+1))-normal_oil),
            fx=fx[quarter(i)],
            import_prices=deflator[quarter(i)]/opening_prices,
        )
        for i in range(horizon)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    panel = load(args.folder)
    print(json.dumps({"basis": asdict(basis(panel)),
                      "coverage": {key: [len(values), min(values), max(values)]
                                   for key, values in panel.items()}}, indent=2))


if __name__ == "__main__":
    main()
