"""Fixed-candidate paired replications and departures from the training assumptions."""
from dataclasses import replace
from math import prod, sqrt
from statistics import fmean, stdev

from .fit import KEYS, measures, targets
from .model import CAPITAL_RATIO, WEAR, Shock, compare, innovations

WORLDS = range(46001, 46129)


def bridge(growth, shares):
    """Estimate a relative-price proxy using both nominal shares and volume ratios."""
    share = "household_consumption"
    relative_volume = prod((100 + c) / (100 + y)
                           for c, y in zip(growth["C"], growth["Y"], strict=True))
    relative_price = shares["closing"][share] / shares["opening"][share] / relative_volume
    # First-order two-price approximation, using the average headline spending share.
    estimate = relative_price ** (-1 / (len(growth["C"]) * (1 - shares["mean"][share]))) - 1
    return dict(volume_ratio_growth=relative_volume - 1, deflator_ratio_growth=relative_price - 1,
                implied_conversion_growth=estimate,
                domestic_opening={k: value / (1 - shares["opening"]["residual"])
                                  for k, value in shares["opening"].items() if k != "residual"})


def shares(row):
    return dict(household_consumption=row.purchases / row.produced,
                fixed_investment=row.investment / row.produced,
                government_consumption=row.public / row.produced,
                inventory_change=1 - (row.purchases + row.investment + row.public) / row.produced)


def operating(rows):
    paid = rows[1:]
    first = next((q.period for q in paid if q.funding.rationed), None)
    return dict(first_rationed_quarter=first,
                rationed_fraction=fmean(q.funding.rationed for q in paid),
                payroll_limited_fraction=fmean(q.short_production > 0 for q in paid),
                unfilled_fraction=fmean(q.short_orders > 0 for q in paid),
                floor_fraction=fmean(q.annual_rate == 0 for q in paid),
                final_inventory_over_output=rows[-1].inventory / rows[-1].produced,
                base_multiple=rows[-1].book.reserves / rows[0].book.reserves,
                deposit_multiple=rows[-1].book.deposits / rows[0].book.deposits)


def summaries(records):
    result = {}
    for key in records[0]:
        values = [row[key] for row in records if row[key] is not None]
        result[key] = dict(mean=fmean(values) if values else None, n=len(values),
                           mcse=stdev(values) / sqrt(len(values)) if len(values) > 1 else None)
    return result


def check(observed, estimates, count):
    result = {}
    for target in targets(observed):
        row = estimates[target.name]
        residual = row["mean"] - target.observed
        result[target.name] = dict(residual=residual, passes=(
            row["n"] == count and abs(residual) <= target.tolerance
            and row["mcse"] is not None and row["mcse"] <= target.max_mcse))
    return result


def paired(law, params, observed, worlds=WORLDS):
    """No selection or averaging over failed histories. Retain all reasons."""
    by_arm = {"F": [], "B": []}
    closing = []
    failures = []
    alternatives = {
        "no_scarcity_in_expectations": replace(params, scarcity_response=0),
        "one_price": replace(params, conversion_growth=0),
        "no_household_rate_response": replace(params, interest_response=0),
        "zero_expectation_anchor": replace(params, expectation_anchor=0),
    }
    sensitivity = {label: {"F": [], "B": []} for label in alternatives}
    for world in worlds:
        tape = innovations(world, 70, law=law)
        for scenario, config in (("reference", params), *alternatives.items()):
            group = compare(tape, config)
            for arm in by_arm:
                run = group[arm]
                if run.failure:
                    failures.append(dict(scenario=scenario, world=world, arm=arm, reason=run.failure))
                    continue
                row = measures(run.rows) | operating(run.rows)
                if scenario == "reference":
                    by_arm[arm].append(row)
                    if arm == "F":
                        closing.append(shares(run.rows[-1]))
                else:
                    sensitivity[scenario][arm].append(row)
    result = dict(worlds=len(worlds), failures=failures, fixed_twins_equal=True)
    if failures:
        return result
    estimates = {arm: summaries(values) for arm, values in by_arm.items()}
    score = check(observed, estimates["F"], len(worlds))
    result.update(estimates=estimates, fiat_check=score,
                  all_eight=all(cell["passes"] for cell in score.values()),
                  fiat_closing_shares=summaries(closing))
    result["sensitivity"] = {
        scenario: {arm: {key: fmean(row[key] for row in values)
                         for key in (*KEYS, "rationed_fraction")} for arm, values in group.items()}
        for scenario, group in sensitivity.items()
    }
    return result


def long_runs(params):
    result = {}
    for name, config in (("reference", params), ("full_payout", replace(params, retain=False)),
                         ("steady_investment", replace(params, opening_investment=(
                             WEAR + params.trend) * CAPITAL_RATIO)),
                         ("no_trends", replace(params, conversion_growth=0, trend=0))):
        runs = compare([Shock()] * 280, config)
        result[name] = {}
        for arm in ("F", "B"):
            run = runs[arm]
            if run.failure:
                result[name][arm] = dict(failure=run.failure)
                continue
            result[name][arm] = dict(operating(run.rows),
                shares_q70=shares(run.rows[70]), shares_q280=shares(run.rows[-1]),
                windows=[{key: value for key, value in measures(run.rows[i:i+71]).items()
                          if key.endswith("_mean")} for i in (0, 70, 210)])
    return result


def continuations(law, params):
    histories = []
    failures = []
    for world in range(47001, 47129):
        run = compare(innovations(world, 90, study=2, law=law), params)
        for arm in ("F", "B"):
            if run[arm].failure:
                failures.append(dict(world=world, arm=arm, reason=run[arm].failure))
        histories.append(run["F"].rows)
    return (None if failures else histories), failures
