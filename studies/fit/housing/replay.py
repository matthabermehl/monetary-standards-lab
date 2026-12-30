"""Matched scenarios for the Canadian housing and savings study."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
import json
from hashlib import sha256
from pathlib import Path

from studies.fit.adaptive import conditions
from studies.fit.firms.replay import uncertainty
from studies.fit.formation import replay as common
from studies.fit.growing.development import simulated_moments
from studies.fit.growing.fit import measures
from studies.fit.growing.model import innovations
from studies.fit.growing.replay import check
from studies.fit.investment.fit import LAWS
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.renewal import measurement
from studies.fit.transition import fit as old_fit, replay as old, model as engine
from . import demography, diagnostics, distribution, fit, model, observed, volume

HERE = Path(__file__).resolve().parent
BASELINE = old.HERE / "calibration.json"
BASELINE_SHA256 = "852f28499b95463d1b2f6279a2bdfa6b07a9b1cf0d17e5c629fc179b3c88e62c"
ARMS = old.ARMS
HORIZON = old.HORIZON
TRAINING_WORLDS = range(142001, 142129)
DEVELOPMENT_WORLDS = range(143001, 143129)
TRAINING_CASES = ("housing", "transition", "current_income", "pooled_capacity")
CONTROLS = dict(
    global_money=dict(global_money=True),
    no_haven_premium=dict(mode="no_premium", global_money=True),
    high_inflows=dict(external_share=.025),
    high_inflows_global=dict(external_share=.025, global_money=True),
    unchanged_preference=dict(mode="unchanged"),
    partial_foreign=dict(mode="partial", global_money=True),
    no_foreign_bids=dict(mode="zero"),
    no_speculation=dict(mode="off"),
    no_new_flows=dict(external_share=0.),
    pooled_capacity=dict(pooled_capacity=True),
    legacy_capital=dict(split_capital=False),
    current_income=dict(smooth_income=False),
    previous_cash_target=dict(payroll_buffer=False),
    no_equity_draw=dict(refinance=False),
    no_new_mortgages=dict(originate=False, refinance=False),
    fixed_shelter_need=dict(population=False),
    uniform_settlement=dict(geography=False),
    no_student_channel=dict(students=False),
)


@dataclass(frozen=True)
class Case(old.Case):
    engine: str = "housing"

    def run(self, shocks):
        n = len(shocks)
        policy = replace(self.policy, census=self.policy.census[:n+1])
        return engine.compare(shocks, self.p, self.labour[:n+1], policy, self.oil[:n],
                              common=self.common, extension=model)


def cases(data, prices, policy, basis, panel, foreign, selected, frozen, people):
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], HORIZON)
    design = fit.design(policy, panel, basis, development=people)
    legacy = old_fit.design(policy, panel, basis)

    def supply(p, values):
        return fit.adjusted(measurement.path(data, p, horizon=HORIZON), values["drift"])

    p = fit.config(selected, basis)
    last = old_fit.config(frozen, basis)
    full = Case(p, supply(p, selected), design, signals)
    return dict(
        housing=full, transition=old.Case(last, supply(last, frozen), legacy, signals),
        transition_same_parameters=old.Case(p, full.labour, legacy, signals),
        common_prior=replace(full, common=True),
        **{name: replace(full, policy=replace(design, **flags)) for name, flags in CONTROLS.items()},
    )


def evaluate(case, tapes, actual, training=False):
    if not tapes:
        raise ValueError("empty replay")
    log, failures = [], []
    records = {arm: {} for arm in ARMS}
    paths = {arm: [] for arm in ARMS}
    for world, shocks in tapes.items():
        group = case.run(shocks)
        if set(group) != set(ARMS) or group["B"] != group["K"]:
            raise ArithmeticError("missing arm or fixed-base label mismatch")
        missing = {a: r.failure for a, r in group.items() if r.failure}
        if missing:
            partial = {a: common.failed_path(group[a]) for a in missing}
            failure = dict(world=world, failures=missing, partial_paths=partial)
            failures.append(failure)
            log.append(failure)
        for arm, run in group.items():
            if run.failure:
                continue
            if len(run.rows) != (fit.END if training else HORIZON)+1:
                raise ValueError("incomplete path with no failure")
            record = dict(world=world, arm=arm)
            housing = case.engine == "housing"
            series = volume.measure(run.rows, run.details) if housing else run.rows
            path = None
            if training:
                values = measures(series, detail=False)
            else:
                path = metrics.trajectory(series)
                record["trajectory"] = path
                paths[arm].append(path)
                values = simulated_moments(series)
                values.update(diagnostics.investment(run, case.labour))
            if housing:
                values.update(diagnostics.diagnostics(run, case, series, path))
            records[arm][world] = values
            log.append(dict(**record, metrics=values))

    complete = {arm: rows for arm, rows in records.items() if len(rows) == len(tapes)}
    result = dict(worlds=len(tapes), failures=failures, fixed_twins_equal=True,
                  inference_available=not failures, complete_arms=list(complete),
                  arm_worlds={a: len(rows) for a, rows in records.items()}, pair_worlds={})
    result.update({a: uncertainty(list(rows.values())) for a, rows in complete.items()})
    for first, second in (("B", "F"), ("K", "F"), ("B", "K")):
        name = first+"_minus_"+second
        result["pair_worlds"][name] = len(records[first].keys() & records[second].keys())
        result[name] = (differences(records[first], records[second])
                        if first in complete and second in complete else None)
    if training:
        result["checks"] = check(actual, result["F"], len(tapes)) if "F" in complete else None
    else:
        result["dated_errors"] = {a: metrics.errors(paths[a], actual) for a in complete}
        result["distinct_gdp_paths"] = {a: len({tuple(path["Y"]) for path in paths[a]}) for a in complete}
    return result, records, log


@lru_cache(maxsize=4)
def tapes(law, training):
    worlds = TRAINING_WORLDS if training else DEVELOPMENT_WORLDS
    length, study = (fit.END, 1) if training else (HORIZON, 2)
    return {w: innovations(w, length, study=study, law=law) for w in worlds}


def replay(task):
    law, name, case, training, actual = task
    windows, log = {}, []
    if name in TRAINING_CASES:
        windows["training"], _, entries = evaluate(case, tapes(law, True), training, training=True)
        log.extend(dict(law=law, scenario=name, window="training", **entry) for entry in entries)
    windows["development"], rows, entries = evaluate(case, tapes(law, False), actual)
    log.extend(dict(law=law, scenario=name, window="development", **entry) for entry in entries)
    return windows, rows, log


def calibration_choices(calibration, basis):
    selected, current_hash = common.calibration_data(calibration, basis, "housing")
    old_basis = {key: value for key, value in basis.items() if key != "housing"}
    old_basis["draws"] = asdict(old_fit.DRAWS)
    frozen, baseline_hash = common.calibration_data(BASELINE, old_basis, "frozen transition")
    if baseline_hash != BASELINE_SHA256 or set(selected) != set(LAWS) or set(frozen) != set(LAWS):
        raise ValueError("changed frozen calibration or shock laws")
    choices = {}
    for law in LAWS:
        choices[law] = dict(housing=selected[law]["housing"], transition=frozen[law]["transition"])
        for key, choice in choices[law].items():
            if choice["parameters"] is None or choice["exposure"] != basis["response"]["slope"]:
                raise ValueError(f"missing {key} selection or changed exposure")
            passed = choice["selected_passes_search"] and choice["selected_passes_recheck"]
            if choice["diagnostic_only"] == passed or bool(choice["admissible"]) != passed:
                raise ValueError("inconsistent dual-pass status")
    return choices, current_hash, baseline_hash


def contrasts(group, count):
    base = group["housing"]
    if base["F"] != group["common_prior"]["F"]:
        raise ArithmeticError("common prior changed fiat")
    paired = {key: common.contrast(records, base, count) for key, records in group.items()
              if key != "housing"}
    # Changing global store-of-value demand for Bitcoin alone is an explicit
    # scenario interaction. It is distinct from the symmetric arm comparisons.
    asymmetric = {}
    for key in ("global_money", "no_haven_premium", "partial_foreign", "no_foreign_bids", "no_speculation"):
        bitcoin, fiat = group[key]["B"], base["F"]
        asymmetric[key] = (differences(bitcoin, fiat) if len(bitcoin) == len(fiat) == count else None)
    return paired, asymmetric


def source_hashes(folder):
    """Retain byte hashes except for unordered distribution metadata rows."""
    sources = {name: {k: value["sha256"] for k, value in
                      json.loads((folder / name / "capture.json").read_text()).items()}
               for name in ("observed", "demography", "distribution")}
    # Both captures first validate their original response bytes during load.
    # WDS can return the same 57 metadata objects in a different order.
    rows = json.loads((folder / "distribution" / "vectors.json").read_text())
    canonical = json.dumps(sorted(rows, key=lambda r: r["object"]["vectorId"]),
                           sort_keys=True, separators=(",", ":"))
    del sources["distribution"]["vectors"]
    sources["distribution"]["vectors_canonical"] = sha256(canonical.encode()).hexdigest()
    return sources


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation,
        transition, housing, archive, jobs=4, calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, formation, transition, housing)
    selection, checksum, frozen = calibration_choices(calibration, basis)
    people = demography.load(housing / "demography")
    cities = observed.load(housing / "observed")
    later, actual = old.observed(data, investment, wds, cpi, continuity)
    later.update(diagnostics.reference(data, actual, people, cities))
    survey = distribution.load(housing / "distribution")
    later.update(diagnostics.distribution_reference(survey))
    sources = source_hashes(housing)
    tasks = []
    for law, choices in selection.items():
        configs = cases(data, prices, policy, basis, panel, foreign,
                        choices["housing"]["parameters"], choices["transition"]["parameters"], people)
        tasks.extend((law, key, case, basis["training"], actual) for key, case in configs.items())
    report = dict(
        scope="Retrospective Canadian housing and monetary savings diagnostics through 2019 Q3.",
        training=basis["training"], development=later, housing_sources=sources,
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        calibration_sha256=checksum, transition_calibration_sha256=frozen, selection=selection,
        paired_direction="Scenario minus housing on matched development paths.",
        asymmetric_direction="Bitcoin scenario minus outside-expectation fiat on matched paths.",
        completeness="Withhold a comparison if any of its scheduled paths fails.",
        specifications={law: {} for law in LAWS}, paired={}, asymmetric={}, foreign_contrasts={},
    )
    records = {law: {} for law in LAWS}
    control_paths = {}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (windows, rows, log) in zip(tasks, pool.map(replay, tasks), strict=True):
            report["specifications"][law][name] = windows
            records[law][name] = rows
            if name == "housing":
                control_paths[law] = common.paths(log, ("F",))
            if name == "common_prior" and control_paths[law] != common.paths(log, ("F",)):
                raise ArithmeticError("common prior changed fiat paths or failures")
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False)+"\n")
    for law, group in records.items():
        report["paired"][law], report["asymmetric"][law] = contrasts(group, len(DEVELOPMENT_WORLDS))
        report["foreign_contrasts"][law] = {
            new+"_minus_"+old_name: common.contrast(group[new], group[old_name], len(DEVELOPMENT_WORLDS))
            for new, old_name in (("no_haven_premium", "global_money"), ("partial_foreign", "global_money"),
                                  ("high_inflows_global", "high_inflows"))
        }
    return report
