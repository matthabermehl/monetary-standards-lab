"""Predict the next Canadian GDP and CPI release states using dated transitions."""
import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
from random import Random
from statistics import mean

from evidence.ingest.metadata import WDS, coordinate
from studies.fit.canada import panel
from studies.fit.cpi.archive import Month
from studies.fit.disclosure import vintages
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.signals import acquire, prices

GDP = ("expansion", "slowdown", "contraction", "recovery")
CPI = ("pressure", "normal")


def phase(growth, previous, threshold=.4):
    if growth < 0:
        return "contraction"
    if previous < 0:
        return "recovery"
    return "slowdown" if growth < threshold else "expansion"


def activity(editions, cutoff, threshold=.4):
    obs = []
    for day, rows in sorted(editions.items()):
        if date.fromisoformat(day) > cutoff:
            continue
        # Ratios only within an edition. Preserve the sign of the preceding first print.
        a, b, c = [float(row["Y"]) for row in rows[-3:]]
        growth = 100 * (c-b) / b
        previous = obs[-1]["growth"] if obs else 100 * (b-a) / a
        t = len(rows)-1
        obs.append(dict(period=targets.quarter(t), target=targets.quarter(t+1),
                        release=day, growth=growth, state=phase(growth, previous, threshold)))
    return obs


def next_month(d):
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def inflation(months, cutoff, threshold=3):
    obs = []
    for period, row in sorted(months.items()):
        if period < "2015-01" or row.available_on > cutoff:
            continue
        d = date.fromisoformat(period+"-01")
        prior = months[d.replace(year=d.year-1).isoformat()[:7]]
        if prior.available_on > row.available_on:
            raise ValueError("unreleased inflation base")
        growth = 100 * (row.tenths-prior.tenths) / prior.tenths
        obs.append(dict(period=period, target=next_month(d).isoformat()[:7],
                        release=row.available_on.isoformat(), growth=growth,
                        state="pressure" if growth > threshold else "normal"))
    return obs


def check_date(target, labels):
    if labels == GDP:
        return (bank.quarter_end(target) + timedelta(days=55)).isoformat()
    return next_month(date.fromisoformat(target+"-01")).replace(day=14).isoformat()


def forecast(obs, labels, warmup, strength=4):
    totals = Counter()
    cells = {s: Counter() for s in labels}
    calls = []
    for i, row in enumerate(obs):
        state = row["state"]
        if i:
            prev = obs[i-1]
            if prev["target"] != row["period"] or prev["release"] >= row["release"]:
                raise ValueError("missing, duplicated or unordered release")
            totals[state] += 1
            cells[prev["state"]][state] += 1
        if i < warmup:
            continue
        if labels == CPI:
            possible = labels
        elif state == "contraction":
            possible = ("contraction", "recovery")
        else:
            possible = ("expansion", "slowdown", "contraction")
        n = cells[state].total()
        freq = {s: (totals[s]+.5)/(i+.5*len(labels)) for s in labels}
        mass = sum(freq[s] for s in possible)
        prior = {s: freq[s]/mass if s in possible else 0 for s in labels}
        probs = {s: (cells[state][s]+strength*prior[s])/(n+strength) for s in labels}
        calls.append(dict(**row, transitions=i, matched=n, sparse=n < 10,
                          counts={s: cells[state][s] for s in labels}, probabilities=probs,
                          frequency=freq, feasible=prior,
                          persistence={s: int(s == state) for s in labels},
                          check_on=check_date(row["target"], labels)))
    return calls


