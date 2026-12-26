"""Run the frozen synthetic rolling forecast score without evaluation data."""
import argparse
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HORIZONS = (1, 4)
ORIGIN_LAG_DAYS = 45
TRAIN_FREEZE = "2015-03-01T00:00:00Z"
SCORE_FREEZE = "2019-12-31T23:59:59Z"
SERIES = ("constant", "trend")


def timestamp(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("release timestamp requires an explicit offset")
    return result.astimezone(timezone.utc)


def quarter_index(label):
    if not isinstance(label, str) or not re.fullmatch(r"\d{4}-Q[1-4]", label):
        raise ValueError("expected a YYYY-Qn reference quarter")
    return int(label[:4]) * 4 + int(label[-1]) - 1


def quarter_label(index):
    return f"{index // 4}-Q{index % 4 + 1}"


def quarter_end(index):
    year, month = index // 4, (index % 4 + 1) * 3
    return date(year, month, monthrange(year, month)[1])


def numeric(value):
    if type(value) not in {int, Decimal} or (isinstance(value, Decimal) and not value.is_finite()):
        raise ValueError("forecast values must be finite numbers")
    return Fraction(value)


def load_observations(fixture, calendar):
    if fixture["data_class"] != "synthetic":
        raise ValueError("only synthetic forecast fixtures are supported")
    factors = {}
    for item in fixture["factors"]:
        key, multiplier = item["id"], numeric(item["value"])
        if type(key) is not str or not key.strip() or key in factors or multiplier <= 0:
            raise ValueError("invalid seasonal factor identifier or multiplier")
        factors[key] = timestamp(item["available_at"]), multiplier
    vintages, release_keys = {}, set()
    for row in fixture["observations"]:
        series, period = row["series"], quarter_index(row["quarter"])
        if series not in SERIES or not any(
            calendar[phase][0] <= period // 4 <= calendar[phase][1] for phase in ("train", "development")
        ):
            raise ValueError("forecast input outside the training and development windows")
        published = timestamp(row["released_at"])
        if published.date() < quarter_end(period):
            raise ValueError("invalid observation release chronology")
        key = series, period, published
        if key in release_keys:
            raise ValueError("duplicate dated observation")
        release_keys.add(key)
        factor_date, factor = factors[row["factor_id"]] if "factor_id" in row else (published, Fraction(1))
        value = None if row["value"] is None else numeric(row["value"]) / factor
        available = max(published, factor_date)
        vintages.setdefault((series, period), []).append((available, published, value))
    return vintages


def select(rows, cutoff, *, first=False):
    eligible = [row for row in rows if row[0] <= cutoff]
    if not eligible:
        return None
    # A late factor cannot cause an older revision to supersede a newer observed revision.
    return (min(eligible, key=lambda row: (row[0], row[1])) if first
            else max(eligible, key=lambda row: row[1]))


def ar1_fit(vintages, series, training, cutoff):
    values = {}
    for (key, period), rows in vintages.items():
        if key == series and training[0] <= period // 4 <= training[1]:
            selected = select(rows, cutoff)
            if selected is not None and selected[2] is not None:
                values[period] = selected[2]
    pairs = [(values[period - 1], values[period]) for period in sorted(values) if period - 1 in values]
    if len(pairs) < 2:
        return {"status": "insufficient_training_pairs", "pair_count": len(pairs)}
    x, y = zip(*pairs)
    xbar, ybar = sum(x) / len(x), sum(y) / len(y)
    var = sum((v - xbar) ** 2 for v in x)
    if not var and len(set((*x, *y))) != 1:
        return {"status": "no_lag_variation", "pair_count": len(pairs)}
    slope = sum((a - xbar) * (b - ybar) for a, b in pairs) / var if var else Fraction(0)
    return {"status": "fitted", "pair_count": len(pairs),
            "intercept": ybar - slope * xbar, "slope": slope}


def origin_state(vintages, series, origin, cutoff):
    # Absence may carry last available state. A missing current quarter is made visible in state_quarter.
    for period in sorted((q for key, q in vintages if key == series and q <= origin), reverse=True):
        visible = select(vintages[series, period], cutoff)
        if visible is not None and visible[2] is not None:
            return period, visible
    return None


def forecast(vintages, series, origin, horizon, fit, development, score_cutoff):
    origin_cutoff = datetime.combine(quarter_end(origin) + timedelta(days=ORIGIN_LAG_DAYS),
                                     datetime.max.time(), timezone.utc)
    target = origin + horizon
    if origin_cutoff < timestamp(TRAIN_FREEZE):
        raise ValueError("forecast origin precedes training freeze")
    row = {
        "series": series, "origin": quarter_label(origin), "origin_cutoff": origin_cutoff.isoformat(),
        "target": quarter_label(target), "horizon": horizon, "state_quarter": None,
        "persistence": None, "ar1": None, "target_value": None,
    }
    if not development[0] <= target // 4 <= development[1]:
        return row | {"score_status": "outside_development"}
    state = origin_state(vintages, series, origin, origin_cutoff)
    if state is None:
        return row | {"score_status": "origin_state_unavailable"}
    state_quarter, (available, _, value) = state
    row.update(state_quarter=quarter_label(state_quarter), state_available_at=available.isoformat(),
               persistence=value)
    if fit["status"] == "fitted":
        prediction = value
        for _ in range(target - state_quarter):
            prediction = fit["intercept"] + fit["slope"] * prediction
        row["ar1"] = prediction
    actual = select(vintages.get((series, target), []), score_cutoff, first=True)
    if actual is None or actual[2] is None:
        return row | {"score_status": "target_unavailable"}
    row["target_value"] = actual[2]
    row["target_available_at"] = actual[0].isoformat()
    if actual[0] <= origin_cutoff:
        return row | {"score_status": "target_already_available"}
    if row["ar1"] is None:
        return row | {"score_status": "ar1_unfitted"}
    return row | {
        "score_status": "paired_scored", "persistence_error": row["persistence"] - actual[2],
        "ar1_error": row["ar1"] - actual[2],
    }


def summarize(rows):
    result = []
    for series in SERIES:
        for horizon in HORIZONS:
            group = [row for row in rows if row["series"] == series and row["horizon"] == horizon]
            compared = [row for row in group if row["score_status"] == "paired_scored"]
            record = {"series": series, "horizon": horizon, "origin_count": len(group),
                      "paired_count": len(compared), "interval_80_status": "not_estimated_synthetic",
                      "interval_80_width": None, "interval_80_coverage": None}
            for model in ("persistence", "ar1"):
                errors = [row[f"{model}_error"] for row in compared]
                mean = sum(errors) / len(errors) if errors else None
                mae = sum(map(abs, errors)) / len(errors) if errors else None
                record[model] = {"bias": mean, "mae": mae}
            result.append(record)
    return result


def json_exact(value):
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else float(value)
    raise TypeError("unsupported result type")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=HERE / "synthetic-quarterly.json")
    args = parser.parse_args()
    try:
        raw = args.fixture.read_bytes()
        fixture = json.loads(raw, parse_float=Decimal)
        calendar = json.loads((ROOT / "protocol" / "study.json").read_text())["calendar"]
        vintages = load_observations(fixture, calendar)
        fit = {s: ar1_fit(vintages, s, calendar["train"], timestamp(TRAIN_FREEZE)) for s in SERIES}
        development = calendar["development"]
        rows = [
            forecast(vintages, series, origin, horizon, fit[series], development, timestamp(SCORE_FREEZE))
            for origin in range(development[0] * 4, (development[1] + 1) * 4)
            for series in SERIES for horizon in HORIZONS
        ]
        report = {
            "data_class": "synthetic", "fit_split": "train", "score_split": "development",
            "fixture_sha256": hashlib.sha256(raw).hexdigest(), "train_freeze": TRAIN_FREEZE,
            "score_freeze": SCORE_FREEZE, "origin_lag_days": ORIGIN_LAG_DAYS,
            "horizons": HORIZONS, "fit": fit, "forecasts": rows, "scores": summarize(rows),
        }
        print(json.dumps(report, indent=2, default=json_exact, allow_nan=False))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        sys.exit(f"Invalid forecast fixture: {exc}")


if __name__ == "__main__":
    main()
