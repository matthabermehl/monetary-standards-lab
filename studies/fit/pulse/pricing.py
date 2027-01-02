"""Historical Montréal Exchange COA settlements against realized CORRA, 2023–26."""
import argparse
import csv
import hashlib
import json
from datetime import date
from math import prod
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

INDEX = "CORRA.COMPOUNDED.INDEX"
RATE = "AVG.INTWO"
TARGET = "V39079"
BANK = (f"https://www.bankofcanada.ca/valet/observations/{RATE},{INDEX},{TARGET}"
        "/json?start_date=2022-01-01&end_date=2026-12-31")
MX = "https://www.m-x.ca/en/trading/data/historical"


def sources():
    yield "bank.json", BANK
    for year in range(2023, 2027):
        # Broad requests sometimes stop before the last December session.
        for a, b in [('01-01', '06-30'), ('07-01', '12-31'), ('12-29', '12-31')]:
            yield f"{year}-{a}.csv", f"{MX}?from={year}-{a}&symbol=COA&to={year}-{b}&dnld=1"


def contract(origin, lead):
    def shift(n):
        year, m = divmod(origin.month - 1 + n, 12)
        return date(origin.year + year, m + 1, 1)
    month = shift(lead)
    code = "FGHJKMNQUVXZ"[month.month - 1]
    return f"COA{code}{month:%y}", f"{month:%Y-%m}", f"{shift(lead+1):%Y-%m}"


def check_expiry(expiry, expected_month, end):
    if expiry[:7] != expected_month or (end and date.fromisoformat(expiry) != end):
        raise ValueError(f"expiry mismatch {expiry} vs {expected_month}, {end}")


def annualized(start, end, days):
    return (end / start - 1) * 36500 / days


def flat(days, rate):
    factor = prod(1 + (b-a).days * rate / 36500 for a, b in zip(days, days[1:]))
    return annualized(1, factor, (days[-1] - days[0]).days)


def implied(price):
    if not 0 < price < 200:
        raise ValueError("unpriced contract")
    return 100 - price


def available(fixes, origin):
    # CORRA for a transaction date is published the next business day.
    return fixes[max(day for day in fixes if day < origin)]


def errors(rows):
    if not rows:
        return {"n": 0}
    def mae(field):
        return round(mean(abs(r[field] - r["realized"]) for r in rows) * 100, 4)
    return dict(n=len(rows), mae_bp=mae("implied"), corra_mae_bp=mae("corra"),
                policy_mae_bp=mae("policy"),
                bias_implied_minus_realized_bp=round(mean(r["implied"] - r["realized"] for r in rows) * 100, 4),
                wins_vs_corra=sum(abs(r["implied"] - r["realized"]) <
                                  abs(r["corra"] - r["realized"]) for r in rows))


def replay(root):
    data = json.loads((root / "bank.json").read_bytes())
    for key, name in [(INDEX, "CORRA Compounded Index"), (RATE, "Canadian Overnight Repo Rate Average (CORRA)"),
                      (TARGET, "Target for the overnight rate (business daily)")]:
        if data["seriesDetail"][key]["label"] != name:
            raise ValueError(key)
    def series(key):
        return {date.fromisoformat(r["d"]): float(r[key]["v"]) for r in data["observations"]
                if r.get(key, {}).get("v") is not None}
    index, fixes, policy = map(series, [INDEX, RATE, TARGET])
    days = sorted(index)
    if days[-1] != date(2026, 12, 31):
        raise ValueError("check coverage")
    for a, b in zip(days, days[1:]):
        if abs(annualized(index[a], index[b], (b-a).days) - fixes[a]) > .0005:
            raise ValueError(f"check daily compounding and missing days at {a}")
    first, last = {}, {}
    for day in days:
        first.setdefault(str(day)[:7], day)
        if day.year >= 2023:
            last[str(day)[:7]] = day
    if len(last) != 48:
        raise ValueError("incomplete calendar")
    quotes = {}
    for path, _ in sources():
        if path.endswith(".csv"):
            with (root / path).open() as stream:
                for row in csv.DictReader(stream):
                    key = date.fromisoformat(row["Date"]), row["Symbol"]
                    value = row["Expiry Date"], float(row["Settlement Price"]), int(row["Volume"])
                    if quotes.setdefault(key, value) != value:
                        raise ValueError(f"conflicting quotes for {key}")
    rows = []
    for origin in last.values():
        for lead in (1, 2, 3):
            symbol, month, following = contract(origin, lead)
            expiry, price, volume = quotes[origin, symbol]
            start, end = first.get(month), first.get(following)
            quoted_expiry = expiry
            if end and expiry != str(end):
                check_expiry(expiry, following, None)
                # COAU23 initially showed October 2. Require confirmation of any
                # revised date in the contract's own last trading session.
                expiry = quotes[last[month], symbol][0]
            check_expiry(expiry, following, end)
            r = dict(origin=str(origin), lead=lead, symbol=symbol, month=month,
                     quoted_expiry=quoted_expiry, expiry=expiry, settlement=price, implied=round(implied(price), 6),
                     volume=volume, known_corra=available(fixes, origin),
                     known_target=policy[max(d for d in policy if d <= origin)])
            if end:
                calendar = [d for d in days if start <= d <= end]
                r.update(start=str(start), realized=annualized(index[start], index[end], (end-start).days),
                         corra=flat(calendar, r["known_corra"]), policy=flat(calendar, r["known_target"]))
            rows.append(r)
    results = {}
    for lead in (1, 2, 3):
        cohort = [r for r in rows if r["lead"] == lead and "realized" in r]
        results[lead] = dict(all=errors(cohort), positive_volume=errors([r for r in cohort if r["volume"]]),
                             by_origin_year={y: errors([r for r in cohort if r["origin"].startswith(str(y))])
                                             for y in range(2023, 2027)})
    # Expiry-day daily summaries can carry stale marks. Diagnose rather
    # than substitute these prices for the underlying compounded index.
    differences = {}
    for row in rows:
        key = date.fromisoformat(row["expiry"]), row["symbol"]
        if row["lead"] == 1 and "realized" in row and key in quotes:
            differences[row["symbol"]] = round((implied(quotes[key][1]) - row["realized"]) * 100, 5)
    return dict(results=results, latest=rows[-3:], rows=rows, expiry_gaps_bp=differences,
                inputs={name: dict(url=url, sha256=hashlib.sha256((root/name).read_bytes()).hexdigest())
                        for name, url in sources()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        args.root.mkdir(parents=True, exist_ok=True)
        for filename, url in sources():
            with urlopen(url, timeout=60) as response:
                (args.root / filename).write_bytes(response.read())
    report = replay(args.root)
    (args.root / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ["results", "latest"]}, indent=2))
