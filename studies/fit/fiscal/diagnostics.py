"""Ex-post measures only. Stocks use four times each quarter's nominal output."""
from statistics import fmean

from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from . import projects, sources


def historical(paths, gov):
    data = sources.load_inputs(paths[-1]/"government", split="retrospective")
    dates = tuple(quarter(i).replace("Q", "-Q") for i in metrics.DATES)
    y = gov["gdp_nominal"]
    gdp = sum(y[t] for t in dates)

    def share(name):
        return float(100*sum(data[name][t] for t in dates)/gdp)

    out = {"grant_gdp_share": share("federal_provincial_grants_paid"),
           "ei_gdp_share": float(100*sum(gov["government_ei"][t] for t in dates)/gdp)}
    for level in ("federal", "provincial"):
        out[level+"_debt_gdp_share"] = fmean(
            float(100*data[level+"_bonds_book"][t]/(4*y[t])) for t in dates)
        out[level+"_capital_gdp_share"] = share(level+"_fixed_capital")
        out[level+"_operations_gdp_share"] = share(level+"_final_expenditure")
        out[level+"_all_interest_gdp_share"] = share(level+"_interest")
        out[level+"_own_revenue_gdp_share"] = share(level+"_revenue") - (
            out["grant_gdp_share"] if level == "provincial" else 0.)
    out["debt_gdp_share"] = out["federal_debt_gdp_share"]+out["provincial_debt_gdp_share"]
    return out


def sample(run, series, policy, *, development):
    dates = metrics.DATES if development else range(1, 68)
    details = [run.details[t] for t in dates]
    gdp = sum(series[t].nominal.output for t in dates)

    def share(getter):
        return 100*sum(getter(d) for d in details)/gdp

    out = dict(grant_gdp_share=share(lambda d: d.auction.grant),
               ei_gdp_share=share(lambda d: d.services.state.transfers.ei_ticks),
               ei_requested_gdp_share=share(lambda d: d.allocation.federal.transfers.ei_ticks),
               payroll_tax_gdp_share=share(lambda d: d.allocation.federal.business_tax_ticks
                                           + d.allocation.provincial.business_tax_ticks-d.allocation.levy),
               levy_gdp_share=share(lambda d: d.allocation.levy),
               unpaid_transfers_gdp_share=share(lambda d: d.services.unpaid_transfer_ticks),
               foreign_net_issue_gdp_share=share(lambda d: d.auction.issued_foreign-d.auction.matured_foreign),
               foreign_investor_cash_gdp_share=share(lambda d: d.foreign.investor)/4,
               foreign_bid_quarters=sum(d.portfolio.bid > 0 and policy.foreign_bids for d in details),
               foreign_net_buyer_quarters=sum(d.auction.issued_foreign > d.auction.matured_foreign
                                               for d in details),
               inventory_contribution_mean=fmean(100*series[t].contribution.inventory for t in dates))
    for i, level in enumerate(("federal", "provincial")):
        out[level+"_debt_gdp_share"] = fmean(
            100*getattr(run.details[t].treasury, level).principal/(4*series[t].nominal.output)
            for t in dates)
        out[level+"_capital_gdp_share"] = share(lambda d: d.paid[i].capital_lots*d.services.price)
        out[level+"_operations_gdp_share"] = share(lambda d: d.paid[i].consumption_ticks)
        out[level+"_interest_gdp_share"] = share(lambda d: getattr(d.auction, level).interest)
        out[level+"_own_revenue_gdp_share"] = share(lambda d: getattr(d.allocation, level).tax_ticks
                                                     + d.paid[i].payroll_tax_ticks)
        out[level+"_unfunded_gdp_share"] = share(lambda d: getattr(d.auction, level).unfunded)
        out[level+"_no_capital_quarters"] = sum(d.paid[i].capital_lots == 0 for d in details)
        out[level+"_deferred_end"] = sum(s.deferred_capital_lots for s in details[-1].paid[i].sectors)
    if development:
        # Include the base year. Screened requests differ from funding and delivery.
        for year in (2014, 2016):
            window = range((year-1997)*4, (year-1996)*4)
            flows = [x for t in window for x in projects.trace(run.states[t].investment, run.details[t].plans)]
            for name, indices in (("housing", (0,)), ("business", projects.BUSINESS)):
                for key in ("requested", "approved", "achieved"):
                    out[f"{name}_{key}_{year}"] = sum(getattr(x, key)[i] for x in flows for i in indices)
            for key in ("denied", "unfilled"):
                out[f"all_private_{key}_{year}"] = sum(sum(getattr(run.states[t], key)) for t in window)
            out[f"inventory_change_{year}"] = run.rows[window[-1]].inventory-run.rows[window[0]-1].inventory
            out[f"government_delivered_{year}"] = sum(run.details[t].services.capital_lots for t in window)
    return out
