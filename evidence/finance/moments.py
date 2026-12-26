"""Measure synthetic household-finance series without importing publisher observations."""
import argparse
from datetime import date, datetime
from fractions import Fraction
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {
    "advances": "lending-volumes and lending-rates",
    "loan_stock": "lending-volumes and lending-rates",
    "scheduled_service": "household-debt-service",
    "disposable_income": "household-sector",
    "cmhc_delinquency": "mortgage-delinquency",
}
ADVANCE_EVENTS = {"new_credit", "new_draw", "renewal", "refinancing"}
MISSING = "not_yet_available"


def require_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("required text field is blank or invalid")
    return value


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("timestamps require explicit UTC offsets")
    return parsed


def cents(value):
    if type(value) is not int or value < 0:
        raise ValueError("CAD cents fields require nonnegative integers")
    return value


def unique_rows(rows, field):
    by_key = {require_text(row[field]): row for row in rows}
    if len(by_key) != len(rows):
        raise ValueError(f"duplicate {field} within a vintage")
    return by_key


def percentage(numerator, denominator):
    return Fraction(100 * numerator, denominator) if denominator else None


def weighted_rate(rows, amount_field):
    """Return quoted annual percentage, using cents as weights and bps as prices."""
    amounts = [cents(row[amount_field]) for row in rows]
    rates = [row.get("annual_rate_bps") for row in rows]
    if any(rate is not None and type(rate) is not int for rate in rates):
        raise ValueError("annual rate must be expressed in integer basis points")
    total = sum(amounts)
    if not total or any(amount and rate is None for amount, rate in zip(amounts, rates)):
        return None
    return Fraction(sum(amount * rate for amount, rate in zip(amounts, rates) if amount), 100 * total)


def measure_advances(rows, start, end):
    if rows is None:
        return {"status": MISSING, "total_cents": None, "weighted_annual_rate_pct": None}
    by_event = {}
    for row in unique_rows(rows, "transaction_id").values():
        day = date.fromisoformat(row["advanced_on"])
        event = row["event"]
        if not start <= day <= end or event not in ADVANCE_EVENTS:
            raise ValueError("invalid advance event or quarter")
        by_event[event] = by_event.get(event, 0) + cents(row["amount_cents"])
    rate = weighted_rate(rows, "amount_cents")
    total = sum(by_event.values())
    return {"status": "measured" if rate is not None else "no_advances" if not total else "rate_unavailable",
            "total_cents": total, "by_event_cents": dict(sorted(by_event.items())),
            "weighted_annual_rate_pct": rate}


def measure_outstanding(rows):
    if rows is None:
        return {"status": MISSING, "balance_cents": None, "weighted_annual_rate_pct": None}
    unique_rows(rows, "loan_id")
    balance = sum(cents(row["balance_cents"]) for row in rows)
    rate = weighted_rate(rows, "balance_cents")
    return {"status": "measured" if rate is not None else "no_balances" if not balance else "rate_unavailable",
            "balance_cents": balance, "weighted_annual_rate_pct": rate}


def measure_debt_service(schedule, income, start, end):
    if schedule is None or income is None:
        return {"status": MISSING, "scheduled_service_pct": None}
    invoices = unique_rows(schedule, "invoice_id")
    households = unique_rows(income, "household_id")
    principal = interest = 0
    for row in invoices.values():
        if not start <= date.fromisoformat(row["scheduled_on"]) <= end:
            raise ValueError("scheduled payment outside reporting quarter")
        if row["household_id"] not in households:
            raise ValueError("scheduled payment lacks a matching household income row")
        principal += cents(row["scheduled_principal_cents"])
        interest += cents(row["scheduled_interest_cents"])
    population_income = sum(cents(row["disposable_income_cents"]) for row in households.values())
    return {
        "status": "measured" if population_income else "no_income_denominator",
        "scheduled_principal_cents": principal, "scheduled_interest_cents": interest,
        "disposable_income_cents": population_income,
        "scheduled_service_pct": percentage(principal + interest, population_income),
    }


