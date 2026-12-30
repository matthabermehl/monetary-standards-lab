"""Separate opening cash scale, industry weights and within-industry splits."""
from dataclasses import replace

from studies.fit.network.allocation import split
from . import finance, model


def pairwise(totals, weights):
    rows = [split(sum(totals[i:i+2]), weights[i:i+2]) for i in range(0, len(totals), 2)]
    return tuple(value for row in rows for value in row)


def alternatives(p, policy):
    # Compare pre-invoice allocations. Reuse the ordinary invoice rule when
    # running each history so counterparties can only defer funded amounts.
    def balances(method):
        return model._opening(p, replace(policy, cash_method=method, trade_credit=False))

    original, _ = balances("revenue")
    revised, firms = balances("matched")
    old, new = original.book.cash, revised.book.cash
    sales = tuple(revised.quote * (n - firms.shipments[i][i]) for i, n in enumerate(firms.sales))
    payroll = tuple(revised.wage * n for n in firms.sales)
    sector_sales = finance.opening_cash(policy.cash_data, payroll, sales, revised.book.deposits,
                                        method="revenue")
    return dict(old=old, new=new, old_total_new_weights=split(sum(old), new),
                new_total_old_weights=split(sum(new), old), old_sectors_new_split=pairwise(old, new),
                new_sectors_old_split=pairwise(new, old), sector_sales=sector_sales)


def compare(p, policy):
    """Seven deterministic 1995–96 histories, outside selection and scoring."""
    result = {}
    for name, cash in alternatives(p, policy).items():
        start = model.history(p, policy, opening_cash=cash)
        if name in ("old", "new"):
            control = "matched" if name == "new" else "revenue"
            if start != model.history(p, replace(policy, cash_method=control)):
                raise ArithmeticError("cash experiment changed a reference opening")
        result[name] = dict(
            cash=cash, corporate=sum(cash), construction=sum(cash[2:4]), failure=start.failure,
            pre_invoice_payroll_coverage=sum(cash)/(start.rows[0].wage*start.rows[0].produced),
            active=[sum(s.active) for s in start.states[1:]],
            defaults=[sum(s.defaults) for s in start.states[1:]],
            construction_defaults=[sum(s.defaults[2:4]) for s in start.states[1:]],
            entries=[sum(d.sale.entered) for d in start.details[1:]],
            payroll_shortfall=sum(q.short_production for q in start.rows[1:]))
    return result
