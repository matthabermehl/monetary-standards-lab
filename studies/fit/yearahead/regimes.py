"""A dated business investment alert and a separate inflation watch."""
from calendar import monthrange
from datetime import date
from math import isfinite

from studies.fit.rolling.bank import period, quarter_end, quarter_index


def _checks(as_of):
    """Calendar review deadlines over the next year, never presumed release dates."""
    months = []
    for i in range(12):
        year, month = divmod(as_of.month + i, 12)
        year += as_of.year
        month += 1
        months.append(date(year, month, monthrange(year, month)[1]).isoformat())
    return [
        dict(event="monthly_cpi", review_by=months,
             action="Check published 12-month inflation and the next complete quarterly mean."),
        dict(event="boc_decision", review_by=months,
             action="Record rate, guidance and target changes on announcement."),
        dict(event="fiscal_commitment", review_by=months,
             action="Distinguish funded commitments, delivery dates and actual outlays."),
        dict(event="monthly_activity", review_by=months,
             action="Check factory sales, orders, energy exports and machinery imports. Record release dates and flag gaps."),
        dict(event="provincial_plans", review_by=months[2::3],
             action="On survey release, update plans, preliminary estimates and first actuals separately. Flag stale plans."),
        dict(event="quarterly_accounts", review_by=months[2::3],
             action="Refresh B and H with the new vintage and issue a separate forecast."),
        dict(event="annual_revision", review_by=[next(d for d in months if d.endswith("-12-31"))],
             action="Audit benchmark, definitions and revisions. Preserve old forecasts and scores."),
    ]


def _level(history, key, t):
    value = history.get(period(t), {}).get(key)
    if value is not None and (not isfinite(value) or value <= 0):
        raise ValueError(f"invalid {key} level at {period(t)}")
    return value


def assess(history, issue):
    """Use only observations before issue in its own dated history. Units are percent."""
    q = quarter_index(issue)
    as_of = quarter_end(issue)

    def growth(key, lag):
        end, base = _level(history, key, q-1), _level(history, key, q-1-lag)
        if end is not None and base is not None:
            return float(100 * (end - base) / base)

    features = {}
    for key, name in (("B", "business_2q_pct"), ("H", "housing_2q_pct")):
        value = growth(key, 2)
        if value is not None:
            features[name] = value

    # The last confirmed pair determines the current state. Do not bridge gaps.
    state, confirmed = "unknown", None
    for t in range(q-1, quarter_index("1997Q1")+1, -1):
        a, b, c = (_level(history, "B", t-i) for i in (2, 1, 0))
        if None in (a, b, c):
            break
        if a > b > c or a <= b <= c:
            state = "investment_stress" if a > b else "normal"
            confirmed = period(t)
            features["investment_stress"] = float(a > b)
            break

    inflation = growth("CPI", 4)
    watch = "unknown"
    if inflation is not None:
        watch = "below" if inflation < 1 else "above" if inflation > 3 else "inside"
    return dict(as_of=as_of.isoformat(), reference=period(q-1), state=state,
                confirmed_through=confirmed, features=features, inflation_yoy_pct=inflation,
                inflation_watch=watch, checks=_checks(as_of))


def warning_report(histories, actuals):
    """Forecast a fall from q to q+4, paired on complete cases. Track new warnings separately."""
    counts = {name: dict(hit=0, false_alarm=0, miss=0, correct_quiet=0)
              for name in ("alert", "persistence", "quiet")}
    starts = dict(alert=[], persistence=[], decline=[])
    issues = {}
    paired = 0
    for issue, history in sorted(histories.items()):
        q = quarter_index(issue)
        state = assess(history, issue)["state"]
        base = _level(history, "B", q-5)
        latest = _level(history, "B", q-1)
        actual = actuals.get(issue, {}).get("B")
        if actual is not None and not isfinite(actual):
            raise ValueError(f"invalid annual B growth for {issue}")
        row = dict(alert=None if state == "unknown" else state == "investment_stress",
                   persistence=None if None in (base, latest) else latest < base,
                   quiet=False, decline=None if actual is None else actual < 0)
        issues[issue] = row
        previous = issues.get(period(q-1), {})
        for name in starts:
            if row[name] and previous.get(name) is False:
                starts[name].append(issue)
        if None in row.values():
            continue
        paired += 1
        for name, score in counts.items():
            if row[name]:
                score["hit" if row["decline"] else "false_alarm"] += 1
            else:
                score["miss" if row["decline"] else "correct_quiet"] += 1
    return dict(paired=paired, counts=counts, starts=starts, issues=issues)


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    from . import accounts

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bank", "accounts", "cpi"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    histories, actuals, _ = accounts.load(args.bank, args.accounts, args.cpi)
    print(json.dumps(warning_report(histories, actuals), indent=2, allow_nan=False))
