"""Fiat only. Split issuers, funded CAD allocation and asset-specific approvals."""
from dataclasses import dataclass, replace
from functools import partial

from studies.fit.public import model as public, volume
from studies.fit.growing.credit import FundingError
from . import budgets, external, issuers, programs, projects


@dataclass(frozen=True, slots=True)
class Design(public.Design):
    basis: budgets.Basis | None = None
    response: programs.EIResponse | None = None
    deterioration: tuple = ()
    ei_response: bool = True
    tax_response: bool = True
    ei_mode: str = "labour"
    inherited: bool = True
    rollover_bps: int = 10000
    portfolio_mode: str = "stock"
    direct_oil: bool = True
    neutral_bank_oil: bool = False
    independent_admission: bool = True
    protect_residential: bool = False


@dataclass(frozen=True, slots=True)
class Detail(public.Detail):
    treasury: issuers.State = issuers.State()
    auction: issuers.Settlement | None = None
    foreign: external.State | None = None
    opening_gdp: int = 0
    allocation: budgets.Allocation | None = None
    paid: tuple = ()
    portfolio: external.Plan | None = None


opening = public.opening


def transfer(row, state, detail, policy):
    return fund_opening(*public.transfer(row, state, detail, policy), policy)


def fund_opening(row, state, item, policy, *, opening_input_lots=0):
    """Issue inherited bonds after separating market output from public services."""
    gdp = volume.measure((row,), (item,))[0].nominal.output
    if opening_input_lots:
        gdp -= opening_input_lots * item.trade.import_quote
        if opening_input_lots < 0 or gdp <= 0:
            raise ValueError("invalid opening imported input cost")
    treasury = budgets.opening(policy.basis, gdp, policy.inherited)
    # Attribute part of the already outstanding reserve stock to opening assets.
    if treasury.reserve_counterpart > row.book.reserves:
        raise FundingError("opening central claims exceed inherited reserves")
    foreign = external.opening(item.trade.state.cash,
                               investor_bps=1000 if policy.portfolio_mode in ("stock", "portfolio") else 0)
    return row, state, Detail(**dict(public.items(item), treasury=treasury),
                              foreign=foreign, opening_gdp=gdp)


