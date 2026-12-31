"""Bounded retrospective Canadian search using training data only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import fmean

from studies.fit.adaptive import conditions
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.growing.replay import check, summaries
from studies.fit.housing import demography, fit as prior
from studies.fit.investment.fit import LAWS
from studies.fit.labour.supply import quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.renewal import measurement
from . import model, sources, statistics, timing, trade_data, volume

END = 67
SEARCH = tuple(range(151001, 151033))
CONFIRM = tuple(range(151033, 151065))
AUX = ("productivity_mean", "real_wage_mean")


def fingerprint(obj):
    return sha256(json.dumps(obj, sort_keys=True, default=str, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Case:
    engine = model
    measure = staticmethod(volume.measure)
    policy: model.Design
    signals: tuple
    labour: tuple
    conversion: float

    def run(self, shocks, values, *, remove_drift=False):
        p = replace(Parameters(), conversion_growth=self.conversion,
                    **{key: values[key] for key in ("technology_sd", "cost_sd", "demand_sd", "repricing")})
        supply = prior.adjusted(self.labour, values["drift"])
        if remove_drift:
            supply = supply[:END+1] + self.labour[END+1:]
        plan = replace(self.policy, wage_response=values["wage_response"])
        return self.engine.run(shocks, p, supply, plan, self.signals)


def staffing(data, government, horizon):
    # The opening shares split a million normalized hours and a million jobs.
    # The residual includes non-government nonbusiness activity. Only the
    # revised business series drives changes in this market proxy.
    def public(key, i, base):
        history = government["government_" + key]
        year = str(max(1997, 1997 + i//4 - 2))
        return round(base * history[year] / history["1997"])

    def market(key, i, base):
        return round(base * data[key][quarter(i-1)] / data[key]["1996Q4"])

    return tuple(model.Staff(market("hours", i, 826200), public("hours", i, 173800),
                             market("jobs", i, 812700), public("jobs", i, 187300))
                 for i in range(horizon+1))


def targets(data, *, development=False):
    dates = range(72, 91) if development else range(4, END+1)
    return {key+"_mean": fmean(100*(data[key][quarter(i)]/data[key][quarter(i-4)]-1)
                               for i in dates) for key in ("productivity", "real_wage")}


def prepare(paths, *, development=False):
    data, prices, investment, policy, basis, panel, foreign, _ = prior.inputs(*paths[:-1])
    folder = paths[-1]
    government = sources.load_inputs(folder/"government")
    border = trade_data.load(folder/"trade")
    horizon, census = END, None
    if development:
        horizon = 90
        later = sources.load_inputs(folder/"government", split="retrospective")
        government = {k: v | later[k] for k, v in government.items()}
        census = demography.load(paths[-2]/"demography")
    design = prior.design(policy, panel, basis, development=census)
    plan = model.design(design, staffing(data, government, horizon), trade_data.basis(border),
                        trade_data.signals(border, prices, horizon))
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], horizon,
                                 exports=False)
    conversion = basis["renewal"]["measurement"]["conversion_growth"]
    p = replace(Parameters(), conversion_growth=conversion)
    supply = timing.labour_path(data, measurement.path(data, p, horizon=horizon))
    supply = tuple(replace(x, hours=x.hours*.8262) for x in supply)
    case = Case(plan, signals, supply, conversion)
    observed = {k: basis["training"][k] for k in KEYS} | targets(data)
    if development:
        return case, data, investment, government, basis, prices, foreign, policy
    return case, observed, fingerprint([asdict(case), observed, government])


def grid():
    # Two joint innovation scales, each crossed with all structural settings.
    shocks = ((.00075, 0., .002), (.003, .002, .005))
    return [dict(drift=d, wage_response=w, repricing=r, technology_sd=t, demand_sd=q, cost_sd=c)
            for d, w, r, (t, q, c) in product((0., .002, .004, .006), (.5, 1., 1.5),
                                             (.35, .65), shocks)]


@cache
def tape(law, world, horizon=END, study=1):
    return innovations(world, horizon, law=law, study=study)


def batch(job):
    case, law, values, worlds = job
    rows = []
    for world in worlds:
        run = case.run(tape(law, world), values)
        if run.failure:
            rows.append(dict(world=world, failure=run.failure))
            continue
        series = case.measure(run.rows, run.details)
        sample = measures(series, detail=False) | statistics.labour(run, series, case.policy)
        rows.append(dict(world=world, sample=sample))
    return rows


def assess(rows, observed):
    failures = [r for r in rows if "failure" in r]
    if failures:
        return dict(failures=failures, passes=False, score=None)
    stats = summaries([r["sample"] for r in rows])
    checks = check(observed, stats, len(rows))
    # Give each of the four two-moment domains and each auxiliary annual
    # mean equal weight. A half point is the auxiliary ranking scale only.
    score = sum(((stats[k]["mean"]-observed[k])/.20)**2/2 for k in KEYS)
    score += sum(((stats[k]["mean"]-observed[k])/.50)**2 for k in AUX)
    return dict(passes=all(x["passes"] for x in checks.values()), estimates=stats,
                checks=checks, score=score)


def select(results):
    complete = [i for i, result in enumerate(results) if result["score"] is not None]
    return min(complete, key=lambda i: (not results[i]["passes"], results[i]["score"]), default=None)


def search(pool, case, observed, archive, law, *, search_draws=SEARCH, confirm_draws=CONFIRM):
    def evaluate(candidates, worlds, name):
        jobs = [(case, law, values, worlds[i:i+4]) for values in candidates
                for i in range(0, len(worlds), 4)]
        iterator = pool.map(batch, jobs)
        results = []
        with (archive/f"{law}-{name}.jsonl").open("x") as out:
            for values in candidates:
                rows = [row for _ in range(0, len(worlds), 4) for row in next(iterator)]
                if [r["world"] for r in rows] != list(worlds):
                    raise ArithmeticError("lost search histories")
                results.append(assess(rows, observed))
                print(json.dumps(dict(parameters=values, rows=rows), allow_nan=False), file=out, flush=True)
        return results

    candidates = grid()
    results = evaluate(candidates, search_draws, "search")
    best = select(results)
    if best is None:
        return dict(passes=False, failures=[x["failures"] for x in results])
    # Confirm only the selected candidate. Never optimize on confirmation.
    confirmation, = evaluate([candidates[best]], confirm_draws, "confirmation")
    return dict(parameters=candidates[best], selected_index=best, search=results[best],
                passes=results[best]["passes"] and confirmation["passes"], confirmation=confirmation,
                candidates=[{k: v for k, v in item.items() if k in ("passes", "score", "failures")}
                            for item in results])


def fit(paths, archive, jobs):
    outside_repository(archive)
    case, observed, signature = prepare(paths)
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        fits = {law: search(pool, case, observed, archive, law) for law in LAWS}
    return dict(training=observed, training_sha256=signature, grid=grid(), fits=fits,
                search=[SEARCH[0], SEARCH[-1]], confirmation=[CONFIRM[0], CONFIRM[-1]])


def arguments(parser):
    parser.add_argument("paths", nargs=13, type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
