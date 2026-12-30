"""Comparators computed after complete paths. No measurement feeds selection here."""
from statistics import fmean, median

from studies.fit.formation import assets
from studies.fit.growing.development import percent_change as growth
from studies.fit.labour.metrics import DATES
from studies.fit.labour.supply import quarter
from studies.fit.network.replay import changes, YEARS
from studies.fit.transition import capital
from . import model, production


def per_person(path, census):
    results = {}
    for name in ("C", "Y"):
        adjustments = [100*((1+change/100)*census[t-1].total/census[t].total-1)
                       for t, change in zip(DATES, path[name], strict=True)]
        results[name+"_per_person"] = fmean(adjustments)
    return results


def reference(data, path, census, markets):
    results = per_person(path, census)
    results["population_growth"] = growth(census[90].total, census[71].total)
    product = data["productivity"]
    results["business_per_hour"] = fmean(growth(product[quarter(i)], product[quarter(i-4)]) for i in DATES)
    for area in ("canada", "toronto", "vancouver"):
        source = markets["development"]["markets"][area]
        for name in ("nominal_home_price_growth", "real_home_price_growth",
                     "nominal_rent_growth", "real_rent_growth", "starts_trailing_four_quarters_growth"):
            results[f"{area}_{name}"] = 100*source[name]
    return results


def distribution_reference(sources):
    """Keep the income ranks and source years separate in the published comparison."""
    result = {f"low_equity_share_{q[:4]}": row["bottom_three_share_pct"]["real_estate_equity"]
              for q, row in sources["dhea"]["results"].items()}
    sfs = sources["sfs"]["results"]["2016"]["bottom_three_share_pct"]
    spending = sources["shs"]["results"]["2017"]["bottom_three_average"]
    result["low_deposits_share_2016"] = sfs["deposits"]
    result["low_equity_plus_deposits_share_2016"] = sfs["equity_plus_deposits"]
    result["borrower_service_share_2017"] = spending["full_payments_to_after_tax_pct"]
    return result


def investment(run, labour):
    totals = {"I": {}, "extraction": {}, **{"asset_"+k: {} for k in assets.COMPONENTS}}
    for year in YEARS:
        first = 4*(year-1997)
        dates = range(first, first+4)
        workers = fmean(labour[t].workers for t in dates)
        total = sum(run.rows[t].investment for t in dates)
        totals["I"][year] = total/workers
        totals["extraction"][year] = sum(sum(run.states[t].investment[:2]) for t in dates)
        categories = [sum(run.allocations[t][k] for t in dates) for k in range(len(assets.COMPONENTS))]
        if sum(categories) != total:
            raise ArithmeticError("category deliveries do not add to total investment")
        for key, lots in zip(assets.COMPONENTS, categories, strict=True):
            totals["asset_"+key][year] = lots/workers
    return {k: v for name, levels in totals.items() for k, v in changes(levels, name).items()}


def positions(row, detail):
    """Separate residents' directly held equity, deposits and mortgage fund."""
    inv, loan = detail.investors, detail.loan
    domestic, foreign, residual = model.marks(detail.market, inv)
    pooled = detail.market.stock-inv.owned
    collateral = residual*loan.owned//pooled if pooled else 0
    high_housing = residual-collateral+domestic
    high_cash = row.book.high-inv.foreign.cash-detail.education_cash
    outside = foreign+inv.foreign.cash+detail.education_cash
    return ((row.book.low, high_cash), (collateral-loan.liability, high_housing),
            loan.fund_asset, outside)


def wealth(row, detail):
    """Consolidate household housing/deposit wealth, excluding outside claims."""
    deposits, equity, fund, outside = positions(row, detail)
    low = deposits[0]+equity[0]
    high = deposits[1]+equity[1]+fund
    if low+high+outside != row.book.high+row.book.low+detail.market.value:
        raise ArithmeticError("double-counted household wealth")
    return low, high, outside


def survey_shares(row, detail):
    """Match published components, excluding fund units from equity plus deposits."""
    deposits, equity, _, _ = positions(row, detail)
    combined = tuple(a+b for a, b in zip(equity, deposits, strict=True))
    return {key: 100*amounts[0]/sum(amounts) if sum(amounts) else None
            for key, amounts in (("equity", equity), ("deposits", deposits),
                                 ("equity_plus_deposits", combined))}


