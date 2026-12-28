"""Replay Canadian quarterly growth forecasts with a pre-2020 vintage archive."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
from statistics import mean, quantiles
from zoneinfo import ZoneInfo

from evidence.baselines import score as baseline


ROOT = Path(__file__).resolve().parents[3]
SERIES = ("C", "Y")
MODELS = ("persistence", "ar1", "zero_growth")
COLUMNS = ("series", "quarter", "released_on", "growth_pct")
RELEASE_ZONE = ZoneInfo("America/Toronto")
MIN_INTERVAL_PAIRS = 10


def load_vintages(raw, calendar):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if reader.fieldnames != list(COLUMNS):
        raise ValueError("expected CSV columns " + ",".join(COLUMNS))
    vintages = {}
    seen = set()
    score_freeze = baseline.timestamp(baseline.SCORE_FREEZE)
    for row in reader:
        if row.keys() != set(COLUMNS) or None in row.values():
            raise ValueError("invalid CSV row length")
        series, label, release, growth = (row[key] for key in COLUMNS)
        if series not in SERIES:
            raise ValueError("expected Canadian consumption C or output Y")
        period = baseline.quarter_index(label)
        if not any(calendar[phase][0] <= period // 4 <= calendar[phase][1]
                   for phase in ("train", "development")):
            raise ValueError("reference quarter outside training and development")
        release_day = date.fromisoformat(release)
        if release_day.isoformat() != release:
            raise ValueError("expected a YYYY-MM-DD release date")
        if release_day < baseline.quarter_end(period):
            raise ValueError("invalid observation release chronology")
        available = datetime.combine(release_day, time(23, 59, 59), RELEASE_ZONE).astimezone(timezone.utc)
        if available > score_freeze:
            raise ValueError("release outside the development archive")
        key = series, period, available
        if key in seen:
            raise ValueError("duplicate dated observation")
        seen.add(key)
        try:
            value = baseline.numeric(Decimal(growth)) if growth else None
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("growth is not a finite decimal") from exc
        # The C04 selector expects availability, publication and observation tuples.
        vintages.setdefault((series, period), []).append((available, available, value))
    return vintages


def frozen_training(vintages, series, training):
    freeze = baseline.timestamp(baseline.TRAIN_FREEZE)
    values = {}
    for (key, period), rows in vintages.items():
        if key == series and training[0] <= period // 4 <= training[1]:
            observation = baseline.select(rows, freeze)
            if observation is not None and observation[2] is not None:
                values[period] = observation[2]
    return values, baseline.ar1_fit(vintages, series, training, freeze)


def predictions(state, fit, steps):
    ar1 = None
    if fit["status"] == "fitted":
        ar1 = state
        for _ in range(steps):
            ar1 = fit["intercept"] + fit["slope"] * ar1
    return {"persistence": state, "ar1": ar1, "zero_growth": Fraction(0)}


def calibrate(values, fit, steps):
    # These are frozen-training residuals. Use the same number of transitions as
    # the forecast, even when the last visible state is older than the origin.
    errors = {model: [] for model in MODELS}
    for period, actual in sorted(values.items()):
        if period - steps in values:
            for model, prediction in predictions(values[period - steps], fit, steps).items():
                if prediction is not None:
                    errors[model].append(actual - prediction)
    result = {}
    for model, residuals in errors.items():
        offsets = None
        if len(residuals) >= MIN_INTERVAL_PAIRS:
            deciles = quantiles(residuals, n=10, method="inclusive")
            offsets = (deciles[0], deciles[-1])
        result[model] = {"count": len(residuals), "offsets": offsets}
    return result


def model_record(prediction, offsets):
    interval = [prediction + offset for offset in offsets] if offsets is not None else None
    return {"forecast": prediction, "interval_80": interval, "error": None, "covered": None}


def forecast(vintages, series, origin, horizon, development, values, fit, calibration):
    cutoff = datetime.combine(
        baseline.quarter_end(origin) + timedelta(days=baseline.ORIGIN_LAG_DAYS),
        time(23, 59, 59), timezone.utc,
    )
    if cutoff < baseline.timestamp(baseline.TRAIN_FREEZE):
        raise ValueError("forecast origin precedes training freeze")
    target = origin + horizon
    row = {
        "series": series, "origin": baseline.quarter_label(origin), "origin_cutoff": cutoff.isoformat(),
        "target": baseline.quarter_label(target), "horizon": horizon,
        "state_quarter": None, "state_available_at": None, "steps_from_state": None,
        "target_value": None, "target_available_at": None,
        "models": {model: model_record(None, None) for model in MODELS},
    }
    if not development[0] <= target // 4 <= development[1]:
        return row | {"score_status": "outside_development"}
    state = baseline.origin_state(vintages, series, origin, cutoff)
    if state is None:
        return row | {"score_status": "origin_state_unavailable"}
    state_period, (available, _, value) = state
    steps = target - state_period
    row.update(state_quarter=baseline.quarter_label(state_period),
               state_available_at=available.isoformat(), steps_from_state=steps)
    if steps not in calibration:
        calibration[steps] = calibrate(values, fit, steps)
    for model, prediction in predictions(value, fit, steps).items():
        row["models"][model] = model_record(prediction, calibration[steps][model]["offsets"])

    actual = baseline.select(
        vintages.get((series, target), []), baseline.timestamp(baseline.SCORE_FREEZE), first=True,
    )
    if actual is not None:
        row.update(target_available_at=actual[0].isoformat(), target_value=actual[2])
    if actual is None or actual[2] is None:
        return row | {"score_status": "target_unavailable"}
    if actual[0] <= cutoff:
        return row | {"score_status": "target_already_available"}
    if fit["status"] != "fitted":
        return row | {"score_status": "ar1_unfitted"}
    for result in row["models"].values():
        result["error"] = result["forecast"] - actual[2]
        if result["interval_80"] is not None:
            lower, upper = result["interval_80"]
            result["covered"] = lower <= actual[2] <= upper
    return row | {"score_status": "paired_scored"}


def summarize(rows):
    groups = []
    for series in SERIES:
        for horizon in baseline.HORIZONS:
            group = [r for r in rows if (r["series"], r["horizon"]) == (series, horizon)]
            scored = [r for r in group if r["score_status"] == "paired_scored"]
            models = {}
            for model in MODELS:
                results = [r["models"][model] for r in scored]
                errors = [result["error"] for result in results]
                intervals = [r for r in results if r["interval_80"] is not None]
                widths = [r["interval_80"][1] - r["interval_80"][0] for r in intervals]
                models[model] = {
                    "bias": mean(errors) if errors else None,
                    "mae": mean(map(abs, errors)) if errors else None,
                    "interval_80_count": len(intervals),
                    "interval_80_width": mean(widths) if widths else None,
                    "interval_80_coverage": mean(int(r["covered"]) for r in intervals) if intervals else None,
                }
            groups.append({
                "series": series, "horizon": horizon, "origin_count": len(group),
                "statuses": dict(sorted(Counter(r["score_status"] for r in group).items())),
                "paired_count": len(scored),
                "scored_steps_from_state": dict(sorted(Counter(r["steps_from_state"] for r in scored).items())),
                "models": models,
            })
    return groups


def replay(vintages, calendar):
    training = {}
    calibration = {series: {} for series in SERIES}
    rows = []
    development = calendar["development"]
    for series in SERIES:
        values, fit = frozen_training(vintages, series, calendar["train"])
        training[series] = {
            "growth_count": len(values),
            "first_quarter": baseline.quarter_label(min(values)) if values else None,
            "last_quarter": baseline.quarter_label(max(values)) if values else None,
            "fit": fit,
        }
        for origin in range(development[0] * 4, (development[1] + 1) * 4):
            for horizon in baseline.HORIZONS:
                rows.append(forecast(
                    vintages, series, origin, horizon, development, values, fit, calibration[series],
                ))
    return {
        "analysis": "retrospective_development_only",
        "fit_split": "train", "score_split": "development",
        "units": "real, seasonally adjusted quarter-on-quarter growth, percent",
        "train_freeze": baseline.TRAIN_FREEZE, "score_freeze": baseline.SCORE_FREEZE,
        "release_date_clock": "23:59:59 America/Toronto",
        "origin_lag_days": baseline.ORIGIN_LAG_DAYS, "horizons": baseline.HORIZONS,
        "training": training, "interval_calibration": calibration,
        "forecasts": rows, "scores": summarize(rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("growth_csv", type=Path)
    parser.add_argument("--summary", action="store_true", help="Omit observation and prediction rows.")
    args = parser.parse_args()
    try:
        raw = args.growth_csv.read_bytes()
        calendar = json.loads((ROOT / "protocol" / "study.json").read_text())["calendar"]
        vintages = load_vintages(raw, calendar)
        report = replay(vintages, calendar)
        local_dates = sorted({
            row[0].astimezone(RELEASE_ZONE).date() for rows in vintages.values() for row in rows
        })
        report["archive"] = {
            "csv_sha256": hashlib.sha256(raw).hexdigest(),
            "observation_count": sum(map(len, vintages.values())),
            "release_count": len(local_dates),
            "first_release_day": local_dates[0].isoformat() if local_dates else None,
            "last_release_day": local_dates[-1].isoformat() if local_dates else None,
        }
        if args.summary:
            rows = report.pop("forecasts")
            report["unscored_origins"] = [
                {key: row[key] for key in ("series", "origin", "horizon", "target", "score_status")}
                for row in rows if row["score_status"] != "paired_scored"
            ]
        print(json.dumps(report, indent=2, default=baseline.json_exact, allow_nan=False))
    except (OSError, TypeError, ValueError) as exc:
        parser.exit(1, f"Invalid baseline input: {exc}\n")


if __name__ == "__main__":
    main()
