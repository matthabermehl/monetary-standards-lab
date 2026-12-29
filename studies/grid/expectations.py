"""Paired development cases for inherited inflation beliefs in the growing economy."""
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
import json
from math import isfinite
from pathlib import Path
import os
from statistics import mean, stdev
import sys

_YEARS = (1, 5, 10)
_STUDY = 3
_FIRST_WORLD = 48101
_ARMS = ("F", "B", "K")
_DIGESTS = {
    "model.py": "cfee3b50c66bb86ff580b10bfb0543a84763150bcfe594af9e5430b2f452f2d9",
    "credit.py": "c5e84724d0af753ecce8344557c3bb5dcf1100ee556b83e769cd1933c013df6b",
    "report.json": "6e8de8a3d2af89c54ba739b5e1c88dabba0736b5f7e075bc18fb71623380ef0b",
}


def cases():
    # Unchanged fiat opening beliefs in the asymmetric cases identify the
    # B-versus-F sensitivity to B's prior, via the corresponding equal case.
    for law in ("uniform", "downturn"):
        for opening_fiat, opening_fixed, learning, feedback, scarcity in (
            (.02, -.02, "persistent", 1, 0.),
            (.02, .02, "persistent", 1, 0.),
            (0., 0., "persistent", 1, 0.),
            (.02, 0., "persistent", 1, 0.),
            (.02, 0., "persistent", 0, 0.),
            (.02, -.01, "persistent", 1, 0.),
            (.02, -.03, "persistent", 1, 0.),
            (.02, -.04, "persistent", 1, 0.),
            (.02, -.02, "fading", 1, 0.),
            (.02, -.02, "fixed", 1, 0.),
            (.02, -.02, "partial", 1, 0.),
            (.02, -.02, "adaptive", 1, 0.),
            (.02, 0., "adaptive", 1, 0.),
            (.02, -.02, "adaptive_damped", 1, 0.),
            (.02, 0., "adaptive_damped", 1, 0.),
            (.02, -.02, "persistent", 0, 0.),
            (.02, .02, "persistent", 0, 0.),
            (.02, -.02, "persistent", 1, .22),
            (.02, .02, "persistent", 1, .22),
        ):
            pilot = learning in ("adaptive", "adaptive_damped")
            for response in ((1, 0) if pilot else (feedback,)):
                for fiat_rule in ((learning, "fixed") if pilot else (learning,)):
                    yield dict(law=law, opening_fiat=opening_fiat, opening_fixed=opening_fixed,
                               learning=learning, fiat_learning=fiat_rule, household_feedback=response,
                               scarcity=scarcity, worlds=32)