def disposable(row):
    """Include issuer remittances and the bank distribution after retention."""
    b = row.funding
    distribution = max(0, b.interest-b.repo_interest)-b.retained
    return (row.payroll_low-row.tax_low+b.repo_interest,
            row.payroll_high-row.tax_high+row.dividend+distribution)


def borrower_payments(rows, details, dates, *, income_dates=None):
    income = sum(disposable(rows[t])[0] for t in (dates if income_dates is None else income_dates))
    payments = sum(details[t].rent_paid+details[t].mortgage_flow.interest
                   +details[t].mortgage_flow.principal_paid for t in dates)
    return 100*payments/income if income > 0 else None


def portfolio_stats(detail):
    home = detail.market
    domestic, foreign, _ = model.marks(home, detail.investors)
    values = {}
    for key, value in (("foreign", foreign), ("domestic", domestic)):
        investor = getattr(detail.investors, key)
        total = value+investor.cash
        values[key+"_property_share"] = value*100/total if total else None
        values[key+"_title_share"] = investor.owned*100/home.stock
        values[key+"_money"] = investor.cash
        values[key+"_titles"] = investor.owned
    return values


def regional(details, series):
    out = {}
    cpi = series[90].price/series[71].price
    for i, name in enumerate(("vancouver", "toronto", "rest", "canada")):
        path = [d.market if i == 3 else d.market.regions[i] for d in details]
        foreign = (details[90].investors.foreign.owned if i == 3
                   else details[90].investors.foreign.titles[i])
        values = {"foreign_title_share": 100*foreign/path[90].stock if path[90].stock else None}
        for field, label in (("price", "home_price"), ("rent", "rent")):
            ratio = getattr(path[90], field)/getattr(path[71], field)
            values[f"nominal_{label}_growth"] = 100*(ratio-1)
            values[f"real_{label}_growth"] = 100*(ratio/cpi-1)
            values[f"real_{label}_index"] = (100*getattr(path[90], field)/getattr(path[0], field)
                                              *series[0].price/series[90].price)
        starts = sum(p.pending for p in path[68:72])
        values["starts_trailing_four_quarters_growth"] = (
            100*(sum(p.pending for p in path[87:91])/starts-1) if starts else None)
        values["vacancy"] = 100*(1-path[90].occupied/path[90].stock) if path[90].stock else None
        out.update({name+"_"+key: v for key, v in values.items()})
    return out


