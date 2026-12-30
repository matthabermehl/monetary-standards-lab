"""Replay-only measurements of working cash, legal transfers and real stocks."""
from statistics import fmean, median

from studies.fit.formation.assets import COMPONENTS
from studies.fit.labour.metrics import DATES
from . import capital, household, prices


def transfers(details):
    return dict(entries=sum(sum(d.sale.entered) for d in details),
                successor_equity=sum(sum(d.sale.seed) for d in details),
                estate_recovery=sum(sum(d.sale.recovery) for d in details),
                redirected_lots=sum(sum(map(sum, d.route.redirected)) for d in details),
                blocked_lots=sum(sum(d.route.blocked) for d in details),
                setup_lots=sum(d.setup for d in details))


def extra(run, case):
    out = prices.overlap(run, case.p, case.labour)
    # Same training dates and stock comparators for both lengths of replay.
    out.update(capital.stock_comparison(capital.asset_totals(run.details[48].stocks),
                                        capital.asset_totals(run.details[67].stocks)))
    for key in ("principal", "housing"):
        out[f"training_{key}_coverage"] = median(
            getattr(d.balance, key)/(q.purchases*q.quote)
            for d, q in zip(run.details[:68], run.rows[:68], strict=True))
    initial = run.prefix.rows[0]
    out["pre_cash_payroll"] = initial.book.firm / (initial.wage * initial.produced)
    out["pre_construction_defaults"] = sum(sum(s.defaults[2:4]) for s in run.prefix.states[1:])
    out["split_construction_firms"] = sum(run.states[0].active[2:4])
    out["split_outstanding_losses"] = sum(run.details[0].losses)
    for name, steps in (("pre", run.prefix.details[1:]), ("post", run.details[1:])):
        out.update({f"{name}_{k}": v for k, v in transfers(steps).items()})

    dates = range(1, 68) if len(run.rows) == 68 else DATES
    details = [run.details[t] for t in dates]
    services = [d.service for d in details if d.service]
    rows = [run.rows[t] for t in dates]
    rule = case.policy.account_rule
    delivered = sum(r.investment for r in rows)
    unfilled = sum(sum(run.states[t].unfilled) for t in dates)
    end = details[-1]
    out.update(transfers(details))
    out.update(
        funded_unfilled_share=unfilled/(delivered+unfilled) if delivered+unfilled else None,
        operating_firms=fmean(sum(run.states[t].active) for t in dates),
        construction_firms=fmean(sum(run.states[t].active[2:4]) for t in dates),
        mortgage_open=run.prefix.details[0].balance.principal,
        mortgage_end=end.balance.principal,
        mortgage_interest=sum(s.interest_paid for s in services),
        mortgage_principal=sum(s.principal_paid for s in services),
        mortgage_arrears=end.balance.principal_arrears + end.balance.interest_arrears,
        mortgage_to_spending=fmean(d.balance.principal / (q.quote*q.purchases)
                                   for d, q in zip(details, rows, strict=True)),
        housing_to_spending=fmean(d.balance.housing / (q.quote*q.purchases)
                                  for d, q in zip(details, rows, strict=True)),
        deposit_gap_quarters=fmean(household.deposit_gap(q.book.low+q.book.high, q.quote*q.purchases, rule)
                                    / (q.quote*q.purchases) for q in rows),
        business_capital_end=sum(capital.productive_by_buyer(end.stocks)),
    )
    for i, name in enumerate(COMPONENTS):
        out[f"stock_{name}_end"] = sum(row[i] for row in end.stocks)
        out[f"wear_{name}"] = sum(row[i] for d in details for row in d.wear)
        out[f"installed_{name}"] = sum(row[i] for d in details for row in d.installed)
    return out
