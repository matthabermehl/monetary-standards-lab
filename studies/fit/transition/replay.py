"""Replay fixed Canadian transition and formation settings on matched worlds."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
import json
from pathlib import Path

from studies.fit.adaptive import attribution, conditions
from studies.fit.continuity import diagnostics as continuity_diagnostics, replay as continuity
from studies.fit.formation import fit as formation_fit, replay as previous
from studies.fit.growing.model import innovations
from studies.fit.investment.fit import LAWS
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.network.replay import actuals
from studies.fit.renewal import measurement

from . import capital, diagnostics, fit, model, opening

HERE = Path(__file__).resolve().parent
FORMATION_CALIBRATION = previous.HERE / "calibration.json"
# The published formation report records this hash for its selected settings.
FORMATION_SHA256 = "6429515f10753d04bab0fd61e22c826ac636190e5f42f5995996f6a6bbd94741"
ARMS = previous.ARMS
HORIZON = previous.HORIZON
TRAINING_WORLDS = range(132001, 132129)
DEVELOPMENT_WORLDS = range(133001, 133129)
TRAINING_CASES = ("transition", "formation", "formation_same_parameters", "prior_cash", "raw_prices")
DISABLED = dict(cash_method="revenue", switching=False, entry=False, pricing="raw",
                separate_assets=False, mortgage=False)
CONTROLS = dict(
    prior_cash=dict(cash_method="revenue"),
    payroll_cash=dict(cash_method="payroll"),
    inherited_cash=dict(cash_method="inherited"),
    no_switching=dict(switching=False),
    no_entry=dict(entry=False),
    no_recovery=dict(switching=False, entry=False),
    revenue_network=dict(cash_method="revenue", switching=False, entry=False),
    revenue_switching=dict(cash_method="revenue", entry=False),
    revenue_quarter_buffer=dict(cash_method="revenue", buffer_months=3),
    revenue_entry=dict(cash_method="revenue", switching=False),
    raw_prices=dict(pricing="raw"),
    slack_only=dict(pricing="slack_only"),
    inventory_only=dict(pricing="inventory_only"),
    orthogonal=dict(pricing="orthogonal"),
    common_capital=dict(separate_assets=False),
    no_mortgage=dict(mortgage=False),
    inherited_context=DISABLED,
)


@dataclass(frozen=True)
class Case(previous.Case):
    engine: str = "transition"

    def run(self, shocks):
        count = len(shocks)
        return model.compare(shocks, self.p, self.labour[:count+1], self.policy,
                             self.oil[:count], common=self.common)


def cases(data, prices, policy, basis, panel, foreign, selected, frozen):
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], HORIZON)
    design = fit.design(policy, panel, basis)
    old_design = formation_fit.design(policy, panel, basis)

    def supply(p, values):
        return fit.adjusted(measurement.path(data, p, horizon=HORIZON), values["drift"])

    p = fit.config(selected, basis)
    old = formation_fit.config(frozen, basis)
    full = Case(p, supply(p, selected), design, signals)
    return dict(
        transition=full,
        formation=previous.Case(old, supply(old, frozen), old_design, signals),
        formation_same_parameters=previous.Case(p, full.labour, old_design, signals),
        common_prior=replace(full, common=True),
        **{name: replace(full, policy=replace(design, **flags)) for name, flags in CONTROLS.items()},
    )


def transition_extra(run, case):
    values = previous.formation_extra(run, case)
    values.update(diagnostics.extra(run, case))
    return values


def evaluate(case, tapes, actual, training=False):
    if case.engine == "formation":
        return previous.evaluate(case, tapes, actual, training=training)
    return continuity.evaluate(case, tapes, actual, training=training, extra=transition_extra,
                               failure_detail=previous.failed_path)


@lru_cache(maxsize=4)
def tapes(law, training):
    worlds = TRAINING_WORLDS if training else DEVELOPMENT_WORLDS
    length, study = (fit.END, 1) if training else (HORIZON, 2)
    return {world: innovations(world, length, study=study, law=law) for world in worlds}


def replay(task):
    law, name, case, training, actual = task
    windows, log = {}, []
    if name in TRAINING_CASES:
        windows["training"], _, entries = evaluate(case, tapes(law, True), training, training=True)
        log.extend(dict(law=law, scenario=name, window="training", **entry) for entry in entries)
    window, rows, entries = evaluate(case, tapes(law, False), actual)
    window["distinct_gdp_paths"] = {
        arm: len({tuple(entry["trajectory"]["Y"]) for entry in entries if entry.get("arm") == arm})
        for arm in window["complete_arms"]
    }
    windows["development"] = window
    log.extend(dict(law=law, scenario=name, window="development", **entry) for entry in entries)
    return windows, rows, log


def assert_inherited(scenario, scenario_paths, benchmark, benchmark_paths):
    try:
        previous.assert_inherited(scenario, benchmark)
    except ArithmeticError as error:
        raise ArithmeticError("disabled transition changed formation metrics") from error
    if scenario_paths != benchmark_paths:
        raise ArithmeticError("disabled transition changed formation paths or failures")


def calibration_choices(calibration, basis):
    selected, current_hash = previous.calibration_data(calibration, basis, "transition")
    formation_basis = {key: value for key, value in basis.items() if key != "transition"}
    formation_basis["draws"] = asdict(formation_fit.DRAWS)
    frozen, baseline_hash = previous.calibration_data(
        FORMATION_CALIBRATION, formation_basis, "frozen formation")
    if baseline_hash != FORMATION_SHA256:
        raise ValueError("changed frozen formation calibration hash")
    if set(selected) != set(LAWS) or set(frozen) != set(LAWS):
        raise ValueError("changed calibration shock laws")
    choices = {}
    for law in LAWS:
        choices[law] = dict(transition=selected[law]["transition"], formation=frozen[law]["formation"])
        for name, choice in choices[law].items():
            if choice["parameters"] is None:
                raise ValueError(f"no selected {name} diagnostic for {law}; inspect fit archive")
            if choice["exposure"] != basis["response"]["slope"]:
                raise ValueError(f"changed {name} exposure")
            joint_pass = choice["selected_passes_search"] and choice["selected_passes_recheck"]
            if choice["diagnostic_only"] == joint_pass or bool(choice["admissible"]) != joint_pass:
                raise ValueError(f"inconsistent {name} selection label for {law}")
    return choices, current_hash, baseline_hash


def observed(data, investment, wds, cpi, continuity_source):
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, investment))
    later.update(attribution.observed(data, investment))
    later.update(continuity_diagnostics.observed(data, continuity_source))
    return later, actual


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        transition, archive, jobs=4, calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition)
    selection, checksum, formation_hash = calibration_choices(calibration, basis)
    later, actual = observed(data, investment, wds, cpi, continuity)
    tasks, openings = [], {}
    for law, choices in selection.items():
        configs = cases(data, prices, policy, basis, panel, foreign,
                        choices["transition"]["parameters"], choices["formation"]["parameters"])
        full = configs["transition"]
        openings[law] = opening.compare(full.p, full.policy)
        tasks.extend((law, name, case, basis["training"], actual) for name, case in configs.items())

    report = dict(
        scope="Retrospective Canadian transition replay with fixed settings and matched shocks through 2019 Q3.",
        training=basis["training"], development=later, opening_experiment=openings,
        balance_reference={**capital.observed(transition / "capital"),
                           **{f"training_{name}_coverage": basis["transition"]["household"]["rule"][field]
                              for name, field in (("principal", "mortgage_to_spending"),
                                                  ("housing", "housing_to_spending"))}},
        calibration_sha256=checksum, formation_calibration_sha256=formation_hash,
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        uncertainty="Monte Carlo standard errors and empirical path quantiles at fixed selected settings.",
        paired_direction="Scenario minus transition on matching development worlds.",
        completion="Standalone summaries and comparisons each require every scheduled world for the arms used.",
        units=dict(growth="percent", growth_errors="percentage points", project_flows="physical lots",
                   credit_flows="nominal ticks", I_observed="broad gross fixed capital formation per worker",
                   I_model="installed lots per worker", operating_window="2015 Q1–2019 Q3"),
        specifications={law: {} for law in LAWS}, paired={}, paired_worlds={}, selection=selection,
    )
    records = {law: {} for law in LAWS}
    dated = {law: {} for law in LAWS}
    checked = {"transition": ("F",), "common_prior": ("F",),
               "formation_same_parameters": ARMS, "inherited_context": ARMS}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (windows, rows, log) in zip(tasks, pool.map(replay, tasks), strict=True):
            report["specifications"][law][name] = windows
            records[law][name] = rows
            if name in checked:
                dated[law][name] = previous.paths(log, checked[name])
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")

    count = len(DEVELOPMENT_WORLDS)
    for law, group in records.items():
        base, common = group["transition"], group["common_prior"]
        paths = dated[law]
        if base["F"] != common["F"] or paths["transition"] != paths["common_prior"]:
            raise ArithmeticError("common prior changed fiat")
        assert_inherited(group["inherited_context"], paths["inherited_context"],
                         group["formation_same_parameters"], paths["formation_same_parameters"])
        report["paired"][law] = {name: previous.contrast(rows, base, count)
                                 for name, rows in group.items() if name != "transition"}
        report["paired_worlds"][law] = {
            name: {arm: len(rows[arm].keys() & base[arm].keys()) for arm in ARMS}
            for name, rows in group.items() if name != "transition"
        }
    report["inherited_context_matches_formation"] = True
    return report
