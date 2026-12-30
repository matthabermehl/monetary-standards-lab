"""Trace quantities and financial stocks using only completed settlements."""
from math import sqrt
from statistics import fmean, median

from studies.fit.labour.metrics import DATES
from studies.fit.network.replay import YEARS, changes
from . import assets, projects


def _ratio(a, b):
    return a / b if b else None


def _revenue(q, state):
    return q.quote * sum(sales - state.shipments[i][i] for i, sales in enumerate(state.sales))


def opening(run):
    rows, pre = run.rows, run.prefix
    rates = [100*(b.output/a.output-1) for a, b in zip(rows[:3], rows[1:4], strict=True)]
    center = fmean(rates)
    q, state = rows[0], run.states[0]
    sales = _revenue(q, state)
    out = dict(pre_defaults=sum(sum(s.defaults) for s in pre.states[1:]),
               pre_loan_losses=sum(sum(s.losses) for s in pre.states[1:]),
               pre_trade_losses=sum(sum(map(sum, s.trade_losses)) for s in pre.states[1:]),
               pre_payroll_shortfall=sum(r.short_production for r in pre.rows[1:]),
               pre_cash_revenue=_ratio(pre.rows[0].book.firm, _revenue(pre.rows[0], pre.states[0])),
               opening_advance_repaid=pre.rows[-1].book.advance - q.book.advance,
               opening_active=sum(state.active),
               opening_cash_revenue=_ratio(q.book.firm, sales),
               opening_cash_payroll=_ratio(q.book.firm, q.payroll_low + q.payroll_high),
               opening_claims_revenue=_ratio(sum(map(sum, state.claims)), sales),
               opening_backlog=sum(d.backlog for d in state.decisions),
               first_forecast=100*run.states[1].expected,
               first_three_sd_floor=sqrt(sum((x-center)**2 for x in rates) / 66))
    for t, change in enumerate(rates, 1):
        out[f"growth_q{t}"] = change
        out[f"shortfall_q{t}"] = rows[t].short_production
    return out


def deposits(run, dates):
    observations = []
    for t in dates:
        q, s = run.rows[t], run.states[t]
        total = q.book.low + q.book.high
        locked = s.low_savings.locked + s.high_savings.locked
        spending = q.quote * q.purchases
        observations.append(dict(total=_ratio(total, spending), term=_ratio(locked, spending),
                                 accessible=_ratio(total-locked, spending), share=_ratio(locked, total)))
    out = {}
    for name in observations[0]:
        values = [row[name] for row in observations if row[name] is not None]
        out[f"deposit_{name}_median"] = median(values) if len(values) == len(dates) else None
    out["term_positive_quarters"] = sum(bool(row["share"]) for row in observations)
    out["term_share_end"] = observations[-1]["share"]
    return out


def investment(run, case):
    out, initial = {}, run.prefix.states[0]
    exposures = projects.buyer_exposure(initial)
    groups = dict(extractors=projects.EXTRACTION,
                  suppliers=tuple(i for i, x in enumerate(exposures) if x),
                  other_buyers=tuple(i for i, x in enumerate(exposures)
                                     if not x and i not in projects.EXTRACTION))
    levels = {key: {} for key in assets.COMPONENTS}
    for year in YEARS:
        start = 4 * (year-1997)
        dates = range(start, start+4)
        workers = sum(case.labour[t].workers for t in dates)
        if case.policy.asset_demand:
            for i, name in enumerate(assets.COMPONENTS):
                lots = sum(run.allocations[t][i] for t in dates)
                levels[name][year] = lots / workers
                out[f"asset_{name}_lots_{year}"] = lots
        if year > 2016:
            continue
        total = 0
        for group, indices in groups.items():
            def flow(name):
                return sum(getattr(run.states[t], name)[i] for t in dates for i in indices)

            for name in ("replacement", "expansion", "wear", "cancelled", "limited", "denied"):
                out[f"{group}_{name}_{year}"] = flow(name)
            out[f"{group}_gap_{year}"] = sum(run.states[start+3].maintenance_gap[i] for i in indices)
            total += flow("replacement") + flow("expansion")
        if total != sum(run.rows[t].investment for t in dates):
            raise ArithmeticError("buyer groups do not reconcile")
    for name, values in levels.items():
        if values:
            out.update(changes(values, "asset_" + name))
    return out


def extra(run, case):
    training = len(run.rows) == 68
    out = opening(run)
    out.update(deposits(run, range(68) if training else DATES))
    if not training:
        out.update(investment(run, case))
        # At the split an industry may already be idle. Use the same plants
        # and normalization as the capacity calculation, before any closures.
        initial = run.prefix.states[0]
        idle = []
        for t in DATES:
            prior = run.states[t-1]
            weights = [s*(k/k0)**.25 for s, k, k0 in
                       zip(initial.sales, prior.capital, initial.capital, strict=True)]
            idle.append(sum(w for w, live in zip(weights, prior.active, strict=True)
                            if not live) / sum(weights))
        out["idle_estate_share"] = sum(idle)/len(idle)
    return out