class Operations(public.Operations):
    def investment(self, *args):
        old, d, p = args[0], self.before, self.policy
        signals = projects.housing_signals(d.market, self.start.market, old.annual_rate+.015,
                                           previous_market=d.previous_market)
        decisions, orders, cuts, self.plans = projects.plan(
            *args, stocks=d.stocks, depreciation=self.depreciation, intent=self.intent,
            housing_factor=d.market.factor, prior_plans=d.plans, opening_stocks=self.start.stocks,
            housing=signals, residential_market=p.residential_market, direct_oil=p.direct_oil and p.oil_sensitive,
            independent_admission=p.independent_admission, protect_residential=p.protect_residential)
        return decisions, orders, cuts

    def execute_projects(self, decisions, actual, prior):
        return projects.executions(actual, self.plans)

    def installations(self, state, policy, intent):
        return projects.installations(state.investment, self.plans)

    def government(self, old, price, wage, pay, available, liquid, rate, expected):
        p, t, d = self.policy, self.t, self.before
        staff = p.staff[t]
        pop = p.census[t-1].total/p.census[max(0, t-2)].total
        plan = programs.plan(
            d.services.state, total_labour_hours=staff.market_hours+staff.public_hours,
            market_labour_hours=staff.market_hours, market_labour_jobs=staff.market_jobs,
            total_labour_jobs=staff.market_jobs+staff.public_jobs, population_bps=round(10000*(pop-1)),
            activity_bps=round(10000*(old.produced/old.potential-1)), price=price, wage=wage,
            business_payroll=pay, nonlabour_income_ticks=min(old.dividend, liquid),
            available_goods_lots=available, response=p.response, ei_deterioration_bps=p.deterioration[t-1],
            ei_response=p.stabilizers and p.ei_response, tax_response=p.stabilizers and p.tax_response,
            ei_mode=p.ei_mode)
        levy = sum(d.orders)*old.quote*p.broad_levy//10000
        levy = max(0, min(pay//5, levy-d.treasury.cash//4))
        a = self.allocation = budgets.allocate(plan, p.basis, d.opening_gdp, levy)
        plan = replace(plan, business_tax_ticks=plan.business_tax_ticks+levy)
        federal, _ = issuers.coupons(rate, expected)
        self.portfolio = external.prepare(
            d.foreign, rate=federal, outside_rate=.02, mode=p.portfolio_mode,
            expected_fx_change=.25*(p.border.fx/d.trade.state.fx-1))
        cap_date = getattr(p, "primary_as_of", t)
        if type(cap_date) is not int or not 0 <= cap_date <= t:
            raise ValueError("primary purchase limit uses information beyond its decision")
        issue = self.auction = issuers.settle(
            d.treasury, federal_revenue=a.federal.tax_ticks, provincial_revenue=a.provincial.tax_ticks,
            federal_requested=a.federal.spending_ticks, provincial_requested=a.provincial.spending_ticks,
            grant=a.grant, domestic_cash=liquid-plan.nonlabour_tax_ticks if p.borrowing else 0,
            foreign_bid=self.portfolio.bid,
            rate=rate, inflation=expected, year=1997+cap_date//4, quarter=1+cap_date%4,
            primary=p.primary and p.borrowing, foreign_bids=p.foreign_bids and p.borrowing,
            rollover_bps=p.rollover_bps if p.borrowing else 0)
        self.services, self.treasury, self.paid = budgets.close(plan, a, issue, joint=p.joint_appropriation)
        if (self.treasury.cash-d.treasury.cash+issue.domestic_delta+issue.foreign_delta
                + self.services.spending_ticks-plan.tax_ticks != issue.reserve_delta
                or self.treasury.reserve_counterpart-d.treasury.reserve_counterpart != issue.reserve_delta):
            raise ArithmeticError("public budgets and reserves disagree")
        return plan

    def prior_import_receipts(self, detail):
        return sum(detail.trade.import_cost)

    def external_funds(self, d, issue):
        self.after_auction = external.settle(
            self.portfolio.state, issued=issue.issued_foreign, bid=self.portfolio.bid,
            debt_service=issue.interest_foreign+issue.matured_foreign, mode=self.policy.portfolio_mode)
        if self.policy.portfolio_mode == "stock":
            self.after_auction = external.replenish(self.after_auction, self.prior_import_receipts(d))
        if self.after_auction.cash != d.trade.state.cash+issue.foreign_delta:
            raise ArithmeticError("unfunded foreign allotment")
        return external.trade_controls(self.after_auction, mode=self.policy.portfolio_mode)

    def trade_close(self, offer, filled):
        trade = super().trade_close(offer, filled)
        self.foreign = external.settle(self.after_auction, imports=sum(trade.import_cost),
                                       exports=trade.export_receipts, mode=self.policy.portfolio_mode)
        if self.foreign.cash != trade.state.cash+self.after_auction.investor:
            raise ArithmeticError("foreign investor deposit lost at trade settlement")
        return replace(trade, state=replace(trade.state, cash=self.foreign.cash))

    def close(self, row, state, sale, policy, intent):
        item = super().close(row, state, sale, policy, intent)
        return Detail(**public.items(item), foreign=self.foreign, opening_gdp=self.start.opening_gdp,
                      allocation=self.allocation, paid=self.paid, portfolio=self.portfolio)


step = partial(public.step, operations_type=Operations)


def run(shocks, p, labour, policy, oil):
    from . import model
    if policy.cash_buffer_bps:
        raise ValueError("choose portfolio_mode instead of a separate cash buffer")
    if len(policy.deterioration) != len(shocks):
        raise ValueError("inconsistent EI calendar")
    return public.run(shocks, p, labour, policy, oil, extension=model, split_opening=transfer)
