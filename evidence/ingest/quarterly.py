"""Replay quarterly transforms against a synthetic, development-only release cache."""
import argparse
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

from metadata import HERE, WDS_SERIES

STUDY = HERE.parents[1] / "protocol" / "study.json"
# WDS has values for normal and published quality marks A–E. Rounded zeros
# and other replacement symbols have no recoverable numeric value.
WDS_STATUS = {
    0: "observed", 1: "unavailable", 2: "rounded_zero",
    3: "observed", 4: "observed", 5: "observed", 6: "observed", 7: "observed",
    8: "unreliable", 9: "not_applicable", 10: "below_detection",
}
WDS_UNIT = {measure: unit for measure, _, _, _, _, _, _, _, unit in WDS_SERIES}
WDS_SCALE = {measure: scale for measure, _, _, _, _, _, scale, _, _ in WDS_SERIES}
SERIES_CONTEXT = {
    "cpi": ("cpi-ca-all", "Canada all-items reference basket", "unadjusted", "quarterly_index_mean"),
    "gdp": ("gdp-expenditures", "Canada economy", "seasonally adjusted at annual rates", "annual_rate_to_quarterly_flow"),
    "gdp_real": ("gdp-expenditures", "Canada economy", "seasonally adjusted at annual rates", "none"),
    "unemployment": ("labour-force", "Canada age 15 and over, all genders",
                     "seasonally adjusted", "quarterly_unweighted_month_mean"),
    "policy": ("policy-rate", "Bank of Canada overnight target", "unadjusted", "sampled_business_day_mean"),
}
MISSING = "not_yet_available"


@dataclass(frozen=True)
class Observation:
    measure: str
    period: date
    available_at: datetime
    status: str
    value: Decimal | None
    unit: str
    scale: int
    status_code: int | None


def timestamp(text):
    result = datetime.fromisoformat(text)
    if result.utcoffset() is None:
        raise ValueError("timestamps require an explicit UTC offset")
    return result


def period_end(measure, period):
    if measure == "policy":
        return period
    if period.day != 1 or (measure in {"gdp", "gdp_real"} and period.month not in {1, 4, 7, 10}):
        raise ValueError("wrong reference period boundary")
    month = period.month + (2 if measure in {"gdp", "gdp_real"} else 0)
    return date(period.year, month, monthrange(period.year, month)[1])


def numeric(raw):
    if type(raw) not in {int, str, Decimal}:
        raise ValueError("observed value must be numeric")
    value = Decimal(raw)
    if not value.is_finite():
        raise ValueError("observed value must be finite")
    return value


def parse_row(row, development):
    measure = row["measure"]
    period = date.fromisoformat(row["period"])
    if not development[0] <= period.year <= development[1]:
        raise ValueError("reference period outside the development split")
    available = timestamp(row["available_at"])
    if available.date() < period_end(measure, period):
        raise ValueError("invalid release chronology")
    raw = row.get("value")
    code = None
    if measure == "policy":
        unit, scale = "percent", 0
        status = "unavailable" if raw is None or raw == "" else "observed"
    else:
        scale = row["scalar_factor_code"]
        unit = WDS_UNIT[measure]
        if type(scale) is not int or scale != WDS_SCALE[measure]:
            raise ValueError("unexpected WDS scale")
        code, security = row["status_code"], row["security_code"]
        if type(code) is not int or code not in WDS_STATUS or type(security) is not int or security not in {0, 1}:
            raise ValueError("unknown WDS observation status")
        status = "suppressed" if security == 1 else WDS_STATUS[code]
    if row["unit"] != unit:
        raise ValueError("unexpected observation unit")
    return Observation(measure, period, available, status,
                       numeric(raw) if status == "observed" else None, unit, scale, code)


def load_cache(path, development, cutoff):
    cache = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    if cache["data_class"] != "synthetic" or cache["split"] != "development":
        raise ValueError("this command requires a synthetic development cache")
    visible, first_known, seen = {}, {}, set()
    for row in cache["rows"]:
        observation = parse_row(row, development)
        key = observation.measure, observation.period
        vintage = (*key, observation.available_at)
        if vintage in seen:
            raise ValueError("duplicate observation vintage")
        seen.add(vintage)
        if observation.available_at <= cutoff:
            first_known[key] = min(observation.available_at, first_known.get(key, observation.available_at))
            if key not in visible or visible[key].available_at < observation.available_at:
                visible[key] = observation
    return cache["quarters"], visible, first_known


