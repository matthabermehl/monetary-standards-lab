"""Matched retrospective diagnostics at fixed selected parameters."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean
from math import log

from studies.fit.firms import fit as firms_fit, model as firms_model
from studies.fit.firms.replay import development as firms_development, uncertainty
from studies.fit.growing.development import simulated_moments
from studies.fit.growing.fit import measures
from studies.fit.growing.model import innovations
from studies.fit.growing.replay import check
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.labour.supply import path
from studies.fit.network import model as network_model
from studies.fit.network.allocation import KEYS
from studies.fit.network.replay import YEARS, actuals, changes, compatible
from . import attribution, beliefs, conditions, fit, model

HERE = Path(__file__).resolve().parent
ARMS = ("F", "B", "K")
TRAINING_WORLDS = range(92001, 92129)
DEVELOPMENT_WORLDS = range(93001, 93129)
INVESTMENT = tuple(k for prefix in ("I", *KEYS) for k in changes(dict.fromkeys(YEARS, 1), prefix))
COMMON_METRICS = ("C_mean", "Y_mean", "C_minus_Y_mean", "inflation_4q_mean",
                  *INVESTMENT, "extraction_share_2014")


def development(run, labour, diagnostics=False):
    out = simulated_moments(run.rows)
    ranges = {y: range(4*(y-1997), 4*(y-1996)) for y in YEARS}
    totals = {y: sum(run.rows[i].investment for i in span) for y, span in ranges.items()}
    per_worker = {y: totals[y] / fmean(labour[i].workers for i in span) for y, span in ranges.items()}
    out.update(changes(per_worker, "I"))
    out.update({f"lots_per_worker_{y}": per_worker[y] for y in (2014, 2016)})
    for j, key in enumerate(KEYS):
        amounts = {y: sum(sum(run.states[i].investment[2*j:2*j+2]) for i in span)
                   for y, span in ranges.items()}
        out.update(changes(amounts, key))
        if j == 0:
            out["extraction_share_2014"] = 100 * amounts[2014] / totals[2014] if totals[2014] else None
    if diagnostics:
        out.update(operating(run, ranges))
    return out


def operating(run, ranges):
    dates = metrics.DATES
    rows, states = run.rows, run.states
    period = states[dates.start:dates.stop]
    nominal_potential = {t: rows[t].quote * rows[t].potential for t in dates}
    deposits = [rows[t].book.deposits / nominal_potential[t] for t in dates]
    household = [(rows[t].book.low + rows[t].book.high) / nominal_potential[t] for t in dates]
    pressure = [rows[t-1].book.loan / (4 * rows[t-1].book.reserves) - 1 for t in dates]
    production = [rows[t].produced / rows[t].potential - 1 for t in dates]
    inventory = [sum(n for n, active in zip(states[t].inventory, states[t].active, strict=True)
                     if active) / rows[t].potential - .2 for t in dates]
    cash_ratios, debt_ratios = [], []
    for year in range(2015, 2019):
        span = ranges[year]
        sales = sum(rows[t].quote * (sum(states[t].sales) -
                    sum(row[j] for j, row in enumerate(states[t].shipments))) for t in span)
        if sales:
            book = rows[span[-1]].book
            cash_ratios.append(sum(book.cash) / sales)
            debt_ratios.append(book.loan / sales)
    # Decompose the forecast that actually entered each overlapping CPI window.
    # Include the effect of numerical limits with pressure if a bound binds.
    def forecast_parts(t):
        b = states[t-1].belief
        base = 1 + b.credibility*b.anchor + (1-b.credibility)*b.learned
        return 25*log(base), 25*log((1+states[t].expected)/base)

    forecast = [forecast_parts(t-j) for t in dates for j in range(4)]
    constrained = sum(now.denied[i] for prev, now in zip(states[:67], states[1:68], strict=True)
                      for i in model.I if now.bridge[i] > 0 and now.active[i] and
                      now.investment[i] - now.shipments[i][i] == prev.investment[i] - prev.shipments[i][i])
    return dict(
        forecast_blend_log=sum(x for x, _ in forecast)/len(dates),
        forecast_pressure_log=sum(y for _, y in forecast)/len(dates),
        denied_pre2014=sum(sum(s.denied) for s in states[1:68]),
        denied_prior_bill_pre2014=constrained,
        zero_investment_quarters_pre2014=sum(q.investment == 0 for q in rows[1:68]),
        large_construction_exit_2014=int(not states[71].active[2]),
        credibility_mean=fmean(s.belief.credibility for s in period),
        forecast_error_mean=fmean(s.belief.error for s in period),
        forecast_error_mae=fmean(abs(s.belief.error) for s in period),
        forecast_floor_hits=sum(s.expected == beliefs.LOW for s in period),
        forecast_ceiling_hits=sum(s.expected == beliefs.HIGH for s in period),
        reserve_pressure_mean=fmean(pressure),
        bridge_draws=sum(sum(s.bridge) for s in period),
        bridge_sweeps=sum(sum(s.repaid) for s in period),
        coverage_cuts=sum(sum(s.coverage_cut) for s in period),
        deposits_to_potential=fmean(deposits),
        household_deposits_to_potential=fmean(household),
        production_gap=fmean(production),
        excess_inventory=fmean(inventory),
        defaults_large=sum(sum(s.defaults[::2]) for s in period),
        defaults_small=sum(sum(s.defaults[1::2]) for s in period),
        cash_to_annual_sales=fmean(cash_ratios) if len(cash_ratios) == 4 else None,
        debt_to_annual_sales=fmean(debt_ratios) if len(debt_ratios) == 4 else None,
        **{f"{key}_losses": sum(sum(s.losses[2*j:2*j+2]) for s in period)
           for j, key in enumerate(KEYS)},
    )


def starting_conditions(run):
    return dict(
        active_2013q4=sum(run.states[67].active),
        investment_2013q4=run.rows[67].investment,
        active_2014q4=sum(run.states[71].active),
        investment_2014=sum(row.investment for row in run.rows[68:72]),
        defaults_through_2014=sum(sum(s.defaults) for s in run.states[1:72]),
        defaults_through_2019q3=sum(sum(s.defaults) for s in run.states[1:91]),
    )


@dataclass(frozen=True)
class Case:
    p: object
    labour: tuple
    policy: object
    oil: tuple
    engine: str = "adaptive"
    common: bool = False

    def run(self, shocks):
        engine = model if self.engine == "adaptive" else firms_model
        count = len(shocks)
        return engine.compare(shocks, self.p, self.labour[:count+1], self.policy,
                              self.oil[:count], common=self.common)


def cases(data, prices, policy, basis, foreign, selected, frozen):
    external = basis["adaptive"]["external"]
    funds = tuple(conditions.Balance(**row) for row in basis["adaptive"]["profiles"])
    def make(values, design, oil, engine="adaptive"):
        p = prior.config(values)
        labour = response.adjust(path(data, p), prices, 0., values["drift"])
        return Case(p, labour, design, oil, engine)

    def signals(**switches):
        return conditions.signals(policy, prices, foreign, external, 90, **switches)

    design = conditions.design(policy, funds)
    oil = network_model.prepare(policy, prices, 90)
    adaptive = make(selected, design, signals())
    return dict(
        adaptive=adaptive,
        common_prior=replace(adaptive, common=True),
        static=replace(adaptive, policy=replace(design, adaptive=False)),
        unmeasured=replace(adaptive, policy=replace(design, measured=False)),
        proportional=replace(adaptive, policy=conditions.design(policy, funds, heterogeneous=False)),
        no_exports=replace(adaptive, oil=signals(exports=False)),
        no_fx=replace(adaptive, oil=signals(fx=False)),
        no_equipment=replace(adaptive, oil=signals(equipment=False)),
        no_external=replace(adaptive, oil=signals(exports=False, fx=False, equipment=False)),
        firms=make(frozen, policy, oil, "firms"),
        firms_same_parameters=replace(adaptive, policy=policy, oil=oil, engine="firms"),
    )


def evaluate(case, tapes, actual, training=False, diagnostics=False):
    if not tapes:
        raise ValueError("empty replay")
    records = {arm: {} for arm in ARMS}
    dated = {arm: [] for arm in ARMS}
    log, failures = [], []
    for world, tape in tapes.items():
        group = case.run(tape)
        if set(group) != set(ARMS):
            raise ValueError("missing monetary arm")
        if group["B"] != group["K"]:
            raise ArithmeticError("fixed-base label changed outcomes")
        missing = {arm: run.failure for arm, run in group.items() if run.failure}
        if missing:
            entry = dict(world=world, failures=missing)
            log.append(entry)
            failures.append(entry)
        for arm, run in group.items():
            if run.failure:
                continue
            entry = dict(world=world, arm=arm)
            if training:
                values = measures(run.rows, detail=False)
            else:
                if case.engine == "adaptive":
                    values = development(run, case.labour, diagnostics)
                else:
                    core = firms_development(run, case.labour)
                    values = {k: core[k] for k in (*COMMON_METRICS, "C_sd", "Y_sd", "C_minus_Y_sd",
                                                   "inflation_4q_sd", "opposite_sign_frequency",
                                                   "C_Y_correlation")}
                if diagnostics or case.engine == 'firms':
                    values.update(attribution.explain(run, case.p, case.labour))
                values.update(starting_conditions(run))
                dated[arm].append(metrics.trajectory(run.rows))
                entry["trajectory"] = dated[arm][-1]
            records[arm][world] = values
            log.append(dict(**entry, metrics=values))
    result = dict(worlds=len(tapes), failures=failures, inference_available=not failures,
                  fixed_twins_equal=True)
    if failures:
        return result, None, log
    for arm in ARMS:
        result[arm] = uncertainty(list(records[arm].values()))
    for left, right in (("B", "F"), ("K", "F"), ("B", "K")):
        result[f"{left}_minus_{right}"] = differences(records[left], records[right])
    if diagnostics and not training:
        result["base_effects"] = {arm: base_effects(records[arm]) for arm in ARMS}
    if training:
        result["checks"] = check(actual, result["F"], len(tapes))
        result["residuals"] = {arm: {k: result[arm][k]["mean"] - v
                                     for k, v in actual.items()
                                     if k in result[arm] and result[arm][k]["mean"] is not None}
                               for arm in ARMS}
    else:
        result["dated_errors"] = {arm: metrics.errors(dated[arm], actual) for arm in ARMS}
    return result, records, log


def base_effects(records):
    """Keep zero-base worlds visible alongside the conditional growth metric."""
    rows = list(records.values())
    base = sum(r["lots_per_worker_2014"] for r in rows)
    end = sum(r["lots_per_worker_2016"] for r in rows)
    refused = sum(r["denied_pre2014"] for r in rows)
    same_bill = sum(r["denied_prior_bill_pre2014"] for r in rows)
    groups = {}
    for name, subset in (("zero", [r for r in rows if not r["investment_2014"]]),
                         ("positive", [r for r in rows if r["investment_2014"]])):
        groups[name] = dict(n=len(subset), **{
            key: fmean(r[key] for r in subset) if subset else None
            for key in ("Y_mean", "inflation_4q_mean", "large_construction_exit_2014")})
    return dict(ratio_of_means_2014_16=100 * (end/base - 1) if base else None,
                denied_prior_bill_share=same_bill/refused if refused else None, groups=groups)


def contrast(scenario, baseline):
    if scenario is None or baseline is None:
        return None
    return {arm: differences(
        {w: {k: row[k] for k in COMMON_METRICS} for w, row in scenario[arm].items()},
        {w: {k: row[k] for k in COMMON_METRICS} for w, row in baseline[arm].items()},
    ) for arm in ARMS}


def replay(task):
    law, name, case, training, actual = task
    windows, log = {}, []
    if name in ("adaptive", "firms", "firms_same_parameters"):
        early = {w: innovations(w, fit.END, law=law) for w in TRAINING_WORLDS}
        windows["training"], _, entries = evaluate(case, early, training, training=True)
        log.extend(dict(law=law, scenario=name, window="training", **entry) for entry in entries)
    late = {w: innovations(w, 90, study=2, law=law) for w in DEVELOPMENT_WORLDS}
    windows["development"], rows, entries = evaluate(case, late, actual, diagnostics=name == "adaptive")
    log.extend(dict(law=law, scenario=name, window="development", **entry) for entry in entries)
    return windows, rows, log


def run(labour, external, network, wds, cpi, adaptive, archive, jobs=4,
        calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, _, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive)
    raw = calibration.read_bytes()
    fitted = json.loads(raw)
    selected = fitted.pop("fits")
    if not compatible(fitted, basis):
        raise ValueError("changed adaptive calibration data or design")
    firms_raw = (Path(firms_model.__file__).parent / "calibration.json").read_bytes()
    frozen = json.loads(firms_raw)
    frozen_basis = {k: v for k, v in basis.items() if k != "adaptive"}
    frozen_basis["draws"] = asdict(firms_fit.DRAWS)
    if not compatible({k: v for k, v in frozen.items() if k != "fits"}, frozen_basis):
        raise ValueError("changed frozen firms calibration data or design")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, investment))
    later.update(attribution.observed(data, investment))
    report = dict(
        scope="Exploratory retrospective adaptive firms diagnostic. No policy ranking or confirmatory inference.",
        training=basis["training"], development=later,
        calibration_sha256=sha256(raw).hexdigest(), firms_calibration_sha256=sha256(firms_raw).hexdigest(),
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        uncertainty="MCSE and empirical path quantiles at fixed selected settings.",
        paired_direction="Scenario minus full adaptive on matching development worlds.",
        units=dict(investment_growth="percent", I_contribution="percentage points, 2014 to 2016 per worker",
                   log_terms="100 × log changes, quarterly output and C−Y gap, rolling four-quarter CPI", credibility_mean="fraction",
                   forecast_error="annual-equivalent decimal CPI change",
                   reserve_pressure_mean="preceding loans / (4 × preceding reserves) − 1",
                   bridge_draws="ticks", bridge_sweeps="ticks", coverage_cuts="ticks",
                   deposits_to_potential="deposits / (quote × quarterly potential lots)",
                   household_deposits_to_potential="household deposits / (quote × quarterly potential lots)",
                   forecast_bound_hits="counts by lower or upper annual-equivalent CPI forecast bound",
                   investment_levels="lots", lots_per_worker="lots per unit of opening-normalized employment",
                   denied_pre2014="unfunded investment lots through 2013 Q4",
                   large_construction_exit_2014="indicator of exit by end 2014", active_firms="counts at quarter end",
                   production_gap="production / potential − 1",
                   excess_inventory="operating inventory / potential − 0.2",
                   defaults="business counts by opening size", losses="ticks",
                   balance_sheet_ratios="mean of 2015–18 year-end balances / annual nominal external sales",
                   operating_window="2015 Q1–2019 Q3 unless otherwise stated"),
        specifications={law: {} for law in prior.LAWS}, paired={},
    )
    tasks = []
    for law in prior.LAWS:
        chosen = selected[law]["adaptive"]
        old = frozen["fits"][law]["firms"]
        if chosen["parameters"] is None:
            raise ValueError(f"no selected adaptive diagnostic for {law}; inspect fit archive")
        if chosen["exposure"] != basis["response"]["slope"]:
            raise ValueError("changed adaptive exposure")
        configs = cases(data, prices, policy, basis, foreign, chosen["parameters"], old["parameters"])
        tasks.extend((law, name, case, basis["training"], actual) for name, case in configs.items())
    records = {law: {} for law in prior.LAWS}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (windows, rows, log) in zip(tasks, pool.map(replay, tasks), strict=True):
            report["specifications"][law][name] = windows
            records[law][name] = rows
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")
    for law, group in records.items():
        base, common = group["adaptive"], group["common_prior"]
        if base and common and any({k: row[k] for k in COMMON_METRICS} !=
                                   {k: common["F"][w][k] for k in COMMON_METRICS}
                                   for w, row in base["F"].items()):
            raise ArithmeticError("common prior changed fiat")
        report["paired"][law] = {name: contrast(rows, base)
                                  for name, rows in group.items() if name != "adaptive"}
    return report
