"""Dated fiat targets with endogenous credibility."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from fractions import Fraction
import json
from math import isfinite
from pathlib import Path
from statistics import fmean, stdev

from lab.policy import RateRule, Release
from lab.state import Period, Stamp
from studies.fit.fiscal import fit, model, replay
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as prior, volume


@dataclass(frozen=True)
class Schedule:
    """Known at the opening of each indicated quarter. Targets in basis points."""
    changes: tuple = ((1, 200),)
    learn: bool = False

    def __post_init__(self):
        if not self.changes or self.changes[0][0] != 1 or type(self.learn) is not bool:
            raise ValueError("missing initial fiat rule or invalid learning mode")
        last = 0
        for t, bps in self.changes:
            if type(t) is not int or t <= last or type(bps) is not int:
                raise ValueError("expected distinct ordered quarters and whole basis points")
            RateRule(inflation_target=Fraction(bps, 10000))
            last = t

    def rule(self, t):
        if t < 1:
            raise ValueError("announcement precedes simulation")
        value = next(bps for date, bps in reversed(self.changes) if date <= t)
        return RateRule(inflation_target=Fraction(value, 10000))

    def decision(self, transition, previous, inflation):
        # Match the archived rate rule's release times and precision.
        t = Period(previous.period)
        gap = previous.produced / previous.potential - 1
        releases = tuple(Release(name, t, Stamp(t, 1, 0), Fraction(round(value * 10**9), 10**9))
                         for name, value in (("inflation", inflation), ("output_gap", gap)))
        rate = Fraction(round(previous.annual_rate * 10**9), 10**9)
        now = t.quarter + 1
        # Release stamps include the prehistory. Announcements use study transitions.
        return float(self.rule(transition).decide(Stamp(Period(now), 0, 0), rate, releases).annual_rate)

    def before(self, t, belief):
        return replace(belief, anchor=float(self.rule(t).inflation_target))


def update_weight(b, annual):
    """Move toward the more accurate forecast, with a two-point error scale."""
    if not isfinite(annual):
        raise ValueError("nonfinite annual inflation")
    advantage = abs(annual-b.learned) - abs(annual-b.anchor)
    share = b.credibility
    shift = .2*advantage/(.02+abs(advantage))
    return share + shift * (1-share if shift > 0 else share)


@dataclass(frozen=True)
class Extension:
    schedule: Schedule
    opening = staticmethod(model.opening)

    def step(self, arm, p, shock, rows, states, detail, previous, current, policy, signal,
             *, t, projection, opening):
        if arm != "F" or not policy.surveyed:
            raise ValueError("expected survey-based fiat path")
        belief = self.schedule.before(t, states[-1].belief)
        view = states[:-1] + [replace(states[-1], belief=belief)]

        def operations(*args):
            ops = model.Operations(*args)
            ops.policy_rate = lambda old, inflation: self.schedule.decision(t, old, inflation)
            return ops

        row, state, end = model.public.step(
            arm, p, shock, rows, view, detail, previous, current, policy, signal,
            t=t, projection=projection, opening=opening, operations_type=operations)
        if self.schedule.learn:
            annual = (end.consumer_prices[-1]/detail.consumer_prices[-1])**4-1
            weight = update_weight(belief, annual)
            state = replace(state, belief=replace(state.belief, credibility=weight))
        return row, state, end

    def run(self, shocks, p, labour, policy, oil):
        return model.public.run(shocks, p, labour, policy, oil, extension=self,
                                split_opening=model.transfer)


PULSE = ((1, 200), (72, 300), (80, 200))
SCHEDULES = {"fixed": Schedule(), "learning": Schedule(learn=True),
             "switch_fixed": Schedule(PULSE), "switch_learning": Schedule(PULSE, True)}


@dataclass(frozen=True)
class Case(prior.Case):
    engine: Extension


def one(job):
    case, law, params, world = job
    shocks = prior.tape(law, world, 90, 2)
    source = case.run(shocks, params)
    paths, controls = {}, {}
    for name, schedule in SCHEDULES.items():
        experiment = Case(case.policy, case.signals, case.labour, case.conversion, Extension(schedule))
        run = experiment.run(shocks, params)
        if name == "fixed" and run != source:
            raise ArithmeticError("unchanged fiat rule failed to reproduce reference")
        if name.startswith("switch"):
            base = controls[schedule.learn]
            if any(getattr(run, k)[:72] != getattr(base, k)[:72]
                   for k in ("rows", "states", "details", "allocations")):
                raise ArithmeticError("later announcements changed past decisions")
        else:
            controls[schedule.learn] = run
        if run.failure:
            paths[name] = dict(failure=run.failure, completed=len(run.rows)-1)
            continue
        series = volume.measure(run.rows, run.details)
        result = {}
        for phase, stamps in (("2015_16", range(72, 80)), ("2017_19Q3", range(80, 91))):
            def average(f):
                return 100*fmean(f(t) for t in stamps)
            result[phase] = dict(
                expected=average(lambda t: run.states[t].expected),
                credibility=average(lambda t: run.states[t-1].belief.credibility),
                rate=average(lambda t: run.rows[t].annual_rate),
                inflation=average(lambda t: series[t].price/series[t-4].price-1),
                C=average(lambda t: series[t].consumption/series[t-1].consumption-1),
                Y=average(lambda t: series[t].output/series[t-1].output-1))
        paths[name] = result
    return dict(world=world, paths=paths)


def summarize(rows):
    if [r["world"] for r in rows] != list(replay.DEVELOPMENT):
        raise ValueError("incomplete or repeated regime worlds")

    def estimate(names):
        values = [tuple(r["paths"][name] for name in names) for r in rows]
        failures = Counter(x["failure"] for pair in values for x in pair if "failure" in x)
        if failures:
            return dict(failures=dict(failures))
        result = {}
        for phase, sample in values[0][0].items():
            result[phase] = {}
            for key in sample:
                measurements = [pair[0][phase][key] - (pair[1][phase][key] if len(pair)==2 else 0)
                                for pair in values]
                result[phase][key] = dict(mean=fmean(measurements), mcse=stdev(measurements)/len(rows)**.5)
        return result
    return {k: estimate([k]) for k in SCHEDULES} | {
        "switch_minus_stable_"+k: estimate(["switch_"+k, k]) for k in ("fixed", "learning")}


def study(paths, archive, jobs):
    outside_repository(archive)
    early, observed, signature = fit.prepare(paths)
    frozen = json.loads((Path(fit.__file__).parent/"calibration.json").read_text())
    selected = replay.selection(fit, frozen, signature, observed)
    case, *_ = fit.prepare(paths, development=True)
    replay.check_prefix(early, case)
    archive.mkdir(mode=0o700, exist_ok=False)
    result = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law, params in selected.items():
            rows = list(pool.map(one, [(case, law, params, w) for w in replay.DEVELOPMENT], chunksize=4))
            (archive/(law+".json")).write_text(json.dumps(rows, allow_nan=False))
            result[law] = summarize(rows)
    return dict(pulse=PULSE, worlds=len(replay.DEVELOPMENT), training_sha256=signature, results=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    print(json.dumps(study(**vars(parser.parse_args())), indent=2, allow_nan=False))
