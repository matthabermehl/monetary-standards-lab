"""Matched Canadian formation diagnostics with frozen continuity benchmarks."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.adaptive import attribution, conditions
from studies.fit.continuity import diagnostics as legacy_diagnostics, fit as legacy_fit, replay as legacy
from studies.fit.growing.model import innovations
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.network.replay import actuals, compatible
from studies.fit.renewal import fit as renewal_fit, measurement, replay as renewal_replay
from . import diagnostics, fit, model

HERE = Path(__file__).resolve().parent
CONTINUITY_CALIBRATION = legacy.HERE / "calibration.json"
RENEWAL_CALIBRATION = legacy.RENEWAL_CALIBRATION
ARMS = legacy.ARMS
HORIZON = legacy.HORIZON
TRAINING_WORLDS = range(122001, 122129)
DEVELOPMENT_WORLDS = range(123001, 123129)
TRAINING_CASES = ("formation", "continuity", "continuity_same_parameters",
                  "payroll_cash", "inherited_cash")
SHOCKS = ("technology_sd", "demand_sd", "cost_sd")


@dataclass(frozen=True)
class Case(legacy.Case):
    engine: str = "formation"

    def run(self, shocks):
        count = len(shocks)
        return model.compare(shocks, self.p, self.labour[:count+1], self.policy,
                             self.oil[:count], common=self.common)


def cases(data, prices, policy, basis, panel, foreign, selected, frozen, restored):
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], HORIZON)
    design = fit.design(policy, panel, basis)
    old_design = legacy_fit.design(policy, panel, basis)

    def supply(p, values):
        return response.adjust(measurement.path(data, p, horizon=HORIZON), prices, 0., values["drift"])

    p = fit.config(selected, basis)
    old = legacy_fit.config(frozen, basis)
    full = Case(p, supply(p, selected), design, signals)

    def control(**changes):
        return replace(full, policy=replace(design, **changes))

    return dict(
        formation=full,
        continuity=legacy.Case(old, supply(old, frozen), old_design, signals),
        continuity_same_parameters=legacy.Case(p, full.labour, old_design, signals),
        prior_opening=control(run_in=False),
        payroll_cash=control(cash_basis="payroll"),
        inherited_cash=control(cash_basis="inherited"),
        prior_replacement=control(defer_replacement=False),
        prior_expansion=control(exposed_expansion=False),
        prior_assets=control(asset_demand=False),
        prior_savings=control(renewed_savings=False),
        prior_horizon_beliefs=control(horizon_beliefs=False),
        prior_projects=control(defer_replacement=False, exposed_expansion=False),
        prior_opening_projects=control(run_in=False, defer_replacement=False, exposed_expansion=False),
        extra_lag=control(extra_lag=True),
        omit_crisis=control(omit_crisis=True),
        pressure_level=control(pressure="level"),
        no_pressure=control(pressure="off"),
        common_prior=replace(full, common=True),
        inherited_context=control(run_in=False, defer_replacement=False, exposed_expansion=False,
                                  asset_demand=False, renewed_savings=False, horizon_beliefs=False),
        restored_shocks=replace(full, p=replace(p, **{key: restored[key] for key in SHOCKS})),
    )


def formation_extra(run, case):
    values = {key: value for key, value in legacy_diagnostics.extra(run, case).items()
              if not key.startswith("imputed_")}
    values.update(diagnostics.extra(run, case))
    return values


def evaluate(case, tapes, actual, training=False):
    extra = formation_extra if case.engine == "formation" else None
    return legacy.evaluate(case, tapes, actual, training=training, extra=extra,
                           failure_detail=failed_path)


def failed_path(run):
    detail = renewal_replay.failed_path(run)
    if isinstance(run, model.Run) and (run.prefix.failure or run.failure.startswith("opening:")):
        detail.update(stage="prehistory" if run.prefix.failure else "switch",
                      completed_pre_quarters=len(run.prefix.rows)-1, failed_quarter=None,
                      pre_defaults=sum(sum(s.defaults) for s in run.prefix.states[1:]))
    return detail


def contrast(scenario, baseline, count):
    """Include shared diagnostics only when both designs complete the entire arm."""
    if count < 1:
        raise ValueError("empty paired replay")
    result = {}
    for arm in ARMS:
        rows, control = scenario[arm], baseline[arm]
        result[arm] = None
        if len(rows) != count or len(control) != count:
            continue
        keys = tuple(key for key in next(iter(rows.values()))
                     if all(key in row for group in (rows, control) for row in group.values()))
        result[arm] = differences({world: {key: row[key] for key in keys} for world, row in rows.items()},
                                  {world: {key: row[key] for key in keys} for world, row in control.items()})
    return result


def replay(task):
    law, name, case, training, actual = task
    windows, log = {}, []
    if name in TRAINING_CASES:
        early = {w: innovations(w, fit.END, study=1, law=law) for w in TRAINING_WORLDS}
        windows["training"], _, entries = evaluate(case, early, training, training=True)
        log.extend(dict(law=law, scenario=name, window="training", **entry) for entry in entries)
    late = {w: innovations(w, HORIZON, study=2, law=law) for w in DEVELOPMENT_WORLDS}
    windows["development"], rows, entries = evaluate(case, late, actual)
    windows["development"]["distinct_gdp_paths"] = {
        arm: len({tuple(entry["trajectory"]["Y"]) for entry in entries if entry.get("arm") == arm})
        for arm in windows["development"]["complete_arms"]
    }
    log.extend(dict(law=law, scenario=name, window="development", **entry) for entry in entries)
    return windows, rows, log


def paths(log, arms):
    """Extract dated paths and failure metadata for comparator checks."""
    result = {}
    for entry in log:
        if entry["window"] != "development":
            continue
        world = entry["world"]
        if entry.get("arm") in arms:
            result[world, entry["arm"]] = entry["trajectory"]
        for arm in entry.get("failures", {}):
            if arm in arms:
                result[world, arm] = (entry["failures"][arm], entry["partial_paths"][arm])
    return result


def assert_inherited(scenario, benchmark):
    for arm in ARMS:
        rows, control = scenario[arm], benchmark[arm]
        if rows.keys() != control.keys() or any(
                key not in rows[w] or rows[w][key] != value
                for w, row in control.items() for key, value in row.items()
                if not key.startswith("imputed_")):
            raise ArithmeticError(f"inherited formation context changed continuity metrics in {arm}")


def calibration_data(path, basis, label):
    raw = path.read_bytes()
    saved = json.loads(raw)
    if not compatible({key: value for key, value in saved.items() if key != "fits"}, basis):
        raise ValueError(f"changed {label} calibration data or design")
    return saved["fits"], sha256(raw).hexdigest()


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        archive, jobs=4, calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation)
    selected, current_hash = calibration_data(calibration, basis, "formation")
    legacy_basis = {key: value for key, value in basis.items() if key != "formation"}
    legacy_basis["draws"] = asdict(legacy_fit.DRAWS)
    frozen, legacy_hash = calibration_data(CONTINUITY_CALIBRATION, legacy_basis, "frozen continuity")
    renewal_basis = {key: value for key, value in legacy_basis.items() if key != "continuity"}
    renewal_basis["draws"] = asdict(renewal_fit.DRAWS)
    shock_fit, shock_hash = calibration_data(RENEWAL_CALIBRATION, renewal_basis, "frozen renewal")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, investment))
    later.update(attribution.observed(data, investment))
    later.update(legacy_diagnostics.observed(data, continuity))
    report = dict(
        scope="Exploratory Canadian formation replay with fixed settings and matched shocks through 2019 Q3.",
        training=basis["training"], development=later,
        calibration_sha256=current_hash, continuity_calibration_sha256=legacy_hash,
        renewal_calibration_sha256=shock_hash,
        adaptive_calibration_sha256=sha256(renewal_replay.ADAPTIVE_CALIBRATION.read_bytes()).hexdigest(),
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        uncertainty="Monte Carlo standard errors and empirical path quantiles at fixed selected settings.",
        paired_direction="Scenario minus full formation on matching development worlds.",
        completion="Standalone summaries and comparisons each require every scheduled world for the arms used.",
        shock_sensitivity="Restored renewal shock amplitudes at the selected formation drift.",
        units=dict(growth="percent", growth_errors="percentage points", project_flows="physical lots",
                   credit_flows="nominal ticks", I_observed="broad gross fixed capital formation per worker",
                   I_model="installed lots per worker", operating_window="2015 Q1–2019 Q3"),
        specifications={law: {} for law in prior.LAWS}, paired={}, paired_worlds={}, selection={},
    )
    tasks = []
    slope = basis["response"]["slope"]
    for law in prior.LAWS:
        choices = dict(formation=selected[law]["formation"], continuity=frozen[law]["continuity"],
                       renewal=shock_fit[law]["renewal"])
        for name, choice in choices.items():
            if choice["parameters"] is None:
                raise ValueError(f"no selected {name} diagnostic for {law}; inspect fit archive")
            if choice["exposure"] != slope:
                raise ValueError(f"changed {name} exposure")
        report["selection"][law] = choices
        configs = cases(data, prices, policy, basis, panel, foreign,
                        choices["formation"]["parameters"], choices["continuity"]["parameters"],
                        choices["renewal"]["parameters"])
        tasks.extend((law, name, case, basis["training"], actual) for name, case in configs.items())
    records = {law: {} for law in prior.LAWS}
    dated = {law: {} for law in prior.LAWS}
    path_arms = {"formation": ("F",), "common_prior": ("F",),
                 "continuity_same_parameters": ARMS, "inherited_context": ARMS}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (windows, rows, log) in zip(tasks, pool.map(replay, tasks), strict=True):
            report["specifications"][law][name] = windows
            records[law][name] = rows
            if name in path_arms:
                dated[law][name] = paths(log, path_arms[name])
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")
    count = len(DEVELOPMENT_WORLDS)
    for law, group in records.items():
        base, common = group["formation"], group["common_prior"]
        if base["F"] != common["F"] or dated[law]["formation"] != dated[law]["common_prior"]:
            raise ArithmeticError("common prior changed fiat")
        assert_inherited(group["inherited_context"], group["continuity_same_parameters"])
        if dated[law]["inherited_context"] != dated[law]["continuity_same_parameters"]:
            raise ArithmeticError("inherited formation context changed continuity paths")
        report["paired"][law] = {name: contrast(rows, base, count)
                                 for name, rows in group.items() if name != "formation"}
        report["paired_worlds"][law] = {
            name: {arm: len(rows[arm].keys() & base[arm].keys()) for arm in ARMS}
            for name, rows in group.items() if name != "formation"
        }
    report["inherited_context_matches_continuity"] = True
    return report
