"""Predeclared training and development accounting. Never passed to the optimizer."""
from statistics import fmean, stdev

from studies.fit.labour.metrics import DATES
from studies.fit.labour.supply import quarter
from studies.fit.network.replay import YEARS, changes
from . import assets


def observed(data, continuity):
    """Compare annual average quarterly SAAR to average employment by calendar year."""
    panel = assets.load_development(continuity / "assets")
    result = {}
    workers = data["employment"]
    for key, series in panel.items():
        levels = {}
        for year in YEARS:
            dates = [f"{year}Q{q}" for q in range(1, 5)]
            levels[year] = sum(series[t] for t in dates) / sum(workers[t] for t in dates)
        result.update(changes(levels, "I" if key == "broad" else "asset_"+key))
    lagged = {}
    for year in YEARS:
        start = 4*(year-1997)
        times = range(start, start+4)
        lagged[year] = sum(panel["broad"][quarter(t)] for t in times) / sum(
            workers[quarter(t-1)] for t in times)
    result.update(changes(lagged, "lagged_broad"))
    old = {year: data["investment"][str(year)] /
           fmean(workers[f"{year}Q{q}"] for q in range(1, 5)) for year in YEARS}
    result.update(changes(old, "old_nonresidential"))
    return result


def opening(rows):
    """Retain the same 67 growth changes, even on the longer development tape."""
    rates = [100*(b.output/a.output-1) for a, b in zip(rows[:67], rows[1:68], strict=True)]
    center = fmean(rates)
    squares = [(v-center)**2 for v in rates]
    return dict(opening_growth=rates[0],
                opening_payroll_shortfall=rows[1].short_production,
                first_four_share=sum(squares[:4])/sum(squares) if sum(squares) else None,
                remaining_gdp_sd=stdev(rates[4:]))


def _total(matrix):
    return sum(map(sum, matrix))


def _term_share(q, state):
    if state.low_savings is None:
        return 0.
    total = q.book.low + q.book.high
    return (state.low_savings.locked + state.high_savings.locked)/total if total else None


def _limit(state):
    return sum(state.facility.limit) if state.facility is not None else 0


def extra(run, case):
    rows, states = run.rows, run.states
    if len(rows) not in (68, 91) or len(states) != len(rows):
        raise ValueError("invalid continuity calendar")
    early = len(rows) == 68
    dates = range(1, 68) if early else DATES
    out = opening(rows)
    out.update(
        opening_draw=sum(states[1].bridge),
        opening_plans=rows[1].produced + rows[1].short_production,
        opening_issued=rows[1].produced,
        planned_output_mean=fmean(rows[t].produced + rows[t].short_production for t in dates),
        production_change_sd=stdev(100*(rows[t].produced/rows[t-1].produced-1) for t in dates),
        payroll_shortfall_mean=fmean(rows[t].short_production for t in dates),
        released_orders_mean=fmean(sum(states[t].released) for t in dates),
    )
    if case.engine == "renewal":
        return out
    share = [_term_share(rows[t], states[t]) for t in dates]
    locked = fmean(share) if None not in share else None
    out.update(
        opening_facility_limit=_limit(states[0]),
        opening_trade_claims=_total(states[0].claims),
        opening_trade_writeoffs=_total(states[1].trade_losses),
        opening_term_share=_term_share(rows[0], states[0]),
        trade_claims=sum(_total(states[t-1].claims) for t in dates),
        trade_collections=sum(_total(states[t].trade_paid) for t in dates),
        trade_writeoffs=sum(_total(states[t].trade_losses) for t in dates),
        facility_limit_mean=fmean(_limit(states[t-1]) for t in dates),
        term_share=locked, liquid_share=1-locked if locked is not None else None,
        term_releases=sum(states[t].released_savings for t in dates),
    )
    if out["trade_claims"] != out["trade_collections"] + out["trade_writeoffs"]:
        raise ArithmeticError("trade credit losses do not reconcile")
    if not early:
        # Fixed 1997 Q1 expenditure weights are an imputation for a common lot.
        # Never add a second purchase or double count the business subtotal.
        for year in (2014, 2016):
            first = 4 * (year-1997)
            lots = sum(sum(s.investment) for s in states[first:first+4])
            for name, weight in zip(assets.COMPONENTS, case.policy.asset_weights, strict=True):
                out[f"imputed_{name}_lots_{year}"] = lots * weight
    return out
