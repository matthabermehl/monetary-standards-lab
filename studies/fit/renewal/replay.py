"""Matched Canadian renewal diagnostics with complete-arm and paired summaries."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from math import log
from pathlib import Path

from studies.fit.adaptive import attribution, beliefs, conditions, fit as adaptive_fit
from studies.fit.adaptive import model as adaptive_model
from studies.fit.adaptive.replay import (
    ARMS, COMMON_METRICS, base_effects as adaptive_base_effects, development as adaptive_development,
    starting_conditions,
)
from studies.fit.firms.replay import uncertainty
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.growing.replay import check
from studies.fit.investment import fit as prior, response
from studies.fit.investment.replay import differences
from studies.fit.labour import metrics
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.network.replay import actuals, compatible
from . import fit, measurement, model

HERE = Path(__file__).resolve().parent
ADAPTIVE_CALIBRATION = Path(adaptive_model.__file__).with_name("calibration.json")
TRAINING_WORLDS = range(102001, 102129)
DEVELOPMENT_WORLDS = range(103001, 103129)
TRAINING_CASES = ("renewal", "adaptive", "adaptive_same_parameters")
HORIZON = 90


@dataclass(frozen=True)
class Case:
    p: object
    labour: tuple
    policy: object
    oil: tuple
    engine: str = "renewal"
    common: bool = False

    def run(self, shocks):
        count = len(shocks)
        engine = model if self.engine == "renewal" else adaptive_model
        return engine.compare(shocks, self.p, self.labour[:count+1], self.policy,
                              self.oil[:count], common=self.common)


def cases(data, prices, policy, basis, panel, foreign, selected, frozen):
    signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], HORIZON)
    old_policy = conditions.design(
        policy, tuple(conditions.Balance(**row) for row in basis["adaptive"]["profiles"]))
    design = fit.design(policy, panel, basis)

    def supply(p, values, lag=2):
        return response.adjust(measurement.path(data, p, horizon=HORIZON, lag=lag),
                               prices, 0., values["drift"])

    p = fit.config(selected, basis)
    renewal = Case(p, supply(p, selected), design, signals)
    old = prior.config(frozen)
    old_conversion = replace(p, conversion_growth=Parameters().conversion_growth)
    return dict(
        renewal=renewal,
        common_prior=replace(renewal, common=True),
        legacy_projects=replace(renewal, policy=replace(design, projects=False)),
        legacy_credit=replace(renewal, policy=replace(design, invoices=False)),
        legacy_both=replace(renewal, policy=replace(design, projects=False, invoices=False)),
        pressure_level=replace(renewal, policy=replace(design, pressure="level")),
        no_pressure=replace(renewal, policy=replace(design, pressure="off")),
        prior_liquidity=replace(renewal, policy=replace(design, liquidity=None)),
        later_productivity=replace(renewal, labour=supply(p, selected, lag=1)),
        prior_conversion=replace(renewal, p=old_conversion, labour=supply(old_conversion, selected)),
        adaptive=Case(old, supply(old, frozen), old_policy, signals, "adaptive"),
        adaptive_same_parameters=replace(renewal, policy=old_policy, engine="adaptive"),
    )


def forecast_parts(belief, pressure, scarcity, expected):
    """Return log blend, reserve adjustment, and clipping when raw gross CPI is positive."""
    base = 1 + belief.credibility * belief.anchor + (1 - belief.credibility) * belief.learned
    raw = base - beliefs.PRESSURE_WEIGHT * scarcity * pressure
    total = 25 * log((1 + expected) / base)
    if raw <= 0:
        return 25 * log(base), None, None, total
    return 25 * log(base), 25 * log(raw / base), 25 * log((1 + expected) / raw), total


def forecast_split(run, case):
    mode = case.policy.pressure if case.engine == "renewal" else "level"

    def level(t):
        book = run.rows[t].book
        return book.loan / (4 * book.reserves) - 1

    def parts(t):
        if mode == "level":
            pressure = level(t-1)
        elif mode == "change":
            pressure = level(t-1) - level(t-2) if t > 1 else 0.
        else:
            pressure = 0.
        return forecast_parts(run.states[t-1].belief, pressure, case.p.scarcity_response,
                              run.states[t].expected)

    steps = {t: parts(t) for t in range(metrics.DATES.start-3, metrics.DATES.stop)}

    def rolled(i):
        if any(row[i] is None for row in steps.values()):
            return None
        return sum(steps[t-j][i] for t in metrics.DATES for j in range(4)) / len(metrics.DATES)

    return dict(forecast_blend_log=rolled(0), forecast_reserve_log=rolled(1),
                forecast_clipping_log=rolled(2), forecast_pressure_log=rolled(3),
                forecast_nonpositive_raw_quarters=sum(step[1] is None for step in steps.values()))


def shutdown_stages(run, dates):
    """Classify zero delivered investment by the first stage with no buyer lots."""
    counts = dict(no_requests=0, no_approvals=0, no_funded_orders=0, no_supplier_fills=0)
    for t in dates:
        if run.rows[t].investment:
            continue
        state = run.states[t]
        requested = sum(d.requested for d in state.decisions)
        approved = requested - sum(state.limited)
        funded = approved - sum(state.denied)
        if not requested:
            counts["no_requests"] += 1
        elif not approved:
            counts["no_approvals"] += 1
        elif not funded:
            counts["no_funded_orders"] += 1
        else:
            counts["no_supplier_fills"] += 1
    return {f"shutdown_{k}": n for k, n in counts.items()}


def paid_installment(previous, current):
    """Interest and principal collected by the bank, including partial default payments."""
    paid = current.funding.paid
    defaults = current.funding.defaults
    principal = (min(debt, cash - coupon) if default else (debt+99)//100
                 for debt, cash, coupon, default in zip(previous.book.debt, previous.book.cash,
                                                         paid, defaults, strict=True))
    return sum(paid) + sum(principal)


def installments(rows, dates):
    """Align stressed forecasts to bills presented after lines have been swept."""
    due = paid = bills = missed = 0
    for t in dates:
        before, after = rows[t], rows[t+1]
        paid += paid_installment(before, after)
        for debt, coupon, balance in zip(before.book.debt, after.funding.due,
                                         before.book.cash, strict=True):
            payment = coupon + (debt+99)//100
            due += payment
            bills += payment > 0
            missed += payment > balance
    return dict(scheduled_next_service=due, realized_next_service=paid,
                next_service_shortfall=due-paid, positive_bills=bills, missed_bills=missed)


def renewal_operations(run, case):
    period = run.states[metrics.DATES.start:metrics.DATES.stop]
    credit = [s.credit for s in period if s.credit is not None]

    def sum_states(name):
        return sum(sum(getattr(s, name)) for s in period)

    def sum_credit(name):
        return sum(sum(getattr(row, name)) for row in credit) if credit else None

    requested = sum(d.requested for s in period for d in s.decisions)
    approved = requested - sum_states("limited")
    paired_period = range(metrics.DATES.start, metrics.DATES.stop - 1)
    return dict(
        line_draws=sum_states("bridge"),
        current_invoices=sum_credit("invoices"),
        expected_receipts=sum_credit("expected_receipts"),
        next_service=sum_credit("next_service"),
        matched_next_service=sum(sum(run.states[t].credit.next_service) for t in paired_period)
        if credit else None,
        **installments(run.rows, paired_period),
        requested_line=sum_credit("requested_line"),
        underwriting_cut=sum_credit("underwriting_cut"),
        maintenance_backlog_mean=sum_states("maintenance_gap") / len(period) if case.policy.projects else None,
        maintenance_backlog_end=sum(period[-1].maintenance_gap) if case.policy.projects else None,
        replacement_installed=sum_states("replacement") if case.policy.projects else None,
        expansion_installed=sum_states("expansion") if case.policy.projects else None,
        investment_requested=requested,
        investment_approved=approved,
        approval_share=approved / requested if requested else None,
    )


def constraints(run):
    """Separate loan and reserve movements, then account for idle plants and queues."""
    initial = run.states[0]
    loan = reserves = idle = waiting = denied = 0
    for t in metrics.DATES:
        a, b = run.rows[t-2].book, run.rows[t-1].book
        loan += (b.loan - a.loan) / (4 * a.reserves)
        reserves += b.loan / 4 * (1/b.reserves - 1/a.reserves)
        prior, now = run.states[t-1], run.states[t]
        # The common efficiency and hours factors cancel in the plant share.
        weights = [sales * (k / k0) ** .25 for sales, k, k0 in
                   zip(initial.sales, prior.capital, initial.capital, strict=True)]
        idle += sum(w for w, active in zip(weights, prior.active, strict=True)
                    if not active) / sum(weights)
        waiting += sum(now.backlog)
        denied += sum(now.denied)
    n = len(metrics.DATES)
    return dict(pressure_from_loans=loan/n, pressure_from_reserves=reserves/n,
                idle_estate_share=idle/n, waiting_project_lots=waiting/n,
                cash_denied_lots=denied)


def development(run, case):
    out = adaptive_development(run, case.labour, diagnostics=True)
    out.update(attribution.explain(run, case.p, case.labour))
    out.update(starting_conditions(run))
    out.update(constraints(run))
    out.update(forecast_split(run, case))
    if case.engine == "renewal":
        out.update(renewal_operations(run, case))
    out["cancelled_project_lots"] = sum(sum(s.cancelled) for s in run.states[metrics.DATES.start:])
    stages = shutdown_stages(run, metrics.DATES)
    out["shutdown_quarters"] = sum(stages.values())
    out.update(stages)
    out.update({f"{key}_pre2014": n for key, n in shutdown_stages(run, range(1, 68)).items()})
    return out


def base_effects(records):
    out = adaptive_base_effects(records)
    out["worlds"] = len(records)
    out["shutdown_worlds"] = sum(row["shutdown_quarters"] > 0 for row in records.values())
    out["pre_2014_shutdown_worlds"] = sum(
        row["zero_investment_quarters_pre2014"] > 0 for row in records.values())
    return out


def failed_path(run):
    """A failure entry retains timing and partial activity without extrapolation."""
    last = run.rows[-1]
    return dict(completed_quarters=len(run.rows)-1, failed_quarter=len(run.rows),
                last_production_gap=last.produced / last.potential - 1,
                last_investment=last.investment,
                last_active_firms=sum(run.states[-1].active) if run.states else None,
                zero_investment_quarters=sum(q.investment == 0 for q in run.rows[1:]),
                last_maintenance_gap=sum(run.states[-1].maintenance_gap)
                if run.states and hasattr(run.states[-1], "maintenance_gap") else None)


def evaluate(case, tapes, actual, training=False):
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
        missing = {arm: group[arm].failure for arm in ARMS if group[arm].failure}
        if missing:
            entry = dict(world=world, failures=missing,
                         partial_paths={arm: failed_path(group[arm]) for arm in missing})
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
                values = development(run, case)
                dated[arm].append(metrics.trajectory(run.rows))
                entry["trajectory"] = dated[arm][-1]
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
                                     if k in result[arm] and result[arm][k]["mean"] is not None}
                               for arm in complete}
    else:
        result["base_effects"] = {arm: base_effects(rows) for arm, rows in complete.items()}
        result["dated_errors"] = {arm: metrics.errors(dated[arm], actual) for arm in complete}
    return result, records, log


def contrast(scenario, baseline, count):
    """Require the entire matching denominator independently for each arm."""
    out = {}
    for arm in ARMS:
        rows, control = scenario[arm], baseline[arm]
        if len(rows) != count or len(control) != count:
            out[arm] = None
        else:
            keys = (*COMMON_METRICS, "investment_2014", "lots_per_worker_2014",
                    "lots_per_worker_2016", "shutdown_quarters", "cancelled_project_lots")
            keys += tuple(k for k in ("line_draws", "current_invoices", "next_service",
                                      "maintenance_backlog_mean", "investment_approved", "approval_share",
                                      "matched_next_service", "realized_next_service")
                          if k in next(iter(rows.values())) and k in next(iter(control.values())))
            out[arm] = differences(
                {w: {k: row[k] for k in keys} for w, row in rows.items()},
                {w: {k: row[k] for k in keys} for w, row in control.items()})
    return out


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


def run(labour, external, network, wds, cpi, adaptive, shares, renewal, archive, jobs=4,
        calibration=HERE / "calibration.json"):
    data, prices, investment, policy, basis, panel, foreign, _ = fit.inputs(
        labour, external, network, wds, cpi, adaptive, shares, renewal)
    raw = calibration.read_bytes()
    selected = json.loads(raw)
    if not compatible({k: v for k, v in selected.items() if k != "fits"}, basis):
        raise ValueError("changed renewal calibration data or design")
    old_raw = ADAPTIVE_CALIBRATION.read_bytes()
    frozen = json.loads(old_raw)
    old_basis = {k: v for k, v in basis.items() if k != "renewal"}
    old_basis["draws"] = asdict(adaptive_fit.DRAWS)
    if not compatible({k: v for k, v in frozen.items() if k != "fits"}, old_basis):
        raise ValueError("changed frozen adaptive calibration data or design")
    longer, later, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(longer, reference["observations"]) or any(
            not same_moments(later, item["development"]["observed"])
            for item in reference["specifications"].values()):
        raise ValueError("changed outcome vintage")
    later.update(actuals(data, investment))
    later.update(attribution.observed(data, investment))
    report = dict(
        scope="Exploratory Canadian firm renewal replay with fixed settings and matched shocks.",
        training=basis["training"], development=later,
        calibration_sha256=sha256(raw).hexdigest(), adaptive_calibration_sha256=sha256(old_raw).hexdigest(),
        training_worlds=list(TRAINING_WORLDS), development_worlds=list(DEVELOPMENT_WORLDS),
        uncertainty="Monte Carlo standard errors and empirical path quantiles at fixed selected settings.",
        paired_direction="Scenario minus full renewal on matching development worlds.",
        completion="Standalone summaries and comparisons each require every scheduled world for the arms used.",
        units=dict(investment_growth="percent", I_contribution="percentage points, 2014 to 2016 per worker",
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
                   operating_window="2015 Q1–2019 Q3 unless otherwise stated"),
        specifications={law: {} for law in prior.LAWS}, paired={}, paired_worlds={},
    )
    tasks = []
    for law in prior.LAWS:
        chosen = selected["fits"][law]["renewal"]
        old = frozen["fits"][law]["adaptive"]
        if chosen["parameters"] is None:
            raise ValueError(f"no selected renewal diagnostic for {law}; inspect fit archive")
        if chosen["exposure"] != basis["response"]["slope"]:
            raise ValueError("changed renewal exposure")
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
        base, common = group["renewal"], group["common_prior"]
        if base["F"] != common["F"]:
            raise ArithmeticError("common prior changed fiat")
        report["paired"][law] = {name: contrast(rows, base, count)
                                  for name, rows in group.items() if name != "renewal"}
        report["paired_worlds"][law] = {
            name: {arm: len(rows[arm].keys() & base[arm].keys()) for arm in ARMS}
            for name, rows in group.items() if name != "renewal"
        }
    return report
