"""Branch the structural fiat economy on archived pre-projection information only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
import json
from pathlib import Path

from studies.fit.adaptive import conditions
from studies.fit.fiscal import fit, model, replay
from studies.fit.labour.wds import outside_repository
from studies.fit.network.allocation import split
from studies.fit.public import fit as prior, volume
from . import bank, engine, score, targets
from .targets import quarter


@dataclass(frozen=True)
class News:
    prices: tuple
    personal_ratio: float
    cad_per_usd: float


def observations(snapshot, origin):
    """The vintage's current-quarter column is already a staff projection."""
    result = {}
    for t in range(prior.END, origin+1):
        last = snapshot[quarter(t)]
        levels = tuple(float(snapshot[quarter(i)]["PCPI"]) for i in range(t-4, t+1))
        ratio = float(last["C"]/snapshot[quarter(t-1)]["C"])
        fx = float(1/last["USCANPFX"])
        if min(*levels, ratio, fx) <= 0:
            raise ValueError("invalid vintage levels")
        result[t] = News(levels, ratio, fx)
    return result


def update(detail, news, conversion_ratio):
    # Preserve scale and paid purchases. Revise only the planning signals.
    # Asset demand values lots at each quarter’s own consumption conversion.
    previous = split(round(sum(detail.orders)*conversion_ratio/news.personal_ratio), detail.previous_orders)
    cpi = tuple(detail.consumer_prices[-1]*x/news.prices[-1] for x in news.prices)
    return replace(detail, previous_orders=previous, consumer_prices=cpi)


@dataclass(frozen=True)
class Extension:
    news: dict
    opening = staticmethod(model.opening)

    def step(self, arm, p, shock, rows, states, detail, previous, current, policy, signal,
             *, t, projection, opening):
        if t-1 in self.news:
            detail = update(detail, self.news[t-1], rows[-1].conversion/rows[-2].conversion)
        if t > prior.END:
            policy = engine.ForecastDesign(**model.public.items(policy), primary_as_of=prior.END)
        return model.step(arm, p, shock, rows, states, detail, previous, current, policy, signal,
                          t=t, projection=projection, opening=opening)

    def run(self, shocks, p, labour, policy, oil):
        return model.public.run(shocks, p, labour, policy, oil, extension=self,
                                split_opening=model.transfer)


@dataclass(frozen=True)
class Case(prior.Case):
    engine: Extension


def prepare(training, snapshot, origin):
    """Extend the frozen training case without supplying later realized covariates."""
    if origin not in engine.ORIGINS or len(training.signals) != prior.END:
        raise ValueError("expected a training-only opening and a development origin")
    news = observations(snapshot, origin)
    end = min(engine.LAST_TARGET, origin+max(engine.HORIZONS))
    p = training.policy
    lag = p.census[-1]
    dates = range(prior.END+1, end+1)
    census = p.census + tuple(replace(lag, quarter=quarter(t), natural=0, immigrants=0,
                                      temporary_change=0) for t in dates)
    signals = p.signals + tuple(replace(p.signals[-1], foreign_demand=1.,
                                         fx=news[min(t-1, origin)].cad_per_usd) for t in dates)
    policy = replace(p, signals=signals, census=census, staff=p.staff+p.staff[-1:]*len(dates),
                     deterioration=p.deterioration+(0,)*len(dates))
    oil = training.signals + (conditions.Signal(),)*len(dates)
    return Case(policy, oil, training.labour+training.labour[-1:]*len(dates),
                training.conversion, Extension(news))


def one(job):
    origin, case, params, law, world = job
    run = case.run(prior.tape(law, world, engine.LAST_TARGET, 2)[:len(case.signals)], params)
    indexes = volume.measure(run.rows, run.details)
    rows = []
    for h in score.STEPS:
        t = origin+h
        if t > engine.LAST_TARGET:
            continue
        value = None
        if t < len(indexes):
            prices = run.details[t].consumer_prices
            value = engine.outcomes(indexes[t-1], indexes[t], 100*(prices[-1]/prices[-5]-1))
        elif not run.failure:
            raise ArithmeticError("incomplete branch with no interruption")
        rows.append(dict(origin=quarter(origin), horizon=h, target=quarter(t), law=law,
                         case="published", world=world, value=value,
                         failure=None if value else dict(reason=run.failure)))
    return rows


def forecast(paths, bank_folder, archive, jobs, worlds):
    outside_repository(archive)
    training, observed, signature = fit.prepare(paths)
    frozen = json.loads((replay.HERE/"calibration.json").read_text())
    selected = replay.selection(fit, frozen, signature, observed)
    levels = bank.load_levels(bank_folder)
    designs = {t: prepare(training, levels[quarter(t+1)], t) for t in engine.ORIGINS}
    draws = replay.DEVELOPMENT[:worlds]
    if len(draws) != worlds or worlds < 1:
        raise ValueError("invalid draw count")
    tasks = [(t, case, params, law, w) for t, case in designs.items()
             for law, params in selected.items() for w in draws]
    rows = []
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool, (archive/"paths.jsonl").open("x") as f:
        for group in pool.map(one, tasks, chunksize=4):
            rows.extend(group)
            f.write(json.dumps(group, allow_nan=False)+"\n")
    grid = engine.summarize(rows, draws)
    if len(grid) != sum(20-h for h in score.STEPS)*len(fit.LAWS):
        raise ArithmeticError("missing published origin")
    return dict(training_sha256=signature, worlds=worlds, branches=len(tasks), rows=grid)


def assess(result, bank_folder, releases, cpi):
    # Use outcomes and projected values only after producing all branches.
    actual = targets.actuals(targets.load(releases), cpi)
    staff = bank.load(bank_folder)
    grid = {(r["origin"], r["horizon"], r["law"]): r for r in result["rows"]}
    report = {}
    for h in score.STEPS:
        paired = []
        for t in engine.ORIGINS:
            if t+h > engine.LAST_TARGET:
                continue
            snapshot = staff[quarter(t+1)]
            target = snapshot.get(quarter(t+h))
            if not target:
                continue
            history = score.history(snapshot, t, score.KEYS)
            forecasts = score.predict(history, tuple(score.KEYS), h)[h]
            forecasts["linked"] = score.linked(history, h)
            forecasts["staff"] = {k: target[code] for k, code in score.KEYS.items()}
            forecasts["target_2"] = {"CPI": 2.}
            for law in fit.LAWS:
                forecasts[law] = grid[quarter(t), h, law]["means"]
            paired.append(dict(observed=actual[t+h], models=forecasts))
        missing = {law: sum(row["models"][law] is None for row in paired) for law in fit.LAWS}
        for row in paired:
            row["models"] = {m: v for m, v in row["models"].items() if not missing.get(m)}
        report[h] = dict(n=len(paired), staff_lead=h-1, incomplete_pairs=missing,
                         metrics=score.compare(paired, ("models",)))
    return {k: v for k, v in result.items() if k != "rows"} | dict(
        missing_cells=sum(r["means"] is None for r in result["rows"]), scores=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--releases", type=Path, required=True)
    parser.add_argument("--worlds", type=int, default=32)
    args = parser.parse_args()
    result = forecast(args.paths, args.bank, args.archive, args.jobs, args.worlds)
    (args.archive/"grid.json").write_text(json.dumps(result, allow_nan=False))
    print(json.dumps(assess(result, args.bank, args.releases, args.paths[4]), indent=2, allow_nan=False))
