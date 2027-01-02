"""Combine the GDP core with successive rolling simulations. See combine.md."""
import argparse
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import quarter_end
from studies.fit.yearahead import accounts, diagnostics, intervals, replay


def forecast(core, structural, previous):
    """Growth in percent. Supply None for the opening issue only."""
    delta = 0.0 if previous is None else structural - previous
    if not all(map(isfinite, (core, structural, delta, core + delta))):
        raise ValueError("expected finite GDP forecasts")
    return core + delta


def _history(levels, methods, t):
    if len(levels) != t:
        raise ValueError("history must end one quarter before issue")
    y = [float(row["Y"]) for row in levels]
    growth = [100 * (b / a - 1) for a, b in zip(y, y[4:])]
    if not (isclose(methods["core"]["Y"], fmean(growth), abs_tol=1e-10)
            and isclose(methods["persist"]["Y"], growth[-1], abs_tol=1e-10)):
        raise ValueError("unexpected GDP core or persistence for this vintage")
    return {accounts.quarter(i): {"Y": v} for i, v in enumerate(y)}


def issue(calls, first, panels):
    """Historical replay. Release times come from the original national accounts calendar."""
    if (calls.keys() != {accounts.quarter(i) for i in accounts.ISSUES}
            or first.keys() != {accounts.quarter(i) for i in accounts.SCORED}):
        raise ValueError("expected complete year-ahead calendar")
    rows, simulations = {}, []
    for t in accounts.ISSUES:
        q = accounts.quarter(t)
        call = calls[q]
        if (call["issue"], call["target"]) != (q, accounts.quarter(t + 4)):
            raise ValueError("mismatched issue or target")
        methods = call["methods"]
        history = _history(panels[t - 1], methods, t)
        points = {m: methods[m]["Y"] for m in ("core", "baseline", "integrated", "bias", "persist")}
        core, sim = points["core"], points["baseline"]
        if sim != call["structural"]["baseline"]["Y"]:
            raise ValueError("simulation disagrees with archived baseline")
        previous = simulations[-1] if simulations else None
        delta = sim - previous if previous is not None else None
        cutoff = quarter_end(q).isoformat()
        matured = [(r, first[i]["Y"]) for i, r in rows.items()
                   if i in first and accounts.released(i) <= cutoff]
        pairs = [(r["delta"], y - r["points"]["core"]) for r, y in matured
                 if r["delta"] is not None]
        slope = sum(d * e for d, e in pairs) / (2 + sum(d * d for d, _ in pairs))
        weight = min(1, max(0, slope))
        points.update(fixed=2.0, primary=forecast(core, sim, previous),
                      trailing=forecast(core, sim, fmean(simulations[-4:]) if simulations else None),
                      shrunk=core + weight * (delta if delta is not None else 0))
        bands = {m: intervals.estimate(history, "Y", p, [r["points"][m] - y for r, y in matured])
                 for m, p in points.items()}
        rows[q] = dict(target=call["target"], as_of=cutoff, state=call["watch"]["state"],
                       points=points, delta=delta, weight=weight, matured_pairs=len(pairs), bands=bands)
        simulations.append(sim)
    return rows


def _metrics(rows, actual, staff, keys, edges, method):
    def point(i):
        return staff[i]["Y"] if method == "staff" else rows[i]["points"][method]

    p = [point(i) for i in keys]
    y = [actual[i]["Y"] for i in keys]
    result = replay.point_metrics(list(zip(p, y)))
    result["latest"] = diagnostics.direction(p, y, [rows[i]["points"]["persist"] for i in keys])
    gains = [abs(rows[i]["points"]["core"] - actual[i]["Y"]) - abs(point(i) - actual[i]["Y"])
             for i in keys]
    result.update(gain_vs_core=fmean(gains), wins=sum(g > 0 for g in gains),
                  losses=sum(g < 0 for g in gains))
    if method != "staff":
        samples = [dict(point={"Y": point(i)}, actual=actual[i], interval={"Y": rows[i]["bands"][method]})
                   for i in keys]
        result["bands"] = {pct: replay.calibration(samples, "Y", pct) for pct in (80, 95)}
    if edges:
        moves = [(point(b) - point(a), actual[b]["Y"] - actual[a]["Y"]) for a, b in edges]
        result["adjacent"] = dict(
            n=len(moves), correct=sum(d * e > 0 for d, e in moves),
            flat=sum(d == 0 for d, e in moves), mae=fmean(abs(d - e) for d, e in moves),
            large=sum(abs(e) >= .5 for d, e in moves),
            large_correct=sum(abs(e) >= .5 and d * e > 0 for d, e in moves))
    return result


def score(rows, outcomes):
    """Grade frozen forecasts. Never compute a difference across a deleted target."""
    issues = [accounts.quarter(t) for t in accounts.SCORED]
    if outcomes["dates"] != {q: accounts.released(q) for q in issues}:
        raise ValueError("unexpected release dates")
    for name in ("staff", "first", "revised"):
        if outcomes[name].keys() != set(issues):
            raise ValueError("unaligned scoring calendar")
    methods = [*rows[issues[0]]["points"], "staff"]
    groups = {"all": issues, "paired": issues[1:]}
    for length in (4, 6):
        for tag in sorted({rows[i]["target"][:length] for i in issues}):
            groups["omit_" + tag] = [i for i in issues if not rows[i]["target"].startswith(tag)]
    groups["omit_stress"] = [i for i in issues if rows[i]["state"] != "investment_stress"]
    for phase in range(1, 5):
        groups[f"phase_{phase}"] = [i for i in issues[1:] if rows[i]["target"].endswith(str(phase))]

    def grade(name, subset, actual):
        keys = [q for q in subset if name == "all" or q != issues[0]]
        # The first issue supplies a left endpoint even in the paired score.
        edges = [(a, b) for a, b in zip(issues, issues[1:])
                 if b in keys and (a in subset or name == "paired")]
        return {m: _metrics(rows, actual, outcomes["staff"], keys, edges, m) for m in methods}

    return {v: {k: grade(k, subset, outcomes[v]) for k, subset in groups.items()}
            for v in ("first", "revised")}


def verify(outcomes, panels, calls, rows):
    """Check both endpoints against the designated vintage, including the revised base."""
    for t in accounts.SCORED:
        q = accounts.quarter(t)
        for name, vintage in (("first", t + 4), ("revised", accounts.ISSUES[-1])):
            levels = panels[vintage]
            growth = 100 * (float(levels[t + 4]["Y"]) / float(levels[t]["Y"]) - 1)
            if not isclose(growth, outcomes[name][q]["Y"], abs_tol=1e-10):
                raise ValueError(f"incorrect {name} GDP outcome for {q}")
    for q, row in rows.items():
        if row["bands"]["integrated"] != calls[q]["interval"]["Y"]:
            raise ValueError(f"unmatched integrated band for {q}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("ledgers", "releases", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    outside_repository(args.output)
    calls = replay.read(args.ledgers / "forecasts.json")
    outcomes = replay.read(args.ledgers / "outcomes.json")
    panels = accounts._volumes(args.releases)
    rows = issue(calls, outcomes["first"], panels)
    verify(outcomes, panels, calls, rows)
    scores = score(rows, outcomes)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    replay.save(args.output / "forecasts.json", rows)
    replay.save(args.output / "scores.json", scores)
    for m, r in scores["first"]["paired"].items():
        print(f"{m:12} MAE {r['mae']:.3f}  RMSE {r['rmse']:.3f}  bias {r['bias']:+.3f}")


if __name__ == "__main__":
    main()
