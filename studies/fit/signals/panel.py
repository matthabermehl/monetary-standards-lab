"""Read the editions, simulate and seal forecasts before grading the annual exercise."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.cpi import archive
from studies.fit.labour.wds import outside_repository
from studies.fit.rolling import targets
from studies.fit.rolling.bank import quarter_end
from studies.fit.yearahead import accounts, issue, replay
from . import acquire, locked, prices, projection

ORIGINS = sum(locked.WINDOWS.values(), [])
WARM = [q for group in locked.WINDOWS.values() for q in projection.dates(group[0], 4)]


def digest(obj):
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def snapshot(q, root, base, cpi):
    n = projection.index(q)
    if q < "2020Q1":
        history = {
            targets.quarter(t): {k: float(row[k]) for k in accounts.REAL}
            for t, row in enumerate(base[n - 1])
        }
        snap = dict(
            issue=q,
            as_of=quarter_end(q).isoformat(),
            release=targets.release(n - 1),
            history=history,
            source="Statistics Canada 36-10-0431-01",
        )
    else:
        folder = root / "volumes" / q
        snap = acquire.replay_volumes(folder)
        cubes = replay.read(folder / "wds" / "cubes.json")
        cube = next(r["object"] for r in cubes if int(r["object"]["productId"]) == 36100431)
        editions = next(d["member"] for d in cube["dimension"] if d["dimensionPositionId"] == 5)
        days = [datetime.strptime(e["memberNameEn"], "%B %d, %Y").date() for e in editions]
        eligible = [
            day.isoformat()
            for day in days
            if quarter_end(locked.target(q, -1)) < day <= quarter_end(q)
        ]
        if snap["issue"] != q or eligible != [snap["release"]]:
            raise ValueError("need exactly one same-quarter edition")
    for ref, row in snap["history"].items():
        price = cpi[ref]
        if price.available_on > date.fromisoformat(snap["release"]):
            raise ValueError("CPI unavailable at the recorded release")
        row["CPI"] = float(price.level)
    snap["source"] += " and dated national all-items CPI"
    issue.forecast(snap)
    return snap


def price_panel(root, month):
    return {
        key.replace("-", ""): row
        for key, row in archive.quarter_means(prices.months(root / "prices", month)).items()
    }


def prepare(root, releases, output, paths, jobs):
    outside_repository(output)
    cpi = price_panel(root, "2024-09")
    base = accounts._volumes(releases)
    opening = snapshot("2015Q1", root, base, cpi)
    inputs = {q: snapshot(q, root, base, cpi) for q in sorted(WARM + ORIGINS)}
    fx = projection.exchange(root / "fx", "2024Q3")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    sims = projection.simulations(inputs, fx, paths, output / "rolling", jobs)
    pop = projection.simulations(
        {q: inputs[q] for q in ORIGINS}, fx, paths, output / "population", jobs, trend=True
    )
    calls = {q: locked.calls(inputs[q], opening, sims, pop) for q in ORIGINS}
    evidence = dict(
        inputs={q: dict(sha256=digest(row), edition=row["release"]) for q, row in inputs.items()},
        ar_training=digest(opening),
        fx=digest(fx),
        rolling=digest(sims),
        population=digest(pop),
        forecasts=digest(calls),
        created=datetime.now(timezone.utc).isoformat(),
    )
    replay.save(output / "forecasts.json", calls)
    replay.save(output / "seal.json", evidence)
    print(evidence["forecasts"])


def grade(root, output):
    outside_repository(output)
    seal = replay.read(output / "seal.json")
    calls = replay.read(output / "forecasts.json")
    if digest(calls) != seal["forecasts"]:
        raise ValueError("forecast ledger changed")
    cpi = price_panel(root, "2025-12")
    final = snapshot("2026Q1", root, None, cpi)
    observations = {}
    first, revised = {}, {}
    for q in ORIGINS:
        snap = snapshot(locked.target(q, 5), root, None, cpi)
        first[q] = locked.actual(snap["history"], q)
        revised[q] = locked.actual(final["history"], q)
        observations[q] = dict(
            target=locked.target(q),
            first=first[q],
            revised=revised[q],
            release=snap["release"],
            snapshot=digest(snap),
        )
    # Build and verify every input before reserving the unique score artifact.
    with (output / "scores.json").open("x") as f:
        stats = locked.score(calls, first, revised)
        json.dump(
            dict(
                seal=seal["forecasts"],
                graded=datetime.now(timezone.utc).isoformat(),
                later_release=final["release"],
                outcomes=observations,
                measures=stats,
            ),
            f,
            indent=2,
            allow_nan=False,
        )
        f.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("forecast", "grade"))
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("paths", type=Path, nargs="*")
    parser.add_argument("--releases", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if args.action == "forecast":
        if not args.releases or len(args.paths) != 14:
            parser.error("need the release archive and fourteen training inputs")
        prepare(args.root, args.releases, args.output, args.paths, args.jobs)
    else:
        grade(args.root, args.output)


if __name__ == "__main__":
    main()
