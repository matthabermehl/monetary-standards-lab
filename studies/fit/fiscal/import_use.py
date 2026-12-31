"""Reclassify settled import cash using dated Canadian end-use proxies."""

import argparse
import csv
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path

from studies.fit.network.allocation import split


USES = ("household", "equipment", "intermediate", "residual")
CANADIAN_BPS = (1565, 1509, 4300, 2626)
ALL_HOUSEHOLD_BPS = (10000, 0, 0, 0)
YEARS = range(2000, 2014)
VECTORS = (62305779, 62305780, 62305781)
DATES = {f"{year}-{month:02d}-01" for year in YEARS for month in (1, 4, 7, 10)}


def allocate(total_ticks: int, *, all_household: bool = False) -> dict[str, int]:
    """Partition the same integer cash total. No purchases or prices change."""
    weights = ALL_HOUSEHOLD_BPS if all_household else CANADIAN_BPS
    return dict(zip(USES, split(total_ticks, weights), strict=True))


def _annual_shares(chart):
    rows = csv.reader(chart.splitlines())
    next(rows)
    if tuple(next(rows)[1:]) != (
        "Intermediate goods", "Consumption goods", "Capital goods", "Passenger motor cars"
    ):
        raise ValueError("unexpected merchandise chart columns")
    shares = {}
    for row in rows:
        if not row or not row[0].isdecimal() or int(row[0]) not in YEARS:
            continue
        year = int(row[0])
        if year in shares or len(row) != 5:
            raise ValueError("duplicate or incomplete merchandise year")
        intermediate, consumption, capital, cars = (Fraction(value) / 100 for value in row[1:])
        values = (consumption, capital, intermediate, cars)
        if min(values) < 0 or sum(values) > 1:
            raise ValueError("invalid merchandise shares")
        shares[year] = (consumption, capital, intermediate)
    if set(shares) != set(YEARS):
        raise ValueError("missing training merchandise years")
    return shares


def _nominal_imports(payload):
    vectors = {}
    for record in payload:
        source = record["object"]
        vector = source["vectorId"]
        if record["status"] != "SUCCESS" or source["responseStatusCode"] != 0:
            raise ValueError("unsuccessful national imports request")
        if vector not in VECTORS or vector in vectors or source["productId"] != 36100104:
            raise ValueError("unexpected imports vector")
        member = 26 + VECTORS.index(vector)
        if source["coordinate"] != f"1.2.1.{member}.0.0.0.0.0.0":
            raise ValueError("unexpected imports vector coordinate")
        quarters = {}
        for row in source["vectorDataPoint"]:
            date = row["refPer"]
            value = row["value"]
            if (date not in DATES or date in quarters or not isinstance(value, Decimal)
                    or not value.is_finite() or value <= 0 or value != int(value)
                    or row["frequencyCode"] != 9 or row["scalarFactorCode"] != 6
                    or row["statusCode"] != 0 or row["securityLevelCode"] != 0):
                raise ValueError("invalid national imports observation")
            quarters[date] = int(value)
        if set(quarters) != DATES:
            raise ValueError("missing training imports quarters")
        vectors[vector] = quarters
    if set(vectors) != set(VECTORS):
        raise ValueError("missing training imports vectors")
    total, goods, services = (vectors[vector] for vector in VECTORS)
    if any(total[date] != goods[date] + services[date] for date in DATES):
        raise ValueError("imports fail goods and services identity")
    return total, goods


def estimate(folder: Path) -> tuple[int, ...]:
    """Recompute published weights from archived 2000–2013 coverage."""
    shares = _annual_shares((folder / "bec-shares.csv").read_text(encoding="utf-8-sig"))
    total, goods = _nominal_imports(json.loads(
        (folder / "imports-nominal.json").read_bytes(), parse_float=Decimal, parse_int=Decimal,
    ))
    # All national account amounts have the same scale and annualization.
    # Multiplying by a quarter and expressing in CAD cancels in this ratio.
    gross = sum(total.values())
    covered = tuple(
        round(10000 * sum(shares[int(date[:4])][i] * goods[date] for date in goods) / gross)
        for i in range(3)
    )
    return (*covered, 10000 - sum(covered))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    result = estimate(parser.parse_args().archive)
    if result != CANADIAN_BPS:
        raise SystemExit(f"source weights differ from frozen weights {result}")
    print(dict(zip(USES, result, strict=True)))