def measure_delinquency(rows, end, threshold_days=90):
    """Classify positive-balance loans using exact days since oldest unpaid due date."""
    result = {"threshold_calendar_days": threshold_days, "loan_count_rate_pct": None,
              "balance_rate_pct": None}
    if rows is None:
        return result | {"status": MISSING}, []
    if type(threshold_days) is not int or threshold_days < 1:
        raise ValueError("calendar-day threshold must be a positive integer")
    count = balance = delinquent_count = delinquent_balance = 0
    missing = []
    for loan_id, row in unique_rows(rows, "loan_id").items():
        amount = cents(row["balance_cents"])
        if amount == 0:
            continue
        count += 1
        balance += amount
        state, due = row["arrears_state"], row["oldest_unpaid_due_on"]
        if state == "missing_due_date" and due is None:
            missing.append({"loan_id": loan_id, "days_past_due": None, "balance_cents": amount,
                            "reason": "oldest_unpaid_due_date_unavailable"})
        elif state == "unpaid" and due is not None:
            days = (end - date.fromisoformat(due)).days
            if days < 0:
                raise ValueError("oldest unpaid due date cannot be after the balance snapshot")
            if days >= threshold_days:
                delinquent_count += 1
                delinquent_balance += amount
        elif state != "current" or due is not None:
            raise ValueError("invalid delinquency state or conflicting due date")
    unknown_balance = sum(row["balance_cents"] for row in missing)
    count_bounds = [percentage(delinquent_count, count),
                    percentage(delinquent_count + len(missing), count)]
    balance_bounds = [percentage(delinquent_balance, balance),
                      percentage(delinquent_balance + unknown_balance, balance)]
    result.update(
        status="no_eligible_loans" if not count else "incomplete_days" if missing else "measured",
        eligible_loan_count=count, eligible_balance_cents=balance,
        delinquent_loan_count=None if missing else delinquent_count,
        delinquent_balance_cents=None if missing else delinquent_balance,
        unknown_day_loan_count=len(missing), unknown_day_balance_cents=unknown_balance,
        count_rate_bounds_pct=count_bounds if count else None,
        balance_rate_bounds_pct=balance_bounds if balance else None,
    )
    if not missing:
        result.update(loan_count_rate_pct=count_bounds[0], balance_rate_pct=balance_bounds[0])
    return result, missing


def series_at(fixture, end, cutoff):
    visible, seen = {}, set()
    for entry in fixture["vintages"]:
        kind = entry["series"]
        if kind not in SOURCES or kind == "cmhc_delinquency":
            raise ValueError("unexpected series in the synthetic cache")
        available = timestamp(entry["available_at"])
        if available.date() < end:
            raise ValueError("series release precedes the balance reference date")
        key = kind, available
        if key in seen:
            raise ValueError("duplicate series release vintage")
        seen.add(key)
        if (available <= cutoff
                and (kind not in visible or available > visible[kind][0])):
            visible[kind] = (available, entry["rows"])
    return visible


def build_report(fixture, cutoff, development):
    if fixture.get("data_class") != "synthetic" or fixture.get("currency") != "CAD":
        raise ValueError("the finance measures require a synthetic CAD cache")
    start, end = (date.fromisoformat(fixture[key]) for key in ("period_start", "period_end"))
    bounds = {1: (3, 31), 4: (6, 30), 7: (9, 30), 10: (12, 31)}
    if (not development[0] <= start.year <= development[1] or start.day != 1
            or start.month not in bounds or end != date(start.year, *bounds[start.month])):
        raise ValueError("requires an entire calendar quarter within the development split")
    visible = series_at(fixture, end, cutoff)
    data = {kind: value[1] for kind, value in visible.items()}
    source_log = {
        key: {"catalog_source": source, "status": "available" if key in visible else MISSING,
              "available_at": visible[key][0].isoformat() if key in visible else None}
        for key, source in SOURCES.items()
    }
    source_log["cmhc_delinquency"].update(
        status="unavailable", reason="publisher validation observations are excluded from the synthetic cache")
    delinquency, missing = measure_delinquency(data.get("loan_stock"), end)
    context = {
        "data_class": "synthetic", "currency": "CAD", "split": "development",
        "geography": require_text(fixture["geography"]), "coverage": require_text(fixture["coverage"]),
        "period_start": start.isoformat(), "period_end": end.isoformat(), "as_of": cutoff.isoformat(),
    }
    report = context | {
        "series": source_log,
        "advances": measure_advances(data.get("advances"), start, end),
        "outstanding": measure_outstanding(data.get("loan_stock")),
        "debt_service": measure_debt_service(data.get("scheduled_service"), data.get("disposable_income"),
                                             start, end),
        "delinquency": delinquency,
    }
    return report, context | {"missing_days": missing}


def write_private_crosswalk(target, crosswalk):
    resolved = target.resolve()
    if resolved.is_relative_to(ROOT) and not resolved.is_relative_to(ROOT / "private"):
        raise ValueError("crosswalk must be outside the repository or under its ignored private directory")
    # Exclusive create avoids overwriting any file and bypasses umask defaults safely.
    with os.fdopen(os.open(resolved, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as output:
        json.dump(crosswalk, output, indent=2)
        output.write("\n")


def report_value(value):
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else float(value)
    raise TypeError("unsupported report value")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="ISO timestamp with UTC offset")
    parser.add_argument("--fixture", type=Path, default=HERE / "synthetic-quarter.json")
    parser.add_argument("--private-crosswalk", type=Path, help="New path outside tracked files")
    args = parser.parse_args()
    try:
        fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
        study = json.loads((ROOT / "protocol" / "study.json").read_text(encoding="utf-8"))
        report, crosswalk = build_report(fixture, timestamp(args.as_of), study["calendar"]["development"])
        if args.private_crosswalk:
            write_private_crosswalk(args.private_crosswalk, crosswalk)
        print(json.dumps(report, indent=2, default=report_value, allow_nan=False))
    except (KeyError, TypeError, OSError, ValueError) as exc:
        sys.exit(f"Invalid finance cache or export request: {exc}")


if __name__ == "__main__":
    main()