def collect(visible, measure, dates):
    observations = [visible.get((measure, day)) for day in dates]
    statuses = sorted({row.status if row else MISSING for row in observations})
    values = [row.value * (10 ** row.scale) for row in observations if row is not None and row.value is not None]
    return values if len(values) == len(observations) else None, statuses


def average(values):
    return sum(values, Decimal(0)) / len(values) if values is not None else None


def panel_quarter(quarter, visible, development):
    start = date.fromisoformat(quarter["start"])
    if not development[0] <= start.year <= development[1]:
        raise ValueError("quarter outside development split")
    end = period_end("gdp", start)
    months = [date(start.year, month, 1) for month in range(start.month, start.month + 3)]
    year_ago = [date(day.year - 1, day.month, 1) for day in months]
    policy_days = [date.fromisoformat(day) for day in quarter["policy_sample_days"]]
    if (not policy_days or len(set(policy_days)) != len(policy_days)
            or any(not start <= day <= end or day.weekday() >= 5
                   for day in policy_days)):
        raise ValueError("invalid synthetic policy sample schedule")
    cpi_values, cpi_status = collect(visible, "cpi", months)
    lag_values, lag_status = collect(visible, "cpi", year_ago)
    cpi, lag = average(cpi_values), average(lag_values)
    inflation = None
    if cpi is not None and lag is not None:
        if min(cpi_values) <= 0 or min(lag_values) <= 0:
            raise ValueError("CPI inflation requires positive index levels")
        inflation = (cpi / lag - 1) * 100
    gdp, gdp_status = collect(visible, "gdp", [start])
    unemployment, unemployment_status = collect(visible, "unemployment", months)
    policy, policy_status = collect(visible, "policy", policy_days)
    return {
        "quarter": f"{start.year}-Q{(start.month - 1) // 3 + 1}",
        "cpi_index": cpi, "cpi_status": cpi_status,
        "cpi_inflation_yoy_pct": inflation, "cpi_prior_year_status": lag_status,
        "gdp_quarterly_cad": gdp[0] / 4 if gdp is not None else None, "gdp_status": gdp_status,
        "unemployment_pct": average(unemployment), "unemployment_status": unemployment_status,
        "policy_rate_mean_pct": average(policy), "policy_status": policy_status,
    }


def long_rows(visible, first_known):
    for key, row in sorted(visible.items()):
        source, population, seasonality, transform = SERIES_CONTEXT[row.measure]
        yield {
            "source_id": source, "measure": row.measure, "population": population,
            "seasonal_basis": seasonality, "transform_id": transform, "permitted_role": "development",
            "reference_period": row.period.isoformat(),
            "available_at": row.available_at.isoformat(), "first_known_at": first_known[key].isoformat(),
            "status": row.status, "raw_value": row.value, "unit": row.unit,
            "scalar_factor_code": row.scale, "status_code": row.status_code,
        }


def json_decimal(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError("unsupported JSON output type")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="Timestamp including UTC offset")
    parser.add_argument("--cache", type=Path, default=HERE / "synthetic-development.json")
    parser.add_argument("--include-observations", action="store_true")
    args = parser.parse_args()
    try:
        development = json.loads(STUDY.read_text(encoding="utf-8"))["calendar"]["development"]
        cutoff = timestamp(args.as_of)
        quarters, visible, first_known = load_cache(args.cache, development, cutoff)
        panel = [panel_quarter(quarter, visible, development) for quarter in quarters]
        if len({row["quarter"] for row in panel}) != len(panel):
            raise ValueError("duplicate reporting quarter")
        result = {
            "data_class": "synthetic", "split": "development", "as_of": cutoff.isoformat(),
            "quarters": panel,
        }
        if args.include_observations:
            result["observations"] = list(long_rows(visible, first_known))
        print(json.dumps(result, indent=2, default=json_decimal, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation) as exc:
        sys.exit(f"Invalid release cache or cutoff: {exc}")


if __name__ == "__main__":
    main()