def diagnostics(run, case, series, path):
    training = len(run.rows) == 68
    if not training and len(run.rows) != 91:
        raise ValueError("missing account closes")
    dates = range(1, 68) if training else DATES
    end = dates[-1]
    rows, details, people = run.rows, run.details, case.policy.census
    final = details[end]
    out = portfolio_stats(final)
    # The housing and mortgage comparison uses consumption including shelter.
    def spending(t):
        d, q = details[t], rows[t]
        return ((q.purchases+d.imports-d.exports)*q.quote
                + sum(x.occupied*x.rent for x in d.market.regions))

    out["mortgage_coverage"] = median(details[t].loan.principal/spending(t) for t in dates)
    out["housing_coverage"] = median(
        (details[t].market.value-model.marks(details[t].market, details[t].investors)[1])/spending(t)
        for t in dates)
    out["deposit_coverage"] = median(
        (rows[t].book.low+rows[t].book.high-details[t].education_cash-details[t].investors.foreign.cash)
        /spending(t) for t in dates)
    for field in ("originated", "purchased", "cash_out", "interest", "principal_paid", "loss", "foreclosed"):
        out["mortgage_"+field] = sum(getattr(details[t].mortgage_flow, field) for t in dates)
    out["mortgage_principal_end"] = final.loan.principal
    out["mortgage_arrears_end"] = final.loan.arrears
    for field in ("imports", "exports", "capital_imports", "student_orders", "rent_due", "rent_paid",
                  "foreign_rent"):
        out[field] = sum(getattr(details[t], field) for t in dates)
    for group in ("domestic", "foreign"):
        out[group+"_flow"] = sum(getattr(details[t].transaction, group+"_flow") for t in dates)
    out["foreign_funding"] = sum(details[t].capital_imports*rows[t].quote for t in dates)
    out["education_export_share"] = 100*sum(details[t].exports*rows[t].quote for t in dates)/sum(
        spending(t) for t in dates)
    shelter = sum(x.occupied*x.rent for t in dates for x in details[t].market.regions)
    output = sum((rows[t].produced-details[t].setup)*rows[t].quote for t in dates)+shelter
    starts = sum(details[t].market.pending*rows[t].quote for t in dates)
    out["shelter_gdp_share"] = 100*shelter/output
    out["residential_investment_gdp_share"] = 100*starts/output
    out["closures"] = sum(sum(run.states[t].defaults) for t in dates)
    out["new_completed_lots"] = sum(details[t-1].market.pending for t in dates)
    out["pending_lots"] = final.market.pending
    out["shortage_lots"] = sum(r.shortage for r in final.market.regions)
    out["clearance_loss"] = sum(sum(map(sum, run.states[t].trade_losses)) for t in dates)
    for field in ("cash", "receivables"):
        ratios = []
        for t in dates:
            state, row = run.states[t], rows[t]
            value = row.book.firm if field == "cash" else sum(map(sum, state.claims))
            revenue = row.quote*sum(a-s[i] for i, (a, s) in enumerate(zip(state.sales, state.shipments)))
            if revenue:
                ratios.append(value/revenue)
        out[field+"_sales"] = fmean(ratios) if len(ratios) == len(dates) else None
    # The lower group pays rent and mortgage interest. Scheduled principal
    # builds equity. A second measure also removes that cash commitment.
    low, high, outside = wealth(rows[end], final)
    out["low_wealth_share"] = 100*low/(low+high) if low+high else None
    out.update(low_net_wealth=low, high_net_wealth=high, outside_wealth=outside)
    out["rent_shortfall"] = out["rent_due"]-out["rent_paid"]
    trades = [n for t in dates for n in details[t].transaction.foreign_lots]
    out["foreign_gross_buys"] = sum(max(0, n) for n in trades)
    out["foreign_gross_sales"] = sum(max(0, -n) for n in trades)
    out["foreign_net_buys"] = sum(trades)
    out["foreign_change_titles"] = final.investors.foreign.owned-details[dates[0]-1].investors.foreign.owned
    shares = [portfolio_stats(details[t])["foreign_property_share"] for t in dates]
    out["foreign_mean_property_share"] = fmean(shares) if None not in shares else None
    out["borrower_service_share"] = borrower_payments(rows, details, dates)

    if training:
        return out
    for year in range(2014, 2019):
        t = 4*(year-1997)+3
        shares = survey_shares(rows[t], details[t])
        out[f"low_equity_share_{year}"] = shares["equity"]
        if year == 2016:
            out["low_deposits_share_2016"] = shares["deposits"]
            out["low_equity_plus_deposits_share_2016"] = shares["equity_plus_deposits"]
    # 2017 SHS reports prior-calendar-year income and income taxes.
    out["borrower_service_share_2017"] = borrower_payments(
        rows, details, range(80, 84), income_dates=range(76, 80))
    out.update(per_person(path, people))
    out.update(regional(details, series))
    out["money_purchasing_power_growth"] = 100*(series[71].price/series[90].price-1)
    out["population_growth"] = growth(people[90].total, people[71].total)

    def per_hour(t, utilized):
        hours = case.labour[t].hours
        if utilized:
            hours *= rows[t].produced/rows[t].potential
        return series[t].business/hours

    for actual, name in ((True, "business_per_hour"), (False, "business_per_normal_hour")):
        out[name] = fmean(growth(per_hour(t, actual), per_hour(t-4, actual)) for t in dates)

    for group in ("low", "high"):
        for principal in (False, True):
            values = {}
            for t in range(71, 91):
                q, d = rows[t], details[t]
                paid = d.rent_paid+d.mortgage_flow.interest
                if principal:
                    paid += d.mortgage_flow.principal_paid
                income_low, income_high = disposable(q)
                net = income_low-paid if group == "low" else income_high+paid-d.foreign_rent
                values[t] = net/series[t].price/people[t].total
            label = "after_service" if principal else "after_housing"
            out[f"{group}_{label}_growth"] = (growth(values[90], values[71])
                                             if min(values[90], values[71]) > 0 else None)
            out[f"{group}_{label}_nonpositive"] = sum(values[t] <= 0 for t in dates)
    for k, name in enumerate(("public", "nonprofit")):
        def services(t):
            return production.institutional_services(details[t].stocks)[k]/people[t].total
        out[name+"_capacity_per_person"] = growth(services(90), services(71)) if services(71)>0 and services(90)>0 else None
    start, finish = (sum(capital.productive_by_buyer(details[t].stocks))/case.labour[t].workers
                     for t in (71, 90))
    out["business_stock_per_worker"] = growth(finish, start) if start and finish else None
    return out
