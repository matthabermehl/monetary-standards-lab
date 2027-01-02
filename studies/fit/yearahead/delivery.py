"""Experimental local annual capital corrections. See delivery.md for scope."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from studies.fit.rolling.bank import quarter_end
from studies.fit.rolling.targets import DEVELOPMENT, quarter


@dataclass(frozen=True)
class Report:
    """One same-stage annual estimate, with optional cumulative spending and orders."""
    issued: date
    end: date
    plan: float
    booked: float | None = None
    orders: float | None = None

    def __post_init__(self):
        if self.issued >= self.end or not isfinite(self.plan) or self.plan <= 0:
            raise ValueError("Expected a positive annual estimate issued before close")


def known(current, series, results):
    """Pass a single account and reporting stage. Results map end to (release, amount)."""
    seen = set()
    for old in series:
        if old.end >= current.end or old.issued > current.issued or old.end not in results:
            continue
        release, actual = results[old.end]
        if release > current.issued:
            continue
        if release < old.end or old.end in seen:
            raise ValueError("Premature or duplicate annual close")
        seen.add(old.end)
        yield old, actual


def project(current, series, results):
    """Correct the estimate with the expanding mean realization ratio."""
    return current.plan * mean(a / r.plan for r, a in known(current, series, results))


def carry(current, series, results):
    """Combine current bookings with the immediately preceding year's remaining spend."""
    previous = current.end.replace(year=current.end.year - 1)
    for old, actual in known(current, series, results):
        if old.end == previous and old.booked is not None and current.booked is not None:
            return current.booked + (actual - old.booked)
    raise ValueError("No comparable prior remainder")


def committed(current, series, results):
    """Add the historical fraction of outstanding orders to spending already booked."""
    if current.booked is None or current.orders is None:
        raise ValueError("Need current spending and outstanding orders")
    fraction = mean((a - r.booked) / r.orders for r, a in known(current, series, results)
                    if r.orders and r.orders > 0 and r.booked is not None)
    return current.booked + current.orders * min(1, max(0, fraction))


def opening(corrected_base, carry_base, project_change):
    return mean((corrected_base, carry_base)) + project_change


def midyear(corrected, pace, last_actual, project_change):
    return mean((corrected, pace, last_actual + project_change))


@dataclass(frozen=True)
class Call:
    """One independent account in a complete issuer update, in common local units."""
    issuer: str
    account: str
    issued: date
    end: date
    plan: float
    corrected: float

    def __post_init__(self):
        if (self.issued >= self.end or self.plan <= 0 or
                not all(map(isfinite, (self.plan, self.corrected)))):
            raise ValueError("Invalid capital correction or late release")

    @property
    def pct(self):
        return 100 * (self.corrected / self.plan - 1)


@dataclass(frozen=True)
class Correction:
    """The derived part of a call that can be distributed without the accounts."""
    issuer: str
    account: str
    issued: date
    end: date
    pct: float


def active(calls, day):
    """A newer issuer release replaces the entire earlier portfolio."""
    calls = tuple(calls)
    latest = {}
    for call in calls:
        if call.issued > day:
            continue
        prior = latest.get(call.issuer, date.min)
        latest[call.issuer] = max(prior, call.issued)
    seen = set()
    for call in calls:
        if (call.issued != latest.get(call.issuer) or day > call.end or
                (day - call.issued).days > 230):
            continue
        key = call.issuer, call.account
        if key in seen:
            raise ValueError("Duplicate account in issuer update")
        seen.add(key)
        yield call


def signal(calls, day):
    """Equal issuer means of account percentage deviations. Negative is a shortfall."""
    local = defaultdict(list)
    for row in active(calls, day):
        local[row.issuer].append(row.pct)
    if not local:
        return {}
    return {"public_delivery": mean(map(mean, local.values())),
            "public_delivery_n": len(local)}


def replay(calls):
    """Map dated calls to each development issue. Empty rows preserve missingness."""
    calls = tuple(calls)
    return {quarter(t): signal(calls, quarter_end(quarter(t))) for t in DEVELOPMENT}


SUMMARY = Path(__file__).with_name("delivery-summary.json")


def load(path=SUMMARY):
    """Reconstruct the published issues and check dates, contributors and percentages."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    calls = {}
    for key, item in data["calls"].items():
        issued = date.fromisoformat(item["issued"])
        end = date.fromisoformat(item["end"])
        if (issued >= end or not isfinite(item["pct"]) or not item["sources"] or
                any(not url.startswith("https://") for url in item["sources"])):
            raise ValueError(f"Invalid delivery record for {key}")
        calls[key] = Correction(item["issuer"], item["account"], issued, end, item["pct"])
    rows = replay(calls.values())
    if set(rows) != set(data["issues"]):
        raise ValueError("Incomplete delivery issue calendar")
    used = set()
    for issue, signal_row in rows.items():
        available = set(active(calls.values(), quarter_end(issue)))
        keys = sorted(k for k, call in calls.items() if call in available)
        used.update(keys)
        if not keys or data["issues"][issue] != dict(signal_row, contributors=keys):
            raise ValueError(f"Delivery inputs do not reproduce {issue}")
    if used != set(calls):
        raise ValueError("Unused delivery record")
    return rows
