"""Five simulated quarters on the archived-information Canadian fiat branch."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from hashlib import sha256
import json
from math import exp, isfinite, log, sqrt
from pathlib import Path
from statistics import fmean, stdev

from studies.fit.fiscal import fit, issuers, replay
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as prior, volume
from studies.fit.rolling import bank, published
from studies.fit.rolling.targets import DEVELOPMENT, quarter


def persistence(values):
    """One-lag least squares on centered or zero-mean log changes."""
    energy = sum(x*x for x in values[:-1])
    return sum(a*b for a, b in zip(values, values[1:])) / energy if energy else 0.


def project(history, q, basis):
    """For transition t use news at t-1, then recursive projections from q."""
    if q not in DEVELOPMENT:
        raise ValueError("unknown forecast issue")
    rows = [history[quarter(i)] for i in range(q)]
    fx = [float(1 / row["USCANPFX"]) for row in rows]
    exports = [float(row["X"]) for row in rows]
    if not all(isfinite(v) and v > 0 for v in fx + exports):
        raise ValueError("invalid historical trade level")
    # Remove the model's approximate direct exchange-rate response from
    # export volume growth before translating it into foreign order pressure.
    elasticity = .35*basis.energy_share + .7*(1-basis.energy_share)
    pressure = [log(exports[i]/exports[i-4]) - elasticity*log(fx[i]/fx[i-4])
                for i in range(4, q)]
    normal = fmean(pressure[:prior.END-3])  # 1998Q1 through 2013Q4
    surprises = [v-normal for v in pressure]
    changes = [log(b/a) for a, b in zip(fx, fx[1:])]
    rho_x = persistence(surprises[:prior.END-3])
    rho_fx = persistence(changes[:prior.END])
    result = [(exp(surprises[i-4]), fx[i]) for i in range(prior.END, q)]
    surprise, change, level = surprises[-1], changes[-1], fx[-1]
    for _ in range(4):
        surprise *= rho_x
        change *= rho_fx
        level *= exp(change)
        result.append((exp(surprise), level))
    return tuple(result)


def designs(training, snapshot, q):
    if q not in DEVELOPMENT:
        raise ValueError("unknown forecast issue")
    history = {quarter(t): snapshot[quarter(t)] for t in range(q)}
    original = published.prepare(training, history, q-1)
    p = original.policy
    # Trim longer legacy runs and extend only the simulated calendar where
    # the previous study stopped at the final historical reference date.
    end = q+4
    def resize(series, size=end):
        return series[:size]+series[-1:]*max(0, size-len(series))

    census = p.census[:end+1]+tuple(replace(p.census[-1], quarter=quarter(t))
                                   for t in range(len(p.census), end+1))
    p = replace(p, census=census, staff=resize(p.staff, end+1),
                signals=resize(p.signals), deterioration=resize(p.deterioration))
    original = replace(original, policy=p, labour=resize(original.labour, end+1),
                       signals=resize(original.signals))
    path = project(history, q, p.border)
    signals = p.signals[:prior.END]+tuple(
        replace(s, foreign_demand=demand, fx=fx)
        for s, (demand, fx) in zip(p.signals[prior.END:], path, strict=True))
    return dict(baseline=original, informed=replace(original, policy=replace(p, signals=signals)))


def levels(run, q):
    """Report paid quantities. Chain government consumption separately from capital."""
    baskets = []
    points = []
    government = 1.
    start = q-1
    indexes = volume.measure(run.rows[start:], run.details[start:])
    for t in range(q, len(run.rows)):
        item = indexes[t-start]
        row, detail = run.rows[t], run.details[t]
        basket = volume._basket(row, detail, run.rows[t-1])
        if baskets:
            previous = baskets[-1]
            a, b = volume._fisher(t, previous.values_at(previous).government,
                                  previous.values_at(basket).government,
                                  basket.values_at(previous).government,
                                  basket.values_at(basket).government)
            government *= sqrt(a*b)
        baskets.append(basket)
        housing, business, _, public, _ = run.allocations[t]
        points.append(dict(Y=item.output, C=item.consumption, CPI=item.price,
                           H=housing, B=business, GI=public, G=government,
                           X=sum(detail.trade.exports), M=sum(detail.trade.imports)))
    return points


def annual(points):
    if len(points) != 5:
        raise ValueError("expected the nowcast and four more simulated quarters")
    result = {k: 100*(points[-1][k]/v-1) if v > 0 else None for k, v in points[0].items()}
    result["gap"] = result["C"]-result["Y"]
    return result


def one(job):
    q, name, case, law, params, world = job
    run = case.run(prior.tape(law, world, q+4, 2), params)
    points = levels(run, q) if len(run.rows) > q else []
    return dict(issue=quarter(q), target=quarter(q+4), case=name, law=law, world=world,
                failure=run.failure, last=quarter(len(run.rows)-1), levels=points,
                value=None if run.failure else annual(points))


def summary(rows, worlds):
    if tuple(r["world"] for r in rows) != tuple(worlds):
        raise ValueError("missing or duplicate histories")
    failed = Counter(r["failure"] for r in rows if r["failure"])
    result = dict(attempted=len(rows), completed=len(rows)-sum(failed.values()),
                  failures=failed, means=None, mcse=None)
    if failed:
        return result
    means, errors = {}, {}
    for k in rows[0]["value"]:
        samples = [r["value"][k] for r in rows]
        complete = None not in samples
        means[k] = fmean(samples) if complete else None
        errors[k] = stdev(samples)/sqrt(len(rows)) if complete and len(rows) > 1 else None
    return result | dict(means=means, mcse=errors)


def _diagnostic_inputs(paths, bank_folder):
    training, observed, signature = fit.prepare(paths)
    frozen = json.loads((replay.HERE/"calibration.json").read_text())
    selected = replay.selection(fit, frozen, signature, observed)
    return training, selected, bank.load_levels(bank_folder)


def threshold_check(paths, bank_folder):
    """Trace the 2015Q4 switch at the 2016Q4 auction for the original paired draws."""
    training, selected, panel = _diagnostic_inputs(paths, bank_folder)
    rows = []
    t = 79
    for name, case in designs(training, panel["2015Q4"], t-4).items():
        for world in replay.DEVELOPMENT[:32]:
            run = case.run(prior.tape("uniform", world, t, 2), selected["uniform"])
            if run.failure:
                rows.append(dict(case=name, world=world, failure=run.failure))
                continue
            detail = run.details[t]
            _, regional = issuers.coupons(run.rows[t].annual_rate, run.states[t].expected)
            # The original auction issues twenty-quarter bonds. Check the
            # actual regional rate against the reference used for eligibility.
            def issued_rates(treasury):
                return {bond.rate for bond in treasury.bonds if bond.maturity == t+20}

            if issued_rates(detail.treasury.provincial) != {regional}:
                raise ArithmeticError("regional coupon does not match the auction")
            rows.append(dict(case=name, world=world, signal=case.policy.signals[t-1].fx,
                             fx=detail.trade.state.fx, bid=detail.portfolio.bid,
                             hurdle=float(detail.portfolio.minimum_rate),
                             coupon=float(regional)-.005, foreign=detail.auction.issued_foreign,
                             K=[item.capital_lots for item in detail.paid],
                             federal_rates=sorted(map(float, issued_rates(detail.treasury.federal))),
                             new_foreign=detail.auction.issued_foreign-detail.auction.matured_foreign))
    return rows


def order_check(paths, bank_folder):
    """Isolate order pressure at unchanged FX in the first draw under each law."""
    training, selected, panel = _diagnostic_inputs(paths, bank_folder)
    checks = []
    world = replay.DEVELOPMENT[0]
    for q in DEVELOPMENT:
        pair = designs(training, panel[quarter(q)], q)
        case = pair["informed"]
        prices = tuple(replace(s, foreign_demand=b.foreign_demand) for s, b in
                       zip(case.policy.signals, pair["baseline"].policy.signals, strict=True))
        fx_only = replace(case, policy=replace(case.policy, signals=prices))
        for law, params in selected.items():
            shocks = prior.tape(law, world, q+4, 2)
            a, b = fx_only.run(shocks, params), case.run(shocks, params)
            row = dict(issue=quarter(q), law=law, world=world,
                       fx_only_failure=a.failure, informed_failure=b.failure)
            if not (a.failure or b.failure):
                ka = [d.trade.exports for d in a.details[q:]]
                kb = [d.trade.exports for d in b.details[q:]]
                row.update(mix_changes=sum(x != y for x, y in zip(ka, kb, strict=True)),
                           volume_changes=sum(sum(x) != sum(y) for x, y in zip(ka, kb, strict=True)),
                           cash_below_one_lot=sum(d.foreign.working < r.quote for run in (a, b)
                               for d, r in zip(run.details[q:], run.rows[q:], strict=True)),
                           same_forecast=annual(levels(a, q)) == annual(levels(b, q)))
            checks.append(row)
    return checks


def forecast(paths, archive, bank_folder, jobs, worlds):
    outside_repository(archive)
    draws = replay.DEVELOPMENT[:worlds]
    if len(draws) != worlds or worlds < 1:
        raise ValueError("invalid draw count")
    training, observed, signature = fit.prepare(paths)
    frozen = (replay.HERE/"calibration.json").read_bytes()
    selected = replay.selection(fit, json.loads(frozen), signature, observed)
    panel = bank.load_levels(bank_folder)
    cases = {q: designs(training, panel[quarter(q)], q) for q in DEVELOPMENT}
    tasks = [(q, name, case, law, params, w) for q, pair in cases.items()
             for name, case in pair.items() for law, params in selected.items() for w in draws]
    archive.mkdir(mode=0o700, exist_ok=False, parents=True)
    grouped = defaultdict(list)
    with ProcessPoolExecutor(max_workers=jobs) as pool, (archive/"paths.jsonl").open("x") as out:
        for row in pool.map(one, tasks, chunksize=4):
            grouped[row["law"], row["issue"], row["case"]].append(row)
            out.write(json.dumps(row, allow_nan=False)+"\n")
    grid = {law: {quarter(q): {name: summary(grouped[law, quarter(q), name], draws)
                              for name in cases[q]} for q in DEVELOPMENT} for law in selected}
    manifest = dict(training_sha256=signature, calibration_sha256=sha256(frozen).hexdigest(),
                    bank_manifest_sha256=sha256((bank_folder/"capture.json").read_bytes()).hexdigest(),
                    parameters=selected, study=2, worlds=draws, branches=len(tasks), grid=grid)
    (archive/"manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False)+"\n")
    return {issue: {name: group["means"] for name, group in pair.items()}
            for issue, pair in grid["uniform"].items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    parser.add_argument("--bank", dest="bank_folder", type=Path, required=True)
    parser.add_argument("--worlds", type=int, default=32)
    print(json.dumps(forecast(**vars(parser.parse_args())), allow_nan=False, indent=2))
