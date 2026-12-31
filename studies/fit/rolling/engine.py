"""Paired rolling restarts of the PR 19 Canadian fiat simulation."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import partial
import json
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev

from studies.fit.adaptive import conditions
from studies.fit.cpi.archive import development_levels, training_levels
from studies.fit.fiscal import fit, issuers, model, replay, sources
from studies.fit.formation.model import _policy
from studies.fit.growing.credit import FundingError
from studies.fit.growing.model import Parameters
from studies.fit.labour.supply import quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.network.allocation import split
from studies.fit.public import fit as public_fit, trade_data, volume
from studies.fit.transition import prices
from . import engine_inputs


FIRST_TARGET, LAST_TARGET = 72, 90
ORIGINS = range(FIRST_TARGET-1, LAST_TARGET)
HORIZONS = (1, 2, 4, 8, 12)
OUTCOMES = ("C", "Y", "gap", "CPI")
CASES = ("carried", "fiscal_reset", "demand_reset", "reset", "fiscal_cash_reset", "retrospective")


def label(index):
    t = quarter(index)
    return f"{t[:4]}-{t[4:]}"


@dataclass(frozen=True)
class Anchor:
    federal_face: Fraction
    regional_face: Fraction
    federal_cash: Fraction
    regional_cash: Fraction
    federal_coupon: Fraction
    regional_coupon: Fraction
    inventories: Fraction
    consumption: Fraction
    previous_consumption: Fraction
    cpi: tuple


def anchors(paths, restart):
    """Build observed stock-to-quarterly-GDP ratios, a spending share and price lags."""
    fiscal = sources.load_inputs(paths[-1]/"government", split="retrospective")
    government = public_fit.sources.load_inputs(paths[-2]/"government", split="retrospective")
    stocks = engine_inputs.load(restart)
    levels = training_levels(paths[4]) | development_levels(paths[4])

    def ratio(name, panel, t):
        if panel is stocks:
            numerator = panel[name][quarter(t)]
        else:
            numerator = panel[name][label(t)]
        return Fraction(numerator) / Fraction(government["gdp_nominal"][label(t)])

    def coupon(level, t):
        return 4 * Fraction(fiscal[level+"_interest"][label(t)]) / Fraction(
            fiscal[level+"_total_liabilities_book"][label(t)])

    return {t: Anchor(
        ratio("federal_bonds_book", fiscal, t), ratio("provincial_bonds_book", fiscal, t),
        ratio("federal_cash", stocks, t), ratio("regional_cash", stocks, t),
        coupon("federal", t), coupon("provincial", t),
        ratio("inventories", stocks, t), ratio("consumption", stocks, t),
        ratio("consumption", stocks, t-1),
        tuple(levels[label(i)] for i in range(t-4, t+1)),
    ) for t in ORIGINS}


def frozen_values(levels, origin):
    """Repeat the last reference level. Never read a later observation."""
    return {key: value for key, value in levels.items() if key <= quarter(origin)} | {
        quarter(t): levels[quarter(origin)] for t in range(origin+1, LAST_TARGET+1)}


@dataclass(frozen=True, slots=True)
class ForecastDesign(model.Design):
    primary_as_of: int = 0


@dataclass(frozen=True)
class Projection:
    labour: tuple
    staff: tuple
    census: tuple
    signals: tuple
    oil: tuple
    deterioration: tuple

    def design(self, policy, origin):
        return ForecastDesign(**(model.public.items(policy) | dict(
            staff=self.staff, census=self.census, signals=self.signals,
            deterioration=self.deterioration, primary_as_of=origin)))


def project(case, t, crude, foreign, border, source_policy, foreign_basis):
    """Project only signals available by reference period and hold level anchors flat."""
    n = min(max(HORIZONS), LAST_TARGET-t)
    end = t+n
    policy = case.policy
    # These rows use t's observed market input and a two-year-lagged public or MFP input.
    labour = case.labour[t+1:t+2] * n
    staff = policy.staff[:t+1] + policy.staff[t+1:t+2] * n
    pop = policy.census[t]
    census = policy.census[:t+1] + tuple(
        replace(pop, quarter=quarter(i), immigrants=0, temporary_change=0, natural=0)
        for i in range(t+1, end+1))
    flat_border = {k: frozen_values(border[k], t) for k in ("GDPC1", "GDPDEF", "cad_per_usd")}
    flat_crude = frozen_values(crude, t)
    flat_foreign = {k: frozen_values(foreign[k], t) for k in
                    ("exports_real", "equipment_relative_price", "cad_per_usd")}
    # Rebuild the exact PR19 lagged signals from flat future levels. The
    # ordinary lag windows still let the already observed oil shock age out.
    return Projection(labour, staff, census, trade_data.signals(flat_border, flat_crude, end),
                      conditions.signals(source_policy, flat_crude, flat_foreign, foreign_basis,
                                         end, exports=False),
                      policy.deterioration[:t+1]+(policy.deterioration[t],)*(n-1))


def reset_treasury(detail, row, state, nominal, anchor, policy, origin, *, cash):
    """Restate inherited claims and deposit ownership without booking transactions."""
    gdp = Fraction(str(nominal.output))
    old = detail.treasury
    central = tuple(bond for bond in old.federal.bonds if bond.holder == "central")
    federal = round(gdp*anchor.federal_face)
    central_face = old.federal.central_principal
    if federal < central_face:
        raise FundingError("opening federal anchor below surviving central holdings")
    synthetic = issuers.opening(
        federal_face=federal-central_face, provincial_face=round(gdp*anchor.regional_face),
        federal_coupon=anchor.federal_coupon, provincial_coupon=anchor.regional_coupon,
        federal_domestic_bps=10_000-policy.basis.federal_foreign, federal_central_bps=0,
        provincial_domestic_bps=8000,
    )

    def redate(ladder):
        return tuple(replace(claim, maturity=claim.maturity+origin) for claim in ladder.bonds)

    treasury = issuers.State(
        replace(old.federal, cash=round(gdp*anchor.federal_cash) if cash else old.federal.cash, bonds=central+redate(synthetic.federal)),
        replace(old.provincial, cash=round(gdp*anchor.regional_cash) if cash else old.provincial.cash, bonds=redate(synthetic.provincial)),
    )
    new = replace(detail, treasury=treasury)
    if new.protected+state.high_savings.locked > row.book.high:
        raise FundingError("observed treasury deposits exceed reallocatable opening deposits")
    if (treasury.quarter != origin or treasury.reserve_counterpart != old.reserve_counterpart
            or treasury.federal.principal != federal):
        raise ArithmeticError("opening financing counterpart did not reconcile")
    return new


def restate(detail, row, state, nominal, previous_nominal, previous_quote, anchor, policy, origin, case):
    if case == "carried":
        return detail, row, state, {}
    treasury = reset_treasury(detail, row, state, nominal, anchor, policy, origin,
                             cash=case == "fiscal_cash_reset")
    receipt = dict(federal_bonds=treasury.treasury.federal.principal-detail.treasury.federal.principal,
                   regional_bonds=treasury.treasury.provincial.principal-detail.treasury.provincial.principal,
                   federal_cash=treasury.treasury.federal.cash-detail.treasury.federal.cash,
                   regional_cash=treasury.treasury.provincial.cash-detail.treasury.provincial.cash)
    receipt["unrestricted_household_cash"] = -receipt["federal_cash"]-receipt["regional_cash"]
    if case in ("fiscal_reset", "fiscal_cash_reset"):
        return treasury, row, state, receipt

    # Set the lagged resident purchase signals in producer-equivalent lots.
    # HFCE includes shelter services, which the order heuristic excludes.
    def demand(weights, flow, quote, share):
        target = round((Fraction(str(flow.output))*share-Fraction(str(flow.shelter)))/quote)
        if target <= 0 or not sum(weights):
            raise FundingError("cannot allocate the observed lagged demand signal")
        return split(target, weights)

    orders = demand(detail.orders, nominal, row.quote, anchor.consumption)
    previous_orders = demand(detail.previous_orders, previous_nominal, previous_quote,
                             anchor.previous_consumption)
    cpi = tuple(detail.consumer_prices[-1]*level/anchor.cpi[-1] for level in anchor.cpi)
    updated = replace(treasury, orders=orders, previous_orders=previous_orders, consumer_prices=cpi)
    receipt["resident_orders"] = sum(orders)-sum(detail.orders)
    if case == "demand_reset":
        return updated, row, state, receipt

    # Non-financial corporate inventories are only a proxy for our finished
    # lots. Preserve the distribution over firms and exclude closed plants.
    active = tuple(stock if live else 0 for stock, live in zip(state.inventory, state.active, strict=True))
    weights = active if sum(active) else tuple(q if live else 0 for q, live in
                                               zip(state.sales, state.active, strict=True))
    target = round(Fraction(str(nominal.output))*anchor.inventories/row.quote)
    if target and not sum(weights):
        raise FundingError("no operating firms to allocate opening inventories")
    inventory = split(target, weights)
    receipt["inventory_lots"] = target-row.inventory
    # Start at the same ending physical/fiscal flow basket. Replacing the
    # inventory stock is an opening asset change, not GDP or a paid delivery.
    return updated, replace(row, inventory=target), replace(state, inventory=inventory), receipt


def outcomes(prior, now, annual):
    c = 100*(now.consumption/prior.consumption-1)
    y = 100*(now.output/prior.output-1)
    return dict(C=c, Y=y, gap=c-y, CPI=annual)


def extend(run, indexes, calibrated, projection, t, anchor, p, case_name, tape, prior_labour):
    rows = [*run.prefix.rows[:-1], *run.rows[:t+1]]
    states = [*run.prefix.states[:-1], *run.states[:t+1]]
    detail = run.details[t]
    options = projection.design(calibrated, t)
    estimator = prices.Projection()
    # Restore only the historical training estimator. Its covariance does not
    # update in development and never reads future snapshots.
    for i in prices.TRAINING:
        estimator.advance(i, prices.signals(run.rows[i-1], run.states[i-1]))
    try:
        detail, rows[-1], states[-1], adjustment = restate(
            detail, rows[-1], states[-1], indexes[t].nominal, indexes[t-1].nominal,
            rows[-2].quote, anchor, options, t, case_name)
    except FundingError as error:
        return {}, dict(step=0, reason=str(error)), {}
    base_row, base_detail = rows[-1], detail
    series = {}
    for i, (shock, labour) in enumerate(zip(tape, projection.labour, strict=True), t+1):
        current = replace(labour, growth=labour.growth + (1+labour.growth)*p.drift)
        try:
            row, state, detail = model.step("F", p.parameters, shock, rows, states, detail, prior_labour,
                                            current, options, projection.oil[i-1], t=i,
                                            projection=estimator, opening=run.details[0])
        except FundingError as error:
            return series, dict(step=i-t, reason=str(error)), adjustment
        annual = 100*(detail.consumer_prices[-1]/detail.consumer_prices[-5]-1)
        a, b = volume.measure((base_row, row), (base_detail, detail))
        if i-t in HORIZONS:
            series[i-t] = outcomes(a, b, annual)
        rows.append(row)
        states.append(state)
        prior_labour, base_row, base_detail = current, row, detail
    return series, None, adjustment


@dataclass(frozen=True)
class Configuration:
    parameters: Parameters
    drift: float


def batch(case, selected, projections, observed, task):
    law, world = task
    values = selected[law]
    shocks = public_fit.tape(law, world, LAST_TARGET, 2)
    run = case.run(shocks, values)
    if len(run.rows) != len(run.states) or len(run.rows) != len(run.details):
        raise ArithmeticError("misaligned historical origin")
    indexes = volume.measure(run.rows, run.details)
    parameters = replace(Parameters(), conversion_growth=case.conversion,
                         **{k: values[k] for k in ("technology_sd", "cost_sd", "demand_sd", "repricing")})
    supply = public_fit.prior.adjusted(case.labour, values["drift"])
    policy = _policy(replace(case.policy, wage_response=values["wage_response"]))
    if policy.redirect_at_split:
        raise ValueError("rolling continuation requires the unchanged baseline supplier network")
    config = Configuration(parameters, values["drift"])
    rows = []
    for t in ORIGINS:
        horizons = [h for h in HORIZONS if t+h <= LAST_TARGET]
        for name in CASES:
            if t >= len(indexes):
                results, fail, receipt = {}, dict(step=0, reason=run.failure), {}
            elif name == "retrospective":
                results = {h: outcomes(indexes[t+h-1], indexes[t+h],
                                       100*(indexes[t+h].price/indexes[t+h-4].price-1))
                           for h in horizons if t+h < len(indexes)}
                fail = dict(step=len(indexes)-t, reason=run.failure) if run.failure else None
                receipt = {}
            else:
                n = len(projections[t].labour)
                results, fail, receipt = extend(
                    run, indexes, policy, projections[t], t, observed[t], config, name,
                    shocks[t:t+n], supply[t])
            for h in horizons:
                result = results.get(h)
                if result is None and (fail is None or fail["step"] > h):
                    raise ArithmeticError("missing forecast without a prior failure")
                rows.append(dict(origin=label(t), horizon=h, target=label(t+h), law=law,
                                 case=name, world=world, value=result,
                                 failure=fail if result is None else None, opening_adjustment=receipt))
    return rows


def summarize(rows, draws):
    grouped = {}
    for row in rows:
        key = tuple(row[k] for k in ("origin", "horizon", "target", "law", "case"))
        group = grouped.setdefault(key, {})
        if row["world"] in group:
            raise ValueError("duplicate rolling forecast")
        group[row["world"]] = row
    output = []
    for (origin, horizon, target, law, case), values in sorted(grouped.items()):
        if tuple(sorted(values)) != tuple(draws):
            raise ValueError("incomplete rolling draws")
        successful = [r["value"] for r in values.values() if r["value"] is not None]
        complete = len(successful) == len(draws)
        means = {k: fmean(r[k] for r in successful) for k in OUTCOMES} if complete else None
        mcse = ({k: stdev(r[k] for r in successful)/sqrt(len(draws)) for k in OUTCOMES}
                if complete and len(draws) > 1 else None)
        failures = Counter(r["failure"]["reason"] for r in values.values() if r["failure"] is not None)
        output.append(dict(origin=origin, horizon=horizon, target=target, law=law, case=case,
                           worlds=len(draws), completed=len(successful), means=means, mcse=mcse,
                           failures=dict(sorted(failures.items()))))
    return output


def experiment(paths, restart, archive, *, calibration, jobs, worlds):
    outside_repository(archive)
    _, training_targets, signature = fit.prepare(paths)
    selected = replay.selection(fit, json.loads(calibration.read_text()), signature, training_targets)
    case, _, _, _, basis, crude, foreign, source_policy = fit.prepare(paths, development=True)
    border = trade_data.load(paths[-2]/"trade")
    projected = {t: project(case, t, crude, foreign, border, source_policy, basis["adaptive"]["external"])
                 for t in ORIGINS}
    observed = anchors(paths, restart)
    draws = replay.DEVELOPMENT[:worlds]
    if len(draws) != worlds or worlds < 1:
        raise ValueError("expected between one and 128 PR19 development draws per law")
    tasks = [(law, world) for law in fit.LAWS for world in draws]
    worker = partial(batch, case, selected, projected, observed)
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    all_rows = []
    with ProcessPoolExecutor(max_workers=jobs) as pool, (archive/"paths.jsonl").open("x") as out:
        for rows in pool.map(worker, tasks):
            all_rows.extend(rows)
            for row in rows:
                out.write(json.dumps(row, allow_nan=False)+"\n")
    return dict(metadata=dict(information="retrospective_pseudo_out_of_sample",
                              start=label(ORIGINS.start), last_origin=label(ORIGINS.stop-1),
                              last_target=label(LAST_TARGET), worlds=list(draws), horizons=list(HORIZONS),
                              units=dict(C="qoq_pp", Y="qoq_pp", gap="qoq_pp", CPI="yoy_pp")),
                rows=summarize(all_rows, draws))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=14, type=Path)
    parser.add_argument("restart", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--calibration", type=Path, default=replay.HERE/"calibration.json")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--worlds", type=int, default=32)
    args = parser.parse_args()
    print(json.dumps(experiment(**vars(args)), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
