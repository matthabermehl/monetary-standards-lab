"""Year-ahead empirical error bands and a separate dated revision diagnostic."""
import argparse
from datetime import date
import json
from math import isfinite, prod
from pathlib import Path
from statistics import fmean

from studies.fit.rolling import bank, targets
from studies.fit.rolling.targets import quarter
from .accounts import ISSUES, REAL, SCORED

END_TRAINING = 71  # 2014Q4
WINDOW = 20        # five years of quarterly year-over-year growth rates


def seed_errors(history, key):
    """Rebuild training errors on this issue's vintage, never on a later one."""
    if history.keys() != {quarter(i) for i in range(len(history))} or len(history) <= END_TRAINING:
        raise ValueError("expected consecutive quarters starting in 1997Q1 through training")
    rows = [history[quarter(i)] for i in range(END_TRAINING + 1)]

    def growth(t, k):
        base, end = float(rows[t - 4][k]), float(rows[t][k])
        if not (0 < base and 0 < end and isfinite(base) and isfinite(end)):
            raise ValueError("invalid annual growth level")
        return 100 * (end / base - 1)

    rates = {t: growth(t, "C") - growth(t, "Y") if key == "gap" else growth(t, key)
             for t in range(4, len(rows))}
    # The first growth rate is at index 4. For issue q the latest is at q-1.
    return [fmean(rates[s] for s in range(q - WINDOW, q)) - rates[q + 4]
            for q in range(4 + WINDOW, len(rows) - 4)]


def _radius(errors, percent):
    rank = (len(errors) * percent + 99) // 100
    return sorted(map(abs, errors))[rank - 1]


def estimate(history, key, point, past_errors):
    """Use consecutive first-release errors from 2016Q1, oldest first, in pp."""
    seed = seed_errors(history, key)
    # One row per quarter through q-1. Even CPI waits for the common release.
    if len(past_errors) > max(0, len(history) - (SCORED.start + 4)):
        raise ValueError("more errors than publicly released targets")
    errors = seed + list(past_errors)
    if not isfinite(point) or not all(map(isfinite, errors)):
        raise ValueError("nonfinite point or error")
    result = dict(n=len(errors), seed_n=len(seed), resolved_n=len(past_errors))
    # Seed and live targets both start in Q1. The omitted 2015 is a whole year.
    for percent in (80, 95):
        radius = fmean(_radius(errors[i::4], percent) for i in range(4))
        result[f"lo{percent}"] = point - radius
        result[f"hi{percent}"] = point + radius
        result[f"pooled{percent}"] = _radius(errors, percent)
    return result


def _annual(snapshot, t, keys):
    # Compound four consecutive changes inside ONE release, including its base.
    annual = {k: 100 * (prod(1 + snapshot[j][k] / 100 for j in range(t - 3, t + 1)) - 1)
              for k in keys}
    return dict(annual, gap=annual["C"] - annual["Y"])


def revision_pairs(history, keys=REAL):
    """Track the same target after one or four subsequent releases."""
    pairs = []
    for t, snapshot in sorted(history.items()):
        first = _annual(snapshot, t, keys)
        for lag in (1, 4):
            if t + lag in history:
                later = _annual(history[t + lag], t, keys)
                pairs.append(dict(target=quarter(t), lag=lag, first_date=targets.release(t),
                                  later_date=targets.release(t + lag), first=first, later=later,
                                  revision={k: later[k] - first[k] for k in first}))
    return pairs


def known_revisions(pairs, as_of, lag):
    cutoff = date.fromisoformat(as_of)
    return [p for p in pairs if p["lag"] == lag and date.fromisoformat(p["later_date"]) <= cutoff]


def _summary(pairs):
    if not pairs:
        return dict(n=0)
    result = dict(n=len(pairs))
    for key in pairs[0]["revision"]:
        changes = [p["revision"][key] for p in pairs]
        result[key] = dict(mean_pp=fmean(changes), mae_pp=fmean(map(abs, changes)),
                           max_abs_pp=max(map(abs, changes)))
    return result


def diagnostics(history):
    pairs = revision_pairs(history)
    scored = {quarter(q + 4) for q in SCORED}
    as_of = {}
    for q in ISSUES:
        issue = quarter(q)
        cutoff = bank.quarter_end(issue).isoformat()
        as_of[issue] = dict(cutoff=cutoff, by_lag={
            str(lag): _summary(known_revisions(pairs, cutoff, lag)) for lag in (1, 4)})
    matched = scored & {p["target"] for p in pairs if p["lag"] == 4}

    def summarize(subset):
        return {str(lag): _summary([p for p in pairs if p["target"] in subset and p["lag"] == lag])
                for lag in (1, 4)}

    return dict(revision="later minus first, percentage points", by_issue=as_of,
                scored_targets=summarize(scored), common_targets=summarize(matched),
                through_release=targets.release(max(history)), pairs=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("releases", type=Path)
    print(json.dumps(diagnostics(targets.load(parser.parse_args().releases)), indent=2, allow_nan=False))
