"""Matched Canadian continuity diagnostics with complete-arm and paired summaries."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path

from studies.fit.adaptive import attribution, conditions
from studies.fit.firms.replay import uncertainty
from studies.fit.growing.fit import KEYS, measures
from studies.fit.growing.model import innovations
from studies.fit.growing.replay import check
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.network.replay import actuals, compatible
from studies.fit.renewal import fit as renewal_fit, measurement, replay as renewal_replay
from . import diagnostics, fit, model

HERE = Path(__file__).resolve().parent
RENEWAL_CALIBRATION = renewal_replay.HERE / "calibration.json"
ARMS = renewal_replay.ARMS
HORIZON = renewal_replay.HORIZON
TRAINING_WORLDS = range(112001, 112129)
DEVELOPMENT_WORLDS = range(113001, 113129)
TRAINING_CASES = ("continuity", "renewal", "renewal_same_parameters")
PAIRED_DIAGNOSTICS = ("opening_growth", "opening_payroll_shortfall", "first_four_share",
                      "remaining_gdp_sd", "production_change_sd", "trade_writeoffs",
                      "liquid_share", "term_share", "opening_facility_limit")


@dataclass(frozen=True)
class Case(renewal_replay.Case):
    engine: str = "continuity"

    def run(self, shocks):
        if self.engine == "renewal":
            return super().run(shocks)
        count = len(shocks)
        return model.compare(shocks, self.p, self.labour[:count+1], self.policy,
                             self.oil[:count], common=self.common)


def cases(data, prices, policy, basis, panel, foreign, selected, frozen):
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], HORIZON)
    design = fit.design(policy, panel, basis)
    old_design = renewal_fit.design(policy, panel, basis)

    def supply(p, values):
        return response.adjust(measurement.path(data, p, horizon=HORIZON), prices, 0., values["drift"])

    p = fit.config(selected, basis)
    old = renewal_fit.config(frozen, basis)
    full = Case(p, supply(p, selected), design, signals)

    def control(**changes):
        return replace(full, policy=replace(design, **changes))

    return dict(
        continuity=full,
        prior_trade_credit=control(trade_credit=False),
        prior_facilities=control(facilities=False),
        prior_finance=control(trade_credit=False, facilities=False),
        prior_sales=control(smooth_sales=False),
        prior_inventory=control(phase_inventory=False),
        prior_production=control(smooth_sales=False, phase_inventory=False),
        prior_finance_production=control(trade_credit=False, facilities=False,
                                         smooth_sales=False, phase_inventory=False),
        prior_beliefs=control(surveyed=False),
        prior_liquidity=control(restricted=False),
        pressure_level=control(pressure="level"),
        no_pressure=control(pressure="off"),
        common_prior=replace(full, common=True),
        renewal=Case(old, supply(old, frozen), old_design, signals, engine="renewal"),
        renewal_same_parameters=replace(full, policy=old_design, engine="renewal"),
    )


def installments(rows, dates):
    """Count bank bills and payments after settling deferred trade collections."""
    due = paid = bills = missed = 0
    for t in dates:
        before, funding = rows[t], rows[t+1].funding
        for debt, coupon, interest, default, loss in zip(
                before.book.debt, funding.due, funding.paid, funding.defaults, funding.losses,
                strict=True):
            principal = (debt + 99) // 100
            payment = coupon + principal
            due += payment
            paid += interest + (debt - loss if default else principal)
            bills += payment > 0
            missed += default
    return dict(scheduled_next_service=due, realized_next_service=paid,
                next_service_shortfall=due-paid, positive_bills=bills, missed_bills=missed)


def evaluate(case, tapes, actual, training=False, *, extra=None,
             failure_detail=renewal_replay.failed_path):
    if not tapes:
        raise ValueError("empty replay")
    operations_case = replace(case, engine="renewal")
    extra = diagnostics.extra if extra is None else extra
    records = {arm: {} for arm in ARMS}
    dated = {arm: [] for arm in ARMS}
    log, failures = [], []
    for world, tape in tapes.items():
        group = case.run(tape)
        if set(group) != set(ARMS):
            raise ValueError("missing monetary arm")
        if group["B"] != group["K"]:
            raise ArithmeticError("fixed-base label changed outcomes")
        missing = {arm: group[arm].failure for arm in ARMS if group[arm].failure}
        if missing:
            entry = dict(world=world, failures=missing,
                         partial_paths={arm: failure_detail(group[arm]) for arm in missing})
            log.append(entry)
            failures.append(entry)
        for arm in ARMS:
            run = group[arm]
            if run.failure:
                continue
            if len(run.rows) != len(tape) + 1:
                raise ValueError("incomplete history without failure")
            entry = dict(world=world, arm=arm)
            if training:
                values = measures(run.rows, detail=False)
            else:
                values = renewal_replay.development(run, operations_case)
                if case.engine != "renewal":
                    dates = range(metrics.DATES.start, metrics.DATES.stop - 1)
                    values.update(installments(run.rows, dates))
                dated[arm].append(metrics.trajectory(run.rows))
                entry["trajectory"] = dated[arm][-1]
            values.update(extra(run, case))
            records[arm][world] = values
            log.append(dict(**entry, metrics=values))

    arm_worlds = {arm: len(rows) for arm, rows in records.items()}
    complete = {arm: rows for arm, rows in records.items() if len(rows) == len(tapes)}
    result = dict(worlds=len(tapes), failures=failures, inference_available=not failures,
                  fixed_twins_equal=True, arm_worlds=arm_worlds, complete_arms=list(complete),
                  standalone_complete_arms=list(complete) if failures else [])
    result.update({arm: uncertainty(list(rows.values())) for arm, rows in complete.items()})
    pairs = (("B", "F"), ("K", "F"), ("B", "K"))
    result["pair_worlds"] = {f"{a}_minus_{b}": len(records[a].keys() & records[b].keys())
                             for a, b in pairs}
    for a, b in pairs:
        name = f"{a}_minus_{b}"
        result[name] = differences(complete[a], complete[b]) if a in complete and b in complete else None
    if training:
        result["checks"] = check(actual, result["F"], len(tapes)) if "F" in complete else None
        result["residuals"] = {arm: {k: result[arm][k]["mean"] - v
                                     for k, v in actual.items()
                                     if k in KEYS and result[arm][k]["mean"] is not None}
                               for arm in complete}
    else:
        result["base_effects"] = {arm: renewal_replay.base_effects(rows) for arm, rows in complete.items()}
        result["dated_errors"] = {arm: metrics.errors(dated[arm], actual) for arm in complete}
    return result, records, log


def contrast(scenario, baseline, count):
    result = renewal_replay.contrast(scenario, baseline, count)
    for arm, paired in result.items():
        if paired is None:
            continue
        rows, control = scenario[arm], baseline[arm]
        keys = tuple(k for k in PAIRED_DIAGNOSTICS if all(
            k in row for group in (rows, control) for row in group.values()))
        if keys:
            paired.update(differences(
                {w: {k: row[k] for k in keys} for w, row in rows.items()},
                {w: {k: row[k] for k in keys} for w, row in control.items()}))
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
    log.extend(dict(law=law, scenario=name, window="development", **entry) for entry in entries)
    return windows, rows, log


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, continuity, archive, jobs=4,
        calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal, continuity)
    raw = calibration.read_bytes()
    selected = json.loads(raw)
    if not compatible({k: v for k, v in selected.items() if k != "fits"}, basis):
        raise ValueError("changed continuity calibration data or design")
    old_raw = RENEWAL_CALIBRATION.read_bytes()
    frozen = json.loads(old_raw)
    old_basis = {k: v for k, v in basis.items() if k != "continuity"}
    old_basis["draws"] = asdict(renewal_fit.DRAWS)
    if not compatible({k: v for k, v in frozen.items() if k != "fits"}, old_basis):
        raise ValueError("changed frozen renewal calibration data or design")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, investment))
    later.update(attribution.observed(data, investment))
    later.update(diagnostics.observed(data, continuity))
    report = dict(
        scope="Exploratory Canadian firm continuity replay with fixed settings and matched shocks.",
        training=basis["training"], development=later,
        calibration_sha256=sha256(raw).hexdigest(), renewal_calibration_sha256=sha256(old_raw).hexdigest(),
        adaptive_calibration_sha256=sha256(renewal_replay.ADAPTIVE_CALIBRATION.read_bytes()).hexdigest(),
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        uncertainty="Monte Carlo standard errors and empirical path quantiles at fixed selected settings.",
        paired_direction="Scenario minus full continuity on matching development worlds.",
        completion="Standalone summaries and comparisons each require every scheduled world for the arms used.",
        units=dict(investment_growth="percent",
                   I_observed="matched broad gross fixed capital formation growth per worker, percent",
                   old_nonresidential="previous industry-wide nonresidential comparison, percent",
                   I_contribution="percentage points, 2014 to 2016 per worker; observed sectors use the earlier nonresidential scope",
                   log_terms="100 × log changes, quarterly output and C−Y gap, rolling four-quarter CPI",
                   reserve_pressure_mean="preceding loan balance / (4 × preceding reserves) − 1",
                   pressure_from_loans="mean change in lagged pressure from loans at previous reserves",
                   pressure_from_reserves="mean remaining change from reserves at updated loans",
                   idle_estate_share="mean share of pre-service capacity in previously closed plants",
                   waiting_project_lots="mean end-quarter project queue, lots",
                   cash_denied_lots="approved purchases denied for cash, lots summed over scoring quarters",
                   forecast_pressure_log="total reserve adjustment including clipping",
                   forecast_reserve_log="unclipped reserve adjustment when gross expected CPI is positive",
                   forecast_clipping_log="change from raw to bounded expectation when raw gross CPI is positive",
                   line_draws="ticks summed across firms and quarters",
                   credit_flows="current invoices, expected receipts, requested lines and cuts in ticks",
                   next_service="pre-sweep stressed gross installment forecast in ticks",
                   matched_next_service="same forecast through 2019 Q2, aligned to the following quarter",
                   scheduled_next_service="coupon and mandatory principal due in 2015 Q2–2019 Q3, in ticks",
                   realized_next_service="following quarter's paid coupon and principal in ticks through 2019 Q3",
                   next_service_shortfall="scheduled less paid in ticks, excluding remaining principal losses",
                   positive_bills="firm-quarters with service due in 2015 Q2–2019 Q3",
                   missed_bills="positive bills paid less than in full",
                   denied_prior_bill_share="denied volume coinciding with a draw and unchanged external purchases",
                   project_flows="physical investment lots",
                   maintenance_backlog_mean="mean quarterly firm-total unreplaced maintenance lots",
                   approval_share="approved buyer lots divided by requested buyer lots",
                   shutdown_quarters="quarters with zero delivered national investment",
                   shutdown_stages="first zero-lot stage among requests, approvals, cash backing and supplier fills",
                   opening_growth="first-quarter real GDP growth, percent",
                   GDP_volatility="remaining_gdp_sd and production_change_sd in percentage points",
                   share_units="first_four_share, liquid_share and term_share are fractions",
                   opening_payroll_shortfall="first-quarter planned production not funded, lots",
                   finance_ticks="trade_writeoffs and opening_facility_limit in ticks",
                   operating_window="2015 Q1–2019 Q3 unless otherwise stated"),
        specifications={law: {} for law in prior.LAWS}, paired={}, paired_worlds={},
    )
    tasks = []
    slope = basis["response"]["slope"]
    for law in prior.LAWS:
        chosen = selected["fits"][law]["continuity"]
        old = frozen["fits"][law]["renewal"]
        if chosen["parameters"] is None:
            raise ValueError(f"no selected continuity diagnostic for {law}; inspect fit archive")
        if old["parameters"] is None:
            raise ValueError(f"no frozen renewal selection for {law}")
        if chosen["exposure"] != slope or old["exposure"] != slope:
            raise ValueError("changed continuity or renewal exposure")
        configs = cases(data, prices, policy, basis, panel, foreign,
                        chosen["parameters"], old["parameters"])
        tasks.extend((law, name, case, basis["training"], actual) for name, case in configs.items())
    records = {law: {} for law in prior.LAWS}
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
        for (law, name, *_), (windows, rows, log) in zip(tasks, pool.map(replay, tasks), strict=True):
            report["specifications"][law][name] = windows
            records[law][name] = rows
            for entry in log:
                archive.write(json.dumps(entry, allow_nan=False) + "\n")
    count = len(DEVELOPMENT_WORLDS)
    for law, group in records.items():
        base, common = group["continuity"], group["common_prior"]
        if base["F"] != common["F"]:
            raise ArithmeticError("common prior changed fiat")
        report["paired"][law] = {
            name: contrast(rows, base, count)
            for name, rows in group.items() if name != "continuity"
        }
        report["paired_worlds"][law] = {
            name: {arm: len(rows[arm].keys() & base[arm].keys()) for arm in ARMS}
            for name, rows in group.items() if name != "continuity"
        }
    return report
