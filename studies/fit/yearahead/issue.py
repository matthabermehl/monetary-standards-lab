"""Forecast Canadian growth from one quarter-end snapshot, with historical proxy ranges."""
import argparse
from datetime import date
import json
from pathlib import Path

import numpy as np

from studies.fit.rolling.bank import period, quarter_end, quarter_index
from . import intervals, model, regimes

# Selected once from the opening 2015Q1 history. Only the coefficients update.
CORE = dict(
    Y="mean",
    C="mean",
    B="mean",
    H="mean",
    G="mean",
    GI="recent",
    X="mean",
    M="linked",
    CPI="anchor",
)


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def parse(raw):
    return json.loads(raw, object_pairs_hook=_unique)


def forecast(snapshot):
    """Use one complete vintage, without any archive, features or released errors."""
    fields = {"issue", "as_of", "release", "source", "history"}
    if not isinstance(snapshot, dict) or snapshot.keys() != fields:
        raise ValueError("expected issue, as_of, release, source and history only")
    if any(
        not isinstance(snapshot[k], str) or not snapshot[k].strip() for k in fields - {"history"}
    ):
        raise ValueError("expected nonempty issue, as_of, release and source strings")
    issue = snapshot["issue"]
    q = quarter_index(issue)
    if issue != period(q) or issue < "2015Q1":
        raise ValueError("expected a quarter from 2015Q1 onward")
    end = quarter_end(issue)
    if snapshot["as_of"] != end.isoformat():
        raise ValueError("as_of must be the issue quarter end")
    release = date.fromisoformat(snapshot["release"])
    if (
        release.isoformat() != snapshot["release"]
        or not quarter_end(period(q - 1)) < release <= end
    ):
        raise ValueError("release must follow the reference quarter and be available by as_of")
    history = snapshot["history"]
    if not isinstance(history, dict):
        raise ValueError("expected history keyed by quarter")
    for ref, row in history.items():
        if not isinstance(row, dict) or row.keys() != CORE.keys():
            raise ValueError(f"expected exactly {', '.join(CORE)} at {ref}")
        if any(type(v) not in (int, float) for v in row.values()):
            raise ValueError(f"expected numeric levels at {ref}")
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        growth = model.rates(history, issue)
        point = model.derive({k: model.predict(growth, k, spec) for k, spec in CORE.items()})
        ranges = {k: intervals.estimate(history, k, value, []) for k, value in point.items()}
        watch = regimes.assess(history, issue)
    target = period(q + 4)
    return dict(
        issue=issue,
        as_of=end.isoformat(),
        source=snapshot["source"],
        release=release.isoformat(),
        scope=(
            "Historical development window"
            if issue <= "2019Q3"
            else "Outside the 2015Q1 to 2019Q3 development window. Prospective use is unvalidated."
        ),
        target=target,
        target_end=quarter_end(target).isoformat(),
        measure="Annual percentage change from issue to target. Gap is C minus Y in percentage points.",
        method="Core selected at 2015Q1, refitted without corrections.",
        specification=CORE.copy(),
        point=point,
        uncertainty="Pre-2015 rolling-mean proxy errors only. Coverage is unverified.",
        proxy_ranges=ranges,
        watch=watch,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        result = forecast(parse(args.snapshot.read_text(encoding="utf-8")))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