@lru_cache(maxsize=1)
def _source(directory):
    root = Path(directory).resolve()
    growing = root / "studies" / "fit" / "growing"
    for name, digest in _DIGESTS.items():
        if sha256((growing / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"GROWTH_SOURCE does not match 2eba473: {name}")
    sys.path.insert(0, str(root))
    try:
        model = import_module("studies.fit.growing.model")
        credit = import_module("studies.fit.growing.credit")
    finally:
        sys.path.pop(0)
    if Path(model.__file__).resolve() != growing / "model.py" or Path(credit.__file__).resolve() != growing / "credit.py":
        raise ValueError("growing model was loaded from a different source")
    return model, json.loads((growing / "report.json").read_text())


def _inputs(rows, opening, learning, previous_belief=None):
    # All arms inherit the same observed CPI backcast for monetary policy.
    # Households/producers use their own prior only to fill unobserved lags.
    quarter = len(rows) - 1
    missing = max(0, 4 - quarter)
    cpi_ratio = rows[-1].price / rows[max(0, quarter - 4)].price
    policy_cpi = cpi_ratio * 1.02 ** (missing / 4) - 1
    learning_cpi = cpi_ratio * (1 + opening) ** (missing / 4) - 1
    if learning in ("adaptive", "adaptive_damped"):
        damping = .75 if learning == "adaptive_damped" else 1.
        expected = opening if missing else .8 * damping * previous_belief + .2 * policy_cpi
    else:
        prior = .02 + (opening - .02) * .5 ** (quarter / 4) if learning == "fading" else opening
        weight = {"persistent": .2, "fading": .2, "fixed": 0., "partial": .5}[learning]
        expected = (1 - weight) * prior + weight * learning_cpi
    # _step mixes 20% of policy CPI into expected inflation independently of
    # the anchor. Offset that term to change beliefs without changing releases.
    return policy_cpi, (expected - .2 * policy_cpi) / .8


@dataclass(frozen=True)
class _History:
    rows: tuple
    failure: dict | None = None


def _simulate(model, regime, params, tape, opening, learning):
    rows = [model._open(params)]
    previous_belief = opening
    for shock in tape:
        policy_cpi, anchor = _inputs(rows, opening, learning, previous_belief)
        if not -.05 <= anchor <= .10:
            return _History(tuple(rows), dict(kind="anchor_bound", quarter=len(rows),
                                              anchor=anchor, policy_cpi=policy_cpi))
        try:
            effective = replace(params, expectation_anchor=anchor)
            rows.append(model._step(regime, effective, shock, rows[-1], policy_cpi))
        except model.FundingError as error:
            return _History(tuple(rows), dict(kind="funding", quarter=len(rows),
                                              anchor=anchor, reason=str(error)))
        previous_belief = .2 * policy_cpi + .8 * anchor
    return _History(tuple(rows))


def _changes(history, year):
    quarter = year * 4
    start, prior, end = history.rows[0], history.rows[quarter - 4], history.rows[quarter]
    return (
        100 * (end.price / prior.price - 1),
        100 * (end.consumption / start.consumption - 1),
        100 * (end.output / start.output - 1),
    )


def _summarize(paths, worlds):
    failures = []
    for world, pair in zip(worlds, paths, strict=True):
        if any(path.failure for path in pair.values()):
            prefixes = {arm: {"last_quarter": len(path.rows) - 1,
                              "price": path.rows[-1].price,
                              "consumption": path.rows[-1].consumption,
                              "output": path.rows[-1].output,
                              "failure": path.failure} for arm, path in pair.items()}
            failures.append(dict(study=_STUDY, world=world, arms=prefixes))
    result = {
        "status": "blocked" if failures else "complete",
        "failed_pairs": len(failures),
        "bound_failures": sum(any(arm["failure"] and arm["failure"]["kind"] == "anchor_bound"
                                  for arm in failure["arms"].values()) for failure in failures),
        "failure_histories": json.dumps(failures, separators=(",", ":"), allow_nan=False),
    }
    for year in _YEARS:
        complete = sum(all(len(path.rows) > year * 4 for path in pair.values()) for pair in paths)
        result[f"complete_pairs_y{year}"] = complete
        changes = {arm: [_changes(pair[arm], year) for pair in paths] for arm in _ARMS} if complete == len(paths) else {}
        for index, metric in enumerate(("inflation", "consumption", "output")):
            ending = f"{metric}_y{year}"
            for arm in _ARMS:
                result[f"{arm.lower()}_{ending}"] = (
                    mean(row[index] for row in changes[arm]) if changes else "unavailable"
                )
            gap = [b[index] - f[index] for b, f in zip(changes.get("B", ()), changes.get("F", ()), strict=True)]
            result[f"b_minus_f_{ending}"] = mean(gap) if gap else "unavailable"
            result[f"b_minus_f_{ending}_mcse"] = stdev(gap) / len(gap) ** .5 if len(gap) > 1 else "unavailable"
    if any(isinstance(value, float) and not isfinite(value) for value in result.values()):
        raise ArithmeticError("nonfinite expectations result")
    return result


def run(*, law, opening_fiat, opening_fixed, learning, fiat_learning, household_feedback, scarcity, worlds):
    source = os.environ.get("GROWTH_SOURCE")
    if not source:
        raise RuntimeError("set GROWTH_SOURCE to the Monetary Standards Lab 2eba473 checkout root")
    model, report = _source(source)
    params = model.Parameters(**report["specifications"][law]["parameters"])
    params = replace(params, interest_response=params.interest_response * household_feedback,
                     scarcity_response=scarcity)
    world_ids = range(_FIRST_WORLD, _FIRST_WORLD + worlds)
    paths = []
    for world in world_ids:
        tape = model.innovations(world, 4 * max(_YEARS), study=_STUDY, law=law)
        pair = {arm: _simulate(model, arm, params, tape, opening_fiat if arm == "F" else opening_fixed,
                               fiat_learning if arm == "F" else learning) for arm in _ARMS}
        if pair["B"] != pair["K"]:
            raise ArithmeticError(f"B/K histories differ in expectations world {world}")
        paths.append(pair)
    return _summarize(paths, world_ids)
