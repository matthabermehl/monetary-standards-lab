"""Reissue the frozen fiscal forecast with public information through q-1."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import fmean
from subprocess import check_output

from studies.fit.adaptive import conditions
from studies.fit.fiscal import fit, replay as fiscal
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as prior
from studies.fit.rolling import published
from studies.fit.rolling.bank import quarter_index, quarter_end
from studies.fit.rolling.targets import quarter
from studies.fit.yearahead import structural, replay, issue
from . import combine

FIRST = quarter_index("1997Q1")


def index(q):
    return quarter_index(q) - FIRST


def dates(q, length):
    return [quarter(i) for i in range(index(q) - length, index(q))]


def adjust(q, core, sims):
    now = sims.get(q)
    prev = [sims.get(i) for i in dates(q, 4)]
    step = None if now is None or prev[-1] is None else combine.forecast(core, now, prev[-1])
    trailing = None if now is None or None in prev else combine.forecast(core, now, fmean(prev))
    return dict(rolling=now, step=step, trailing=trailing)


def decode(obj, code, start, end):
    label = {"IEXE0101": "USD_NOON", "FXUSDCAD": "USD/CAD"}[code]
    if obj["seriesDetail"][code]["label"] != label:
        raise ValueError("wrong exchange rate")
    rates = {}
    for obs in obj["observations"]:
        d = date.fromisoformat(obs["d"]).isoformat()
        v = float(obs[code]["v"])
        if d in rates or not start <= d <= end or not isfinite(v) or v <= 0:
            raise ValueError("invalid exchange-rate row")
        rates[d] = v
    return rates


def exchange(folder, last, capture=False):
    """Arithmetic mean over published business days. Historical rates are proxies."""
    outside_repository(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rates = {}
    for code, first, stop in (
        ("IEXE0101", "2013-10-01", "2017-03-31"),
        ("FXUSDCAD", "2017-04-01", quarter_end(last).isoformat()),
    ):
        if first > quarter_end(last).isoformat():
            continue
        stop = min(stop, quarter_end(last).isoformat())
        key = folder / f"{code}-{stop}"
        url = f"https://www.bankofcanada.ca/valet/observations/{code}/json?start_date={first}&end_date={stop}"
        if capture and not key.with_suffix(".json").exists():
            raw = check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "45", url])
            decode(json.loads(raw), code, first, stop)
            with key.with_suffix(".raw").open("xb") as dest:
                dest.write(raw)
            with key.with_suffix(".json").open("x") as dest:
                json.dump(
                    dict(
                        url=url,
                        sha256=sha256(raw).hexdigest(),
                        captured=datetime.now(timezone.utc).isoformat(),
                    ),
                    dest,
                )
        record = replay.read(key.with_suffix(".json"))
        raw = key.with_suffix(".raw").read_bytes()
        if record["url"] != url or record["sha256"] != sha256(raw).hexdigest():
            raise ValueError("exchange-rate capture changed")
        rates.update(decode(json.loads(raw), code, first, stop))
    quarterly = {}
    for i in range(prior.END, index(last) + 1):
        lo, hi = quarter_end(quarter(i - 1)), quarter_end(quarter(i))
        days = sorted(d for d in rates if lo.isoformat() < d <= hi.isoformat())
        anchors = [lo, *map(date.fromisoformat, days), hi]
        if len(days) < 55 or max(b - a for a, b in zip(anchors, anchors[1:])) > timedelta(days=7):
            raise ValueError(f"incomplete business-day coverage for {quarter(i)}")
        quarterly[quarter(i)] = fmean(rates[d] for d in days)
    return quarterly


def prepare(training, snapshot, fx):
    """PR21 fiscal baseline with published household consumption and CPI proxies."""
    q = index(snapshot["issue"])
    if q < 72 or set(snapshot["history"]) != {quarter(t) for t in range(q)}:
        raise ValueError("need a consecutive issue history through q-1")
    data = {
        k: {
            "C": row["C"],
            "PCPI": row["CPI"],
            "USCANPFX": 1 / fx[k] if index(k) >= prior.END else None,
        }
        for k, row in snapshot["history"].items()
    }
    news = published.observations(data, q - 1)
    p = training.policy
    span = range(prior.END + 1, q + 5)
    signals = p.signals + tuple(
        replace(p.signals[-1], foreign_demand=1.0, fx=news[min(t - 1, q - 1)].cad_per_usd)
        for t in span
    )
    census = p.census + tuple(
        replace(p.census[-1], quarter=quarter(t), natural=0, immigrants=0, temporary_change=0)
        for t in span
    )
    policy = replace(
        p,
        signals=signals,
        census=census,
        staff=p.staff + p.staff[-1:] * len(span),
        deterioration=p.deterioration + (0,) * len(span),
    )
    return published.Case(
        policy,
        training.signals + (conditions.Signal(),) * len(span),
        training.labour + training.labour[-1:] * len(span),
        training.conversion,
        published.Extension(news),
    )


def population(case):
    """Change only total population using the 67 training transitions."""
    base = case.policy.census
    end = prior.END
    growth = (base[end].total / base[0].total) ** (1 / end)
    census = base[: end + 1] + tuple(
        replace(base[i], total=round(base[end].total * growth ** (i - end)))
        for i in range(end + 1, len(base))
    )
    return replace(case, policy=replace(case.policy, census=census))


def simulations(snapshots, fx, paths, output, jobs=2, *, trend=False):
    """Suppress an entire issue if a world failed. Use the original 32 shared draws."""
    outside_repository(output)
    training, observed, signature = fit.prepare(list(map(Path, paths)))
    frozen = replay.read(fiscal.HERE / "calibration.json")
    params = fiscal.selection(fit, frozen, signature, observed)["uniform"]
    worlds = fiscal.DEVELOPMENT[:32]
    if not snapshots or any(q != s["issue"] for q, s in snapshots.items()):
        raise ValueError("mismatched issue ledger")
    cases = {}
    for q, s in snapshots.items():
        issue.forecast(s)
        case = prepare(training, s, fx)
        cases[q] = population(case) if trend else case
    tasks = [
        (index(q), "population" if trend else "public", cases[q], "uniform", params, w)
        for q in sorted(snapshots)
        for w in worlds
    ]
    groups = {q: [] for q in sorted(snapshots)}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool, (output / "paths.jsonl").open("x") as f:
        for row in pool.map(structural.one, tasks, chunksize=4):
            groups[row["issue"]].append(row)
            f.write(json.dumps(row, allow_nan=False) + "\n")
    stats = {q: structural.summary(rows, worlds) for q, rows in groups.items()}
    replay.save(output / "simulations.json", stats)
    return {q: (record["means"] or {}).get("Y") for q, record in stats.items()}
