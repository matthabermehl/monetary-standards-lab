"""Scalar public-account diagnostics; measurements never feed model decisions."""
from math import isfinite
from statistics import fmean


def _dates(run, series, policy, development):
    dates = range(72, 91) if development else range(1, 68)
    if min(len(run.rows), len(run.details), len(series), len(policy.staff)) <= dates[-1]:
        raise ValueError("incomplete public statistics calendar")
    if getattr(run, "failure", None):
        raise ValueError("cannot summarize a failed public run")
    return dates


def _ratio(numerator, denominator):
    if denominator == 0 and numerator == 0:
        return 0.
    if denominator <= 0:
        raise ValueError("nonpositive public statistics denominator")
    value = float(100 * numerator / denominator)
    if not isfinite(value):
        raise ValueError("nonfinite public statistic")
    return value


def _hours(run, policy, t):
    row = run.rows[t]
    if row.potential <= 0:
        raise ValueError("nonpositive business potential")
    return policy.staff[t].market_hours * row.produced / row.potential


def labour(run, series, policy, *, development=False):
    """Mean YoY business output/hour and all-employee real hourly wage proxy."""
    dates = _dates(run, series, policy, development)
    dates = dates if development else range(4, 68)

    def productivity(t):
        hours = _hours(run, policy, t)
        if hours <= 0 or series[t].business <= 0:
            raise ValueError("nonpositive realized business hours or output")
        return series[t].business / hours

    def wage(t):
        public = run.details[t].services
        hours = _hours(run, policy, t)
        denominator = hours + public.hours
        if denominator <= 0 or series[t].price <= 0:
            raise ValueError("nonpositive hourly wage denominator or consumption deflator")
        # Government wages exclude supplementary benefits, matching employee wages.
        return (run.rows[t].wage * hours + public.wage_ticks) / denominator / series[t].price

    return {name: float(fmean(_ratio(level(t), level(t-4))-100 for t in dates))
            for name, level in (("productivity_mean", productivity), ("real_wage_mean", wage))}


def sample(run, series, policy, *, development=False):
    """Return named float scalars over the training or development window."""
    dates = _dates(run, series, policy, development)
    rows, details = run.rows, run.details
    out = labour(run, series, policy, development=development)

    def mean(name, getter):
        out[name] = float(fmean(getter(t) for t in dates))

    def total(name, getter):
        out[name] = float(sum(getter(t) for t in dates))

    gdp = sum(series[t].nominal.output for t in dates)
    def share(name, getter):
        out[name] = _ratio(sum(getter(t) for t in dates), gdp)

    mean("public_hours", lambda t: details[t].services.hours)
    mean("public_jobs", lambda t: details[t].services.employment)
    mean("public_hours_share", lambda t: _ratio(details[t].services.hours,
         details[t].services.hours + _hours(run, policy, t)))
    mean("public_jobs_share", lambda t: _ratio(details[t].services.employment,
         details[t].services.employment + policy.staff[t].market_jobs * rows[t].produced / rows[t].potential))
    for name, getter in (
        ("government_consumption", lambda t: details[t].services.consumption_ticks),
        ("government_investment", lambda t: details[t].services.capital_lots * rows[t].quote),
        ("government_compensation", lambda t: details[t].services.compensation_ticks),
        ("government_procurement", lambda t: details[t].services.procurement_lots * rows[t].quote),
        ("government_depreciation", lambda t: details[t].services.depreciation_ticks),
        ("government_revenue", lambda t: details[t].auction.revenue),
        ("remittance", lambda t: details[t].auction.remittance),
        ("public_withholding", lambda t: details[t].services.payroll_tax_ticks),
        ("new_capital_plans", lambda t: sum(s.capital_requested_lots for s in details[t].services.sectors)
         * rows[t].quote),
        ("government_spending", lambda t: details[t].services.spending_ticks),
        ("transfers", lambda t: details[t].services.transfer_ticks),
        ("debt_interest", lambda t: details[t].auction.interest),
        ("gross_issuance", lambda t: details[t].auction.issued),
        ("unfunded", lambda t: details[t].auction.unfunded),
    ):
        share(name + "_gdp_share", getter)
        total(name + "_ticks", getter)
    out["gross_receipts_gdp_share"] = (out["government_revenue_gdp_share"]
        + out["public_withholding_gdp_share"] + out["remittance_gdp_share"])
    out["government_balance_gdp_share"] = (out["government_revenue_gdp_share"] + out["remittance_gdp_share"]
        - out["government_spending_gdp_share"] - out["debt_interest_gdp_share"])
    for holder in ("domestic", "foreign", "central"):
        total("issued_" + holder + "_ticks", lambda t, h=holder: getattr(details[t].auction, "issued_" + h))
        total("matured_" + holder + "_ticks", lambda t, h=holder: getattr(details[t].auction, "matured_" + h))
        mean("debt_" + holder + "_share", lambda t, h=holder: _ratio(
            sum(b.principal for b in details[t].treasury.bonds if b.holder == h), details[t].treasury.principal))
    mean("debt_gdp_share", lambda t: _ratio(details[t].treasury.principal, 4 * series[t].nominal.output))
    out["debt_end_ticks"] = float(details[dates[-1]].treasury.principal)
    out["treasury_cash_end_ticks"] = float(details[dates[-1]].treasury.cash)
    for name in ("ei", "pension", "child"):
        total(name + "_transfer_ticks", lambda t, n=name: getattr(details[t].services.state.transfers, n+"_ticks"))
    total("unpaid_transfer_ticks", lambda t: details[t].services.unpaid_transfer_ticks)
    for field in ("capital_requested_lots", "capital_due_lots", "deferred_capital_lots"):
        getter = lambda t, f=field: sum(getattr(s, f) for s in details[t].services.sectors)
        if field == "deferred_capital_lots":
            mean(field + "_mean", getter)
            out[field + "_end"] = float(getter(dates[-1]))
        else:
            total(field, getter)
    out["public_capital_stock_end_lots"] = float(details[dates[-1]].services.capital_stock_lots)
    for k, name in enumerate(("energy", "nonenergy", "education")):
        total(name + "_exports_lots", lambda t, i=k: details[t].trade.exports[i])
        share(name + "_exports_gdp_share", lambda t, i=k: details[t].trade.exports[i] * rows[t].quote)
    share("exports_gdp_share", lambda t: details[t].trade.export_receipts)
    share("imports_gdp_share", lambda t: sum(details[t].trade.import_cost))
    out["net_exports_gdp_share"] = out["exports_gdp_share"] - out["imports_gdp_share"]
    mean("exchange_rate", lambda t: details[t].trade.state.fx)
    out["foreign_cash_end_ticks"] = float(details[dates[-1]].trade.state.cash)
    for field in series[dates[0]].contribution._fields:
        mean(field + "_contribution_mean", lambda t, f=field: 100 * getattr(series[t].contribution, f))
    for name in ("government", "public_value_added", "investment", "business", "output"):
        mean(name + "_contribution_mean", lambda t, n=name: 100 * getattr(series[t].contribution, n))
    if any(not isfinite(value) for value in out.values()):
        raise ValueError("nonfinite public statistic")
    return out
