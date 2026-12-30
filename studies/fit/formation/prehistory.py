"""Bounded Canadian activity and business finance for the formation run-in."""
import argparse
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds


MONTHS = tuple(f"{1994 + n // 12}-{n % 12 + 1:02d}-01" for n in range(9, 36))
QUARTERS = MONTHS[::3]
EXPENDITURE = 36100137
ENTERPRISES = 33100044
PRODUCTIVITY = 36100206
PAYROLL = 36100149
ANNUAL = "Seasonally adjusted at annual rates"


@dataclass(frozen=True)
class Series:
    table: int
    vector: int
    members: tuple[int, ...]
    labels: tuple[str, ...]
    frequency: int = 9
    scale: int = 6
    uom: int = 81
    decimals: int = 0


SERIES = {
    f"{measure}_{basis}": Series(
        EXPENDITURE, vector, (1, price, 1, member), ("Canada", label, ANNUAL, aggregate))
    for price, basis, label, vectors in (
        (1, "real", "1986 constant prices", (87224024, 87224025, 87224029)),
        (2, "nominal", "Current prices", (87224076, 87224077, 87224081)),
    )
    for (measure, member, aggregate), vector in zip((
        ("gdp", 1, "Gross domestic product (GDP) at market prices"),
        ("consumption", 2, "Personal expenditure on consumer goods and services"),
        ("investment", 6, "Business investment, fixed capital"),
    ), vectors, strict=True)
}
SERIES.update({
    name: Series(ENTERPRISES, vector, (1, 2, member), ("Canada", "Total, non-financial industries", label))
    for name, vector, member, label in (
        ("cash", 219204, 2, "Cash and deposits"),
        ("receivables", 219206, 3, "Accounts receivable and accrued revenue"),
        ("payables", 219235, 19, "Accounts payable and accrued liabilities"),
        ("revenue", 219212, 44, "Operating revenue"),
    )
})
SERIES.update({
    "cpi": Series(18100010, 737311, (1, 1), ("Canada", "All-items"), 6, 0, 7, 1),
    "employment": Series(
        14100287, 2062811, (1, 3, 1, 1, 1, 1),
        ("Canada", "Employment", "Total - Gender", "15 years and over", "Estimate", "Seasonally adjusted"),
        6, 3, 428, 1),
    "hours": Series(PRODUCTIVITY, 1409155, (1, 1, 3), ("Canada", "Business sector", "Hours worked"),
                    9, 0, 373, 3),
    "compensation_per_hour": Series(
        PRODUCTIVITY, 1409158, (1, 1, 6), ("Canada", "Business sector", "Total compensation per hour worked"),
        9, 0, 373, 3),
    "payroll": Series(PAYROLL, 88112100, (1, 2, 1, 9),
                      ("Canada", "Current prices", ANNUAL, "Wages, salaries and supplementary labour income")),
})


def _request(periods, frequency):
    vectors = ",".join(str(spec.vector) for spec in SERIES.values() if spec.frequency == frequency)
    return (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={vectors}"
            f"&startRefPeriod={periods[0]}&endReferencePeriod={periods[-1]}", None)


REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [{"productId": pid} for pid in sorted({s.table for s in SERIES.values()})]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord",
                [{"productId": s.table, "coordinate": coordinate(s.members)} for s in SERIES.values()]),
    "quarterly": _request(QUARTERS, 9),
    "monthly": _request(MONTHS, 6),
}


@dataclass(frozen=True, slots=True)
class Quarter:
    """Unannualized fractional growth and stock-to-quarterly-flow measurements."""
    period: str
    gdp_growth: float
    consumption_growth: float
    investment_growth: float
    cpi_growth: float
    employment_growth: float
    hours_growth: float
    compensation_per_hour_growth: float
    compensation_growth: float
    payroll_growth: float
    payroll_millions: float
    gdp_deflator_growth: float
    consumption_deflator_growth: float
    investment_deflator_growth: float
    cash_to_revenue: float
    receivables_to_revenue: float
    payables_to_revenue: float
    cash_to_payroll: float


def _quarter(stamp):
    day = date.fromisoformat(stamp)
    return f"{day.year}Q{(day.month - 1) // 3 + 1}"