def interval(deltas, block):
    """Paired circular block bootstrap, matching original sample length."""
    rng = Random(4321)
    n = len(deltas)
    draws = []
    for _ in range(1000):
        indices = [rng.randrange(n) for _ in range((n+block-1)//block)]
        draws.append(sum(deltas[(indices[i//block]+i%block) % n] for i in range(n))/n)
    draws.sort()
    return [draws[49], draws[949]]


def score(obs, calls, labels):
    outcomes = {r["period"]: r for r in obs}
    resolved = [(c, outcomes[c["target"]]["state"]) for c in calls if c["target"] in outcomes]
    if not resolved:
        raise ValueError("no resolved forecasts")
    losses = {}
    for method in ("matched", "frequency", "feasible", "persistence"):
        key = "probabilities" if method == "matched" else method
        # Binary Brier uses the event alone. Multiclass uses the sum.
        classes = labels if labels == GDP else labels[:1]
        losses[method] = [sum((c[key][s] - (s == y))**2 for s in classes) for c, y in resolved]
    calibration = {}
    for s in labels:
        pairs = [(c["probabilities"][s], int(y == s)) for c, y in resolved]
        bins = []
        for j in range(4):
            cell = [(p, y) for p, y in pairs if min(int(p*4), 3) == j]
            if cell:
                bins.append(dict(lower=j/4, n=len(cell), predicted=mean(p for p, y in cell),
                                 observed=mean(y for p, y in cell)))
        calibration[s] = dict(predicted=mean(p for p, y in pairs), observed=mean(y for p, y in pairs),
                              events=sum(y for p, y in pairs), bins=bins)
    return dict(n=len(resolved), start=resolved[0][0]["target"], end=resolved[-1][0]["target"],
                brier={k: mean(v) for k, v in losses.items()}, calibration=calibration,
                sparse=sum(c["sparse"] for c, y in resolved),
                delta90={k: interval([a-b for a, b in zip(losses["matched"], v, strict=True)],
                                     4 if labels == GDP else 12)
                         for k, v in losses.items() if k != "matched"})


def marginal_ranges(call, strength):
    """Conditional 90% marginal intervals with a fixed empirical prior."""
    rng = Random(926)
    result = {}
    for s, p in call["probabilities"].items():
        if p in (0, 1):
            result[s] = [p, p]
            continue
        total = call["matched"] + strength
        draws = sorted(rng.betavariate(total*p, total*(1-p)) for _ in range(10000))
        result[s] = [draws[499], draws[9499]]
    return result


def study(measure, data, cutoff, labels, thresholds):
    sensitivity = []
    warmup = 12 if labels == GDP else 36
    for threshold, weight in [(thresholds[0], 4), (thresholds[1], 4), (thresholds[2], 4),
                              (thresholds[0], 1), (thresholds[0], 12)]:
        obs = measure(data, cutoff, threshold)
        calls = forecast(obs, labels, warmup, weight)
        scores = score(obs, calls, labels)
        if not sensitivity:
            result = dict(forecasts=calls, latest=dict(calls[-1], ranges90=marginal_ranges(calls[-1], weight)),
                          scores=scores)
        sensitivity.append(dict(threshold=threshold, strength=weight, brier=scores["brier"],
                                state=calls[-1]["state"], probabilities=calls[-1]["probabilities"]))
    return dict(**result, sensitivity=sensitivity)


class Pending(Exception):
    """No new national accounts release member yet."""


def extension(folder, t, cutoff, fetch):
    """Look for a dated GDP member as soon as it appears, even before issue quarter-end."""
    requests = {"cube": targets.metadata_requests()["cube"]}
    end = bank.quarter_end(targets.quarter(t))
    limit = min(cutoff, bank.quarter_end(targets.quarter(t+1)))

    def read(get):
        cubes = get("cube")
        try:
            day, member, _ = acquire._vintage(cubes[0], limit, end)
        except ValueError as exc:
            if str(exc) == "no eligible release for the preceding quarter":
                raise Pending from exc
            raise
        mid, label = targets.MEMBERS["Y"]
        spec = panel.Spec(panel.VINTAGE, (1, 1, 1, mid, member),
                          ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                           panel.english_date(day.isoformat())))
        requests["metadata"] = (WDS+"getSeriesInfoFromCubePidCoord",
                                [dict(productId=spec.table, coordinate=coordinate(spec.members))])
        vector = acquire._vectors(cubes, {"Y": spec}, get("metadata"))["Y"]
        periods = panel.periods(count=t+1)
        requests["levels"] = acquire._slice([vector], periods[-1])
        values, _ = acquire._series(get("levels"), spec, vector, periods)
        return day.isoformat(), [{"Y": values[p]} for p in periods]

    if folder.exists():
        return wds.replay(folder, requests, read, require_timezone=True)
    if fetch:
        return wds.capture(folder, requests, read)
    raise Pending


def extend_prices(months, series, cutoff):
    for (period, value), stamp in zip(series["points"], series["updates"], strict=True):
        key = period[:7]
        day = acquire._published(stamp)
        if day > cutoff:
            continue
        if value*10 != round(value*10) or value <= 0 or day < next_month(date.fromisoformat(period)):
            raise ValueError("invalid CPI point")
        row = Month(round(value*10), day)
        if key in months and months[key].tenths != row.tenths:
            raise ValueError("CPI changed against archived release")
        months.setdefault(key, row)


def build(base, feed, folder, fetch=False):
    base, folder = Path(base), Path(folder)
    wds.outside_repository(folder)
    economy = feed.get("groups", {}).get("economy")
    if economy is not None and (economy.get("error") or not economy.get("checked")):
        raise ValueError("missing or stale economic data")
    stamp = economy["checked"] if economy is not None else feed["checked"]
    cutoff = min(acquire._today(), acquire._published(stamp), acquire._published(feed["checked"]))
    editions = vintages.load(base/"rolling-accounts", base/"signal-run/volumes",
                             base/"disclosure-run/archives/early")
    t = 119
    while bank.quarter_end(targets.quarter(t)) < cutoff:
        try:
            day, rows = extension(folder/targets.quarter(t), t, cutoff, fetch)
        except Pending:
            break
        editions[day] = rows
        t += 1
    months = prices.months(base/"signal-run/prices", "2026-09")
    saved = folder/"cpi.json"
    if saved.exists():
        for key, (value, stamp) in json.loads(saved.read_text()).items():
            if key <= "2026-09":
                raise ValueError("unexpected overlap with dated CPI base")
            months[key] = Month(value, date.fromisoformat(stamp))
    extend_prices(months, feed["series"]["cpi"], cutoff)
    result = dict(as_of=cutoff.isoformat(),
                  activity=study(activity, editions, cutoff, GDP, (.4, .25, .5)),
                  inflation=study(inflation, months, cutoff, CPI, (3, 2.5, 3.5)))
    folder.mkdir(parents=True, exist_ok=True)
    acquire_prices = {k: [v.tenths, v.available_on.isoformat()]
                      for k, v in months.items() if k > "2026-09"}
    prices._save(saved, (json.dumps(acquire_prices, sort_keys=True)+"\n").encode())
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("feed", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    raw = args.feed.read_text().removeprefix("window.PULSE = ").rstrip(";\n")
    result = build(args.base, json.loads(raw), args.folder, args.fetch)
    prices._save(args.folder/"regime.json", acquire._encoded(result))
    for key in ("activity", "inflation"):
        print(key, result[key]["latest"], result[key]["scores"]["brier"])


if __name__ == "__main__":
    main()
