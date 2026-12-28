"""Compare the historical Daily tables and the independent WDS extraction."""
from collections import Counter
from decimal import Decimal

from .panel import DATES, periods, quarter

KEYS = {"real_gdp_growth_qoq": "Y", "real_household_consumption_growth_qoq": "C"}


def compare(rows, newspaper):
    target = {(key, period.replace("-", ""), released): rate for key, period, released, rate in rows}
    if len(target) != len(rows):
        raise ValueError("duplicate WDS observation")
    # Each modern Daily has six q/q comparisons including the headline quarter.
    quarters = [quarter(p).replace("-", "") for p in periods()]
    needed = {(key, q, day) for i, day in enumerate(DATES) for key in ("C", "Y")
              for q in quarters[65 + i:71 + i]}
    remaining = needed.copy()
    counts = Counter()
    max_error = Decimal(0)
    for row in newspaper:
        day = row["available_at"]
        if day not in DATES or row["measure"] not in KEYS:
            continue
        key = KEYS[row["measure"]], row["observed_period"], day
        if key not in remaining or key not in target:
            raise ValueError(f"duplicate or unmatched release {key}")
        concept = "household_final_consumption" if key[0] == "C" else "expenditure_gdp_at_market_prices"
        if (row["geography"], row["concept"], row["vintage"]) != ("Canada", concept, day):
            raise ValueError(f"inconsistent release metadata {key}")
        remaining.remove(key)
        basis = "chained_2007" if day < "2018-11-30" else "chained_2012"
        if (row["unit"], row["volume_basis"], row["status"], row["seasonal_basis"]) != (
                "fraction_qoq", basis, "observed", "seasonally adjusted at annual rates"):
            raise ValueError(f"unmatched concepts {key}")
        transform = row["transform_id"]
        bound = {"same_release_volume_ratio": Decimal(0),
                 "published_quarter_percent": Decimal(".05")}[transform]
        diff = abs(target[key] - Decimal(row["value"]) * 100)
        if diff > bound:
            raise ValueError(f"unreconciled growth for {key}")
        counts[transform] += 1
        max_error = max(max_error, diff)
    if remaining:
        raise ValueError("missing dated Daily comparisons")
    return dict(counts=counts, max_absolute_difference_pp=float(max_error))
