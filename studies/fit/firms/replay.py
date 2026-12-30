"""Exploratory, paired diagnostics; any failed world blocks cell inference."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
from statistics import fmean

from studies.fit.growing.development import simulated_moments, summarize
from studies.fit.growing.fit import measures
from studies.fit.growing.model import innovations
from studies.fit.growing.replay import check, summaries
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.labour.supply import path
from studies.fit.network import model as network_model
from studies.fit.network.allocation import KEYS
from studies.fit.network.replay import actuals, changes, compatible, development as network_development
from . import fit

HERE = Path(__file__).resolve().parent
ARMS = ("F", "B", "K")
TRAINING_WORLDS = range(82001, 82129)
DEVELOPMENT_WORLDS = range(83001, 83129)


def development(run, labour, engine="firms"):
    if engine == "network":
        return network_development(run, labour)
    if len(run.states) != len(run.rows):
        raise ValueError("industry and aggregate calendars differ")
    out = simulated_moments(run.rows)
    ranges = {y: range(4*(y-1997), 4*(y-1996)) for y in range(2014, 2019)}
    totals = {y: sum(run.rows[i].investment for i in span) for y, span in ranges.items()}
    out.update(changes({y: totals[y] / fmean(labour[i].workers for i in span)
                        for y, span in ranges.items()}, "I"))
    episode = run.states[72:80]
    fields = ("investment", "sales", "proposed", "expired", "cancelled",
              "receipts", "payroll", "defaults", "losses", "denied", "unfilled",
              "deferred", "released", "limited")
    labels = {"limited": "denied", "denied": "cash_shortfall"}
    for field in fields:
        out[labels.get(field, field)] = sum(sum(getattr(s, field)) for s in episode)
    for field in ("defaults", "losses", "cancelled", "expired", "proposed"):
        out[f"{field}_all_quarters"] = sum(sum(getattr(s, field)) for s in run.states[1:])
    out["default_frequency"] = float(out["defaults"] > 0)
    for reason in ("bank_shortfall", "collateral_shortfall"):
        amounts = [sum(getattr(row.funding, reason)) for row in run.rows[72:80]]
        out[reason] = sum(amounts)
        out[reason + "_frequency"] = float(any(amounts))
    out["spread_mean"] = fmean(s.spread for s in episode)
    out["bank_equity_2014q4"] = run.rows[71].book.equity
    out["bank_equity_2016q4"] = run.rows[79].book.equity
    out["backlog_change"] = sum(run.states[79].backlog) - sum(run.states[71].backlog)
    for j, key in enumerate(KEYS):
        amounts = {y: sum(run.states[i].investment[j] for i in span) for y, span in ranges.items()}
        out.update(changes(amounts, key))
        for field in fields:
            out[f"{key}_{labels.get(field, field)}"] = sum(getattr(s, field)[j] for s in episode)
        out[f"{key}_capital_2016q4"] = run.states[79].capital[j]
        out[f"{key}_active_2016q4"] = float(run.states[79].active[j])
        out[f"{key}_backlog_2016q4"] = run.states[79].backlog[j]
    out["extraction_share_2014"] = (100 * sum(run.states[i].investment[0] for i in ranges[2014])
                                     / totals[2014] if totals[2014] else None)
    return out


@dataclass(frozen=True)
class Case:
    p: object
    labour: tuple
    policy: object
    oil: tuple
    engine: str = "firms"
    common: bool = False
    experiment: str | None = None

    def run(self, shocks):
        engine = import_module("studies.fit.firms.model") if self.engine == "firms" else network_model
        count = len(shocks)
        return engine.compare(shocks, self.p, self.labour[:count+1], self.policy,
                              self.oil[:count], common=self.common, experiment=self.experiment)


def cases(data, prices, policy, selected, frozen):
    def make(values, engine):
        p = prior.config(values)
        supply = response.adjust(path(data, p), prices, 0., values["drift"])
        return Case(p, supply, policy, network_model.prepare(policy, prices, 90), engine)
    base = make(selected["firms"]["parameters"], "firms")
    old = make(frozen["network"]["parameters"], "network")
    same = replace(base, engine="network")
    return dict(firms=base, common_prior=replace(base, common=True),
                single_return=replace(base, experiment='single_return'),
                keep_waiting=replace(base, experiment="keep_waiting"),
                episode_waiting=replace(base, experiment="episode_waiting"),
                first_year=replace(base, experiment="first_year"), network=old,
                network_common_prior=replace(old, common=True), network_same_parameters=same,
                network_same_parameters_common_prior=replace(same, common=True))


def uncertainty(records):
    estimates = summaries(records)
    for key, cell in estimates.items():
        cell.update({k: v for k, v in summarize([r[key] for r in records if r[key] is not None]).items()
                     if k in ("p05", "p50", "p95", "min", "max")})
    return estimates


def evaluate(case, tapes, actual, training):
    records = {arm: {} for arm in ARMS}
    dated = {arm: [] for arm in ARMS}
    log, failures = [], []
    for world, tape in tapes.items():
        group = case.run(tape)
        if set(group) != set(ARMS):
            raise ValueError("missing monetary arm")
        missing = {arm: run.failure for arm, run in group.items() if run.failure}
        if missing:
            entry = dict(world=world, failures=missing)
            log.append(entry)
            failures.append(entry)
        if not group["B"].failure and not group["K"].failure and group["B"] != group["K"]:
            raise ArithmeticError("fixed-base label changed outcomes")
        for arm in ARMS:
            run = group[arm]
            if run.failure:
                continue
            values = measures(run.rows, detail=False) if training else development(run, case.labour, case.engine)
            records[arm][world] = values
            if not training:
                dated[arm].append(metrics.trajectory(run.rows))
            log.append(dict(world=world, arm=arm, metrics=values,
                            **({"trajectory": dated[arm][-1]} if not training else {})))
    result = dict(worlds=len(tapes), failures=failures, inference_available=not failures,
                  fixed_twins_equal=None if failures else True)
    if failures:
        return result, None, log
    if not tapes:
        raise ValueError("empty replay")
    for arm in ARMS:
        result[arm] = uncertainty(list(records[arm].values()))
    for left, right in (("B", "F"), ("K", "F"), ("B", "K")):
        result[f"{left}_minus_{right}"] = differences(records[left], records[right])
    if training:
        result["checks"] = check(actual, result["F"], len(tapes))
        result["residuals"] = {arm: {k: result[arm][k]["mean"] - v for k, v in actual.items()
                                     if k in result[arm]} for arm in ARMS}
    else:
        result["dated_errors"] = {arm: metrics.errors(dated[arm], actual) for arm in ARMS}
    return result, records, log


def contrast(a, b):
    if a is None or b is None:
        return None
    out = {}
    for arm in ARMS:
        if a[arm].keys() != b[arm].keys():
            raise ValueError("different matched histories")
        keys = sorted(a[arm][next(iter(a[arm]))].keys() & b[arm][next(iter(b[arm]))].keys())
        out[arm] = differences({w: {k: row[k] for k in keys} for w, row in a[arm].items()},
                               {w: {k: row[k] for k in keys} for w, row in b[arm].items()})
    return out


def replay(task):
    law, configs, training, actual = task
    early = {w: innovations(w, fit.END, law=law) for w in TRAINING_WORLDS}
    late = {w: innovations(w, 90, study=2, law=law) for w in DEVELOPMENT_WORLDS}
    results, records, log = {}, {}, []
    for name, case in configs.items():
        results[name] = {}
        for window, draws, target, train in (("training", early, training, True),
                                              ("development", late, actual, False)):
            if train and name != "firms":
                continue
            cell, rows, entries = evaluate(case, draws, target, train)
            log.append(dict(law=law, scenario=name, window=window))
            log.extend(entries)
            results[name][window] = cell
            if not train:
                records[name] = rows
    for base, common in (("firms", "common_prior"), ("firms", "first_year"), ("network", "network_common_prior"),
                         ("network_same_parameters", "network_same_parameters_common_prior")):
        if records[base] and records[common] and records[base]["F"] != records[common]["F"]:
            raise ArithmeticError("common prior changed fiat")
    paired = {}
    for name, rows in records.items():
        if name != "firms":
            comparator = "common_prior" if name.endswith("_common_prior") else "firms"
            paired[name] = contrast(records[comparator], rows)
    return results, paired, log


def run(labour, external, network, wds, cpi, archive, jobs=1, calibration=HERE / "calibration.json"):
    data, prices, panel, policy, basis = fit.inputs(labour, external, network, wds, cpi)
    raw = calibration.read_bytes()
    fitted = json.loads(raw)
    selected = fitted.pop("fits")
    if not compatible(fitted, basis):
        raise ValueError("changed calibration data or design")
    network_raw = (Path(network_model.__file__).parent / "calibration.json").read_bytes()
    frozen = json.loads(network_raw)
    network_basis = dict(basis, draws=asdict(fit.network_fit.DRAWS))
    if not compatible({k: v for k, v in frozen.items() if k != "fits"}, network_basis):
        raise ValueError("changed frozen network calibration data or design")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, panel))
    report = dict(scope="Exploratory retrospective firms diagnostic. No policy ranking or confirmatory inference.",
                  training=basis["training"], development=later,
                  calibration_sha256=sha256(raw).hexdigest(), network_calibration_sha256=sha256(network_raw).hexdigest(),
                  training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
                  units=dict(investment="lots", sales="lots", shipments="lots", payroll="ticks",
                             receipts="gross B2B ticks excluding self", losses="ticks", spread="rate"),
                  uncertainty="MCSE and empirical path quantiles at fixed selected settings; not parameter uncertainty.",
                  specifications={}, paired={})
    tasks = []
    for law in prior.LAWS:
        if selected[law]["firms"]["parameters"] is None:
            raise ValueError(f"no selected firms diagnostic for {law}; inspect fit archive")
        if selected[law]["firms"]["exposure"] != basis["response"]["slope"]:
            raise ValueError("changed firms exposure")
        configs = cases(data, prices, policy, selected[law], frozen["fits"][law])
        tasks.append((law, configs, basis["training"], actual))
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for law, (cells, paired, log) in zip(prior.LAWS, pool.map(replay, tasks), strict=True):
            report["specifications"][law] = cells
            report["paired"][law] = paired
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")
    return report