def _levels(name, spec, obj, periods):
    if (obj["productId"], obj["coordinate"]) != (spec.table, coordinate(spec.members)):
        raise ValueError(f"unexpected historical vector identity for {name}")
    values = {}
    for row in obj["vectorDataPoint"]:
        period, raw = row["refPer"], row["refPerRaw"]
        if period not in periods or period in values:
            raise ValueError(f"duplicate or out-of-window reference period for {name}: {period}")
        same_period = raw == period if spec.frequency == 6 else _quarter(raw) == _quarter(period)
        if not same_period or datetime.fromisoformat(row["releaseTime"]).date() < date.fromisoformat(raw):
            raise ValueError(f"wrong raw period or release chronology for {name} at {period}")
        if (row["frequencyCode"], row["scalarFactorCode"], row["decimals"], row["symbolCode"],
                row["securityLevelCode"], row["statusCode"]) != (spec.frequency, spec.scale, spec.decimals, 0, 0, 0):
            raise ValueError(f"unexpected unit or unusable status for {name} at {period}")
        value = row["value"]
        if (type(value) not in (int, Decimal) or not Decimal(value).is_finite() or value <= 0
                or Decimal(value) != Decimal(value).quantize(Decimal(10) ** -spec.decimals)):
            raise ValueError(f"invalid positive level for {name} at {period}")
        values[period] = Decimal(value)
    if set(values) != set(periods):
        raise ValueError(f"incomplete historical levels for {name}")
    if spec.frequency == 6:
        return tuple(sum(values[m] for m in MONTHS[i:i+3]) / 3 for i in range(0, len(MONTHS), 3))
    return tuple(values[period] for period in periods)


def _read(get):
    cubes, vectors = get("cubes"), get("vectors")
    if len(cubes) != len(REQUESTS["cubes"][1]) or len(vectors) != len(SERIES):
        raise ValueError("unexpected history metadata count")
    for name, spec in SERIES.items():
        resolve_wds((name, spec.table, spec.vector, spec.members, spec.labels,
                     spec.frequency, spec.scale, spec.uom, ""), cubes, vectors)
        vector = unique(vectors, lambda row: row["vectorId"] == spec.vector)
        if vector["decimals"] != spec.decimals:
            raise ValueError(f"unexpected historical metadata precision for {name}")

    levels = {}
    for key, periods, frequency in (("quarterly", QUARTERS, 9), ("monthly", MONTHS, 6)):
        specs = {name: spec for name, spec in SERIES.items() if spec.frequency == frequency}
        objects = get(key)
        if len(objects) != len(specs):
            raise ValueError(f"unexpected number of {key} historical vectors")
        for name, spec in specs.items():
            obj = unique(objects, lambda row: row["vectorId"] == spec.vector)
            levels[name] = _levels(name, spec, obj, periods)
    return _quarters(levels)


def _quarters(levels):
    history = []
    for i, stamp in enumerate(QUARTERS[1:], 1):
        def growth(key):
            return levels[key][i] / levels[key][i - 1] - 1

        def deflator_growth(key):
            return (1 + growth(key + "_nominal")) / (1 + growth(key + "_real")) - 1

        payroll = levels["payroll"][i] / 4
        revenue = levels["revenue"][i]
        history.append(Quarter(
            period=_quarter(stamp),
            gdp_growth=float(growth("gdp_real")),
            consumption_growth=float(growth("consumption_real")),
            investment_growth=float(growth("investment_real")),
            cpi_growth=float(growth("cpi")),
            employment_growth=float(growth("employment")),
            hours_growth=float(growth("hours")),
            compensation_per_hour_growth=float(growth("compensation_per_hour")),
            compensation_growth=float((1 + growth("hours")) * (1 + growth("compensation_per_hour")) - 1),
            payroll_growth=float(growth("payroll")),
            payroll_millions=float(payroll),
            gdp_deflator_growth=float(deflator_growth("gdp")),
            consumption_deflator_growth=float(deflator_growth("consumption")),
            investment_deflator_growth=float(deflator_growth("investment")),
            cash_to_revenue=float(levels["cash"][i] / revenue),
            receivables_to_revenue=float(levels["receivables"][i] / revenue),
            payables_to_revenue=float(levels["payables"][i] / revenue),
            cash_to_payroll=float(levels["cash"][i] / payroll),
        ))
    return tuple(history)


def capture(folder: Path) -> tuple[Quarter, ...]:
    """Acquire only the fixed quarterly and monthly slices and their metadata."""
    return wds.capture(folder, REQUESTS, _read)


def load(folder: Path) -> tuple[Quarter, ...]:
    """Validate and derive all eight quarters offline, in chronological order."""
    wds.outside_repository(folder)
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("capture", "replay"))
    parser.add_argument("folder", type=Path, help="external capture directory")
    args = parser.parse_args()
    history = capture(args.folder) if args.mode == "capture" else load(args.folder)
    print(json.dumps([asdict(q) for q in history], indent=2))


if __name__ == "__main__":
    main()
