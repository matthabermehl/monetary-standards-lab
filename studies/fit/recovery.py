"""Finite-grid recovery from invented observations, with a separate training replay."""
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product

from lab.country import Config, DEFAULT_SHOCKS, run
from lab.draws import CHANNELS, DrawAddress, PARTITIONS, draw

SEARCH = tuple(range(41001, 41005))
RECHECK = tuple(range(41005, 41009))


@dataclass(frozen=True)
class Rules:
    price: Fraction
    wage: Fraction
    expectation: Fraction


def truth():
    return Rules(Fraction(1, 10), Fraction(1, 5), Fraction(1, 4))


@dataclass(frozen=True)
class Panel:
    output: tuple[int, ...]
    payroll: tuple[int, ...]
    cpi: tuple[int | None, ...]


@dataclass(frozen=True)
class Result:
    rules: Rules
    fit: tuple[Fraction | None, Fraction | None]
    replay: tuple[Fraction | None, Fraction | None]


def tape(world):
    for quarter, shock in enumerate(DEFAULT_SHOCKS, 1):
        _, u = draw(DrawAddress(PARTITIONS["training"], world, 0, 0, quarter,
                                CHANNELS["global_shock"], 0))
        yield replace(shock, workers=2 if u < 0.25 else 3)


def simulate(rules, worlds):
    config = Config(regime="K", price_response=rules.price, wage_response=rules.wage,
                    expectation_response=rules.expectation)
    rows = [q for w in worlds for q in run(config, tuple(tape(w))).quarters]
    return Panel(tuple(q.factory.output for q in rows),
                 tuple(q.payroll_ticks for q in rows if q.quarter % 2 == 0),
                 tuple(q.transaction_cpi_ticks for q in rows))


def loss(target, prediction):
    if len(target) != len(prediction):
        return None
    squares = []
    for actual, fitted in zip(target, prediction):
        if (actual is None) != (fitted is None):
            return None
        if actual is not None:
            squares.append((actual - fitted) ** 2)
    return Fraction(sum(squares), len(squares)) if squares else None


def compare(target, prediction):
    quantity = loss(target.output, prediction.output)
    scores = (quantity, loss(target.payroll, prediction.payroll), loss(target.cpi, prediction.cpi))
    return quantity, None if None in scores else sum(scores) / len(scores)


def exercise():
    reference = truth()
    initial = simulate(reference, SEARCH)
    grid = product(*(tuple(k * x for k in range(3))
                     for x in (reference.price, reference.wage, reference.expectation)))
    fits = []
    for values in grid:
        rules = Rules(*values)
        fits.append((rules, compare(initial, simulate(rules, SEARCH))))

    # Freeze both sets of matches before generating the second set of observations.
    fresh = simulate(reference, RECHECK)
    results = []
    for rules, fit in fits:
        replay = (None, None)
        if 0 in fit:
            scores = compare(fresh, simulate(rules, RECHECK))
            replay = tuple(s if f == 0 else None for f, s in zip(fit, scores))
        results.append(Result(rules, fit, replay))
    return tuple(results)


def main():
    results = exercise()
    for i, label in enumerate(("Output", "Output, payroll and transaction CPI")):
        matches = [row for row in results if row.fit[i] == 0]
        retained = [row.rules for row in matches if row.replay[i] == 0]
        print(f"{label} — {len(matches)} of {len(results)} match, {len(retained)} survive replay")
        for rules in retained:
            print(f"  price {rules.price}, wage {rules.wage}, expectation {rules.expectation}")


if __name__ == "__main__":
    main()
