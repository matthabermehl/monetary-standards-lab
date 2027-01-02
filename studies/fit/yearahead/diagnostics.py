"""Exploratory checks of GDP direction against fixed growth and adjacent forecasts."""
import argparse
from pathlib import Path
import json
from statistics import mean

from . import accounts, replay


def direction(points, outcomes, reference):
    """Compare annual growth to the latest known annual growth. Ties are separate."""
    if not points or len(points) != len(outcomes) or len(reference) != len(points):
        raise ValueError("need aligned forecasts, first releases and reference growth")
    triples = list(zip(points, outcomes, reference))
    return dict(
        n=len(triples),
        faster=sum(y > ref for _, y, ref in triples),
        slower=sum(y < ref for _, y, ref in triples),
        called_faster=sum(p > ref for p, _, ref in triples),
        caught_faster=sum(p > ref and y > ref for p, y, ref in triples),
        caught_slower=sum(p < ref and y < ref for p, y, ref in triples),
        correct=sum((p - ref) * (y - ref) > 0 for p, y, ref in triples),
        ties=sum(p == ref or y == ref for p, y, ref in triples),
        low=min(points),
        high=max(points),
        mae=mean(abs(p - y) for p, y, _ in triples),
    )


def changes(points, outcomes, dates):
    pairs = [
        (b - a, y - x, {first[:4], last[:4]})
        for a, b, x, y, first, last in zip(
            points, points[1:], outcomes, outcomes[1:], dates, dates[1:]
        )
    ]

    def count(rows):
        return dict(
            n=len(rows),
            correct=sum(d * r > 0 for d, r, _ in rows),
            flat=sum(d == 0 for d, r, _ in rows),
            mae=mean(abs(d - r) for d, r, _ in rows) if rows else None,
        )

    return dict(
        all=count(pairs),
        omit={
            year: count([p for p in pairs if year not in p[2]])
            for year in sorted({d[:4] for d in dates})
        },
        large=count([p for p in pairs if abs(p[1]) >= 0.5]),
    )


def diagnostic(calls, results, stress=None):
    issues = [accounts.quarter(t) for t in accounts.SCORED]
    if set(results["first"]) != set(issues):
        raise ValueError("use all and only the 15 matched releases")
    actual = [results["first"][q]["Y"] for q in issues]
    methods = {
        m: [calls[q]["methods"][m]["Y"] for q in issues]
        for m in ("core", "integrated", "bias", "own", "ar", "baseline", "informed")
        if all(m in calls[q]["methods"] for q in issues)
    }
    if stress is not None:
        for case in ("baseline", "informed"):
            estimates = [(stress[q][case]["means"] or {}).get("Y") for q in issues]
            if None not in estimates:
                methods["stress_" + case] = estimates
    methods["staff"] = [results["staff"][q]["Y"] for q in issues]
    methods.update(
        {f"constant_{level:.2f}": [level] * len(issues) for level in (1.5, 1.75, 2.0, 2.25, 2.5)}
    )
    reference = [calls[q]["methods"]["persist"]["Y"] for q in issues]
    latest = {m: direction(p, actual, reference) for m, p in methods.items()}
    # Adjacent first-release outcomes are used ONLY for judging the slope. The
    # preceding annual target is still unknown when a new point is issued.
    dates = [calls[q]["target"] for q in issues]
    later = [results["revised"][q]["Y"] for q in issues]
    adjacent = {m: changes(p, actual, dates) for m, p in methods.items()}
    revised = {m: changes(p, later, dates) for m, p in methods.items()}
    return dict(
        first_release_range=[min(actual), max(actual)],
        latest=latest,
        adjacent=adjacent,
        revised_adjacent=revised,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--archive", nargs=2, type=Path, metavar=("SIGNALS", "BANK"))
    args = parser.parse_args()
    folder = args.folder
    stress = replay.structural_grid(*args.archive)[1] if args.archive else None
    result = diagnostic(
        replay.read(folder / "forecasts.json"), replay.read(folder / "outcomes.json"), stress
    )
    print(json.dumps(result, indent=2, allow_nan=False))
