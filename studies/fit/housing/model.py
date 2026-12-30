"""Household, education and title settlement on the shared quarterly ledger."""
from __future__ import annotations
from dataclasses import dataclass, fields, replace
from math import prod

from studies.fit.adaptive.model import I
from studies.fit.continuity import model as base
from studies.fit.formation import assets, projects, savings
from studies.fit.formation.model import _inflation, _recent
from studies.fit.growing.model import FundingError
from studies.fit.transition import capital, entry, household, model as prior
from . import market, mortgage, portfolio, production


@dataclass(frozen=True, slots=True)
class Design(prior.Design):
    census: tuple = ()
    vacancy: tuple = ()
    land_ratio: float = 0.
    education_scale: float = 0.
    mode: str = "responsive"
    global_money: bool = False
    split_capital: bool = True
    pooled_capacity: bool = False
    smooth_income: bool = True
    payroll_buffer: bool = True
    refinance: bool = True
    originate: bool = True
    population: bool = True
    students: bool = True
    geography: bool = True
    external_share: float = .0025
    adjustment_quarters: int = 1

    def __post_init__(self):
        super(Design, self).__post_init__()
        if not (self.run_in and self.mortgage and self.restricted):
            raise ValueError('housing needs the common history, legacy mortgage, term accounts')
        if not 0 <= self.external_share <= 1:
            raise ValueError('invalid foreign share of resident purchases')


@dataclass(frozen=True, slots=True)
class Detail(prior.Detail):
    market: market.Market | None = None
    loan: mortgage.Loan | None = None
    investors: portfolio.Portfolio | None = None
    transaction: portfolio.Trade | None = None
    mortgage_flow: mortgage.Settlement | None = None
    education_cash: int = 0
    exports: int = 0
    imports: int = 0
    student_orders: int = 0
    rent_due: int = 0
    rent_paid: int = 0
    foreign_rent: int = 0
    capital_imports: int = 0
    plans: tuple = ()
    growth: tuple = ()

    @property
    def protected(self):
        return self.investors.cash + self.education_cash


def _items(detail):
    return {f.name: getattr(detail, f.name) for f in fields(prior.Detail)}


def opening(row, state, detail, policy):
    # Reuse all inherited deposits, physical units and debts. The loan pool
    # owns a claim, never a second house. Land is a distinct fixed endowment.
    if not policy.asset_demand:
        raise ValueError('asset plans needed after the policy split')
    units = sum(x[0] for x in detail.stocks)
    housing = market.opening(units, round(row.quote*(1+policy.land_ratio)),
                             vacancy=policy.vacancy, land_ratio=policy.land_ratio)
    liquid = row.book.high - state.high_savings.locked
    funds = portfolio.opening(liquid//8, liquid//8)
    loan = mortgage.opening(units//2, detail.balance.principal)
    if detail.balance.interest_arrears or detail.balance.principal_arrears:
        raise FundingError("opening mortgage in arrears")
    return Detail(**(_items(detail) | dict(balance=detail.balance.remark(housing.value))),
                  market=housing, loan=loan, investors=funds, education_cash=liquid//50)


def needs(census, t, *, students=True, population=True, geography=True):
    """Use the previous opening population and only already completed flows."""
    if not population:
        return (1., 1., 1.)
    first, last = census[0], census[t-1]
    # Existing population already contains migrants. Redistribute marginal
    # arrivals toward the two metros. Never add a second worker or student.
    arrivals = sum(x.immigrants + x.temporary_change for x in census[:t-1])
    concentration = (.12, .30, .58) if geography else (.07, .17, .76)
    adjustment = (last.students-first.students) if students else 0
    return tuple((last.total + arrivals*(share/base-1) - .35*adjustment*share/base) / first.total
                 for share, base in zip(concentration, (.07, .17, .76), strict=True))


def marks(homes, investors):
    """Assign each marked tick once. Remaining households have pooled title."""
    def valuation(account):
        return sum(r.value*n//r.stock for r, n in zip(homes.regions, account.titles) if r.stock)
    domestic, foreign = valuation(investors.domestic), valuation(investors.foreign)
    return domestic, foreign, homes.value-domestic-foreign


def _stocks(homes):
    return tuple(r.stock for r in homes.regions)


class Operations(prior.Operations):
    def __init__(self, old, state, detail, policy, t, projection, opening):
        super().__init__(old, state, detail, policy, t, projection)
        self.policy, self.t, self.start = policy, t, opening
        self.plans = ()
        self.intent = None

    def capacities(self, pooled, state, sales, scale):
        if not self.policy.split_capital:
            return pooled
        if self.policy.pooled_capacity:
            return tuple(s*scale*(sum(x)/sum(y))**.25 if live else 0.
                         for s, x, y, live in zip(sales, self.before.stocks, self.start.stocks,
                                                  state.active, strict=True))
        return production.capacities(self.before.stocks, self.start.stocks, state.active, sales, scale)

    def security(self, state):
        if self.policy.split_capital:
            return replace(state, capital=production.collateral(self.before.stocks))
        return state

    def working_capital(self, legacy, credit, *, payroll_plan, unit_pay):
        if not self.policy.payroll_buffer:
            return legacy
        # A reserve target affects distributions, never creates operating cash.
        return tuple(max(due, round(lots*unit_pay*float(self.policy.cash_data.sectors[i//2].cash_to_payroll)))
                     for i, (due, lots) in enumerate(zip(credit.next_service, payroll_plan, strict=True)))

    def investment(self, *args):
        if not self.policy.split_capital:
            return projects._investment(*args, asset_demand=self.intent.multipliers, wear_by_buyer=self.wear)
        decisions, orders, cuts, self.plans = production.plan(
            *args, stocks=self.before.stocks, depreciation=self.depreciation,
            intent=self.intent, housing_factor=self.before.market.factor,
            prior_plans=self.before.plans, opening_stocks=self.start.stocks)
        return decisions, orders, cuts

    def installations(self, state, policy, intent):
        if not self.plans:
            return super().installations(state, policy, intent)
        return production.installations(state.investment, self.plans)

    def spending_factor(self, factor):
        self.growth = self.before.growth[-3:] + (factor,)
        return prod(self.growth)**(1/len(self.growth)) if self.policy.smooth_income else factor

    def settle(self, poor, rich, income, rate, expected, price):
        d, p = self.before, self.policy
        homes, inv = d.market, d.investors
        self.rate = rate
        available = rich.liquid-d.protected
        if available < 0:
            raise ArithmeticError("restricted investor account used before settlement")
        # Owner occupancy and rental need belong to a pooled tenure group.
        rented = max(0, (3*homes.occupied)//5 - d.loan.owned)
        self.due = rented*homes.rent
        self.rent = min(self.due, poor.liquid)
        rents = tuple(r.rent for r in homes.regions)
        entitlement = sum((a+b)*r for a, b, r in zip(inv.domestic.titles, inv.foreign.titles, rents))
        investor_rent = min(entitlement, self.rent*inv.owned//max(1, homes.stock-d.loan.owned))
        owners = portfolio.receive_rent(inv, rents, investor_rent)
        self.investor_rent = investor_rent
        self.foreign_rent = owners.foreign.cash - inv.foreign.cash
        # A fixed conversion fraction of renter demand seeks ownership.
        demand = rented//12 if self.t % 4 == 0 else 0
        other = homes.stock-inv.owned
        collateral = marks(homes, inv)[2]//other if other else homes.price
        self.loan = mortgage.step(
            d.loan, price=collateral, available=homes.stock-d.loan.owned-inv.owned,
            liquid_low=poor.liquid-self.rent, liquid_high=available+self.rent-investor_rent,
            income=max(0, income-self.rent), rate=max(0., rate+.015), rule=p.account_rule,
            demand=demand, purchase_budget=max(0, income-self.rent)//8,
            refinance=p.refinance, originate=p.originate)
        payment = self.rent+self.loan.payment
        self.trade = portfolio.step(
            owners, prices=tuple(r.price for r in homes.regions), rents=rents,
            stocks=_stocks(homes), available=self.loan.available-self.loan.foreclosed,
            liquid=available+payment-investor_rent, expected=expected,
            foreign_expected=expected if p.global_money else .02, rate=rate, mode=p.mode,
            adjustment_quarters=p.adjustment_quarters)
        # Deduct interest and actual rent from current disposable income.
        # All other title and loan flows affect cash only.
        return payment, self.loan.payment-self.loan.interest

    def domestic(self, liquid, last):
        spendable = liquid-self.trade.portfolio.cash-self.before.education_cash
        if spendable < 0:
            raise ArithmeticError("unfunded household title transaction")
        return spendable, last-self.before.exports+self.before.imports

    def education(self, high, price):
        p = self.policy
        data = p.census[self.t-1]
        # A nominal tuition proxy becomes real services at a common reference
        # inflation rate. No Canadian-dollar quote is imposed on fixed money.
        self.orders = (round(p.education_scale*data.students*data.tuition/1.02**((self.t-1)/4))
                       if p.students else 0)
        # The outside sector sells imports out of residents' existing budget.
        # Receipts finance the next tuition payment, with an opening float.
        education_imports = min(high, self.before.student_orders)
        self.capital_imports = round((high-education_imports)*p.external_share)
        self.imports = education_imports+self.capital_imports
        self.request = min(self.orders, self.before.education_cash//price)
        self.combined = high-self.imports+self.request
        return self.combined

    def deliver(self, filled, price):
        self.exports = self.request*filled//max(1, self.combined)
        self.cash = self.before.education_cash+(self.imports-self.capital_imports-self.exports)*price
        owners = self.trade.portfolio
        self.owners = replace(owners, foreign=replace(
            owners.foreign, cash=owners.foreign.cash+self.capital_imports*price))
        if self.cash < 0 or not 0 <= self.exports <= min(self.request, filled):
            raise ArithmeticError("unfunded education trade")
        return self.before.protected, self.owners.cash+self.cash

    def external_receipts(self, quote):
        return (self.imports-self.exports)*quote

    def close(self, row, state, sale, policy, intent):
        result = super().close(row, state, sale, policy, intent)
        homes = market.step(
            self.before.market, installed=sum(x[0] for x in result.installed),
            worn=sum(x[0] for x in result.wear), quote=round(row.quote*(1+policy.land_ratio)),
            rate=self.rate, bids=self.trade.bids,
            households=needs(policy.census, self.t, population=policy.population,
                             students=policy.students, geography=policy.geography))
        # Title is a pro rata interest in the stock. Net retirement reduces
        # the associated title, while new completed stock goes to developers.
        owners = portfolio.attrition(self.owners, _stocks(homes))
        loan = self.loan.loan
        if homes.stock < self.before.market.stock:
            units = loan.owned*homes.stock//self.before.market.stock
            owned = min(units, homes.stock-owners.owned)
            if (not owned and loan.liability) or not homes.stock:
                raise FundingError('residential stock exhausted')
            loan = replace(loan, owned=owned)
        opening_external = self.before.investors.foreign.cash+self.before.education_cash
        net_exports = -self.external_receipts(row.quote)
        if (owners.foreign.cash+self.cash != opening_external-net_exports+self.foreign_rent
                - self.trade.foreign_flow):
            raise ArithmeticError("outside cash does not match trade, rents and title payments")
        balance = household.Balance(homes.value, loan.principal, loan.principal_arrears, loan.interest_arrears)
        if (homes.stock+homes.pending != sum(x[0] for x in result.stocks)
                or loan.owned+owners.owned > homes.stock
                or balance.liability != loan.fund_asset
                or owners.cash+self.cash+state.high_savings.locked > row.book.high):
            raise ArithmeticError("title, physical stock or cash protection failed")
        return Detail(**(_items(result) | dict(balance=balance)), market=homes, loan=loan, investors=owners,
                      mortgage_flow=self.loan, transaction=self.trade, education_cash=self.cash,
                      exports=self.exports, imports=self.imports, student_orders=self.orders, plans=self.plans,
                      rent_due=self.due, rent_paid=self.rent, growth=self.growth,
                      foreign_rent=self.foreign_rent, capital_imports=self.capital_imports)


def step(arm, p, shock, rows, states, detail, previous, current, policy, signal, *, t, projection, opening):
    old, state = rows[-1], states[-1]
    ops = Operations(old, state, detail, policy, t, projection, opening)
    start, operators, sale = entry.opening(
        old, state, states[0], detail.age, detail.losses, enabled=policy.entry,
        months=policy.buffer_months, protected=detail.protected, plant=ops.security(state).capital,
        purchases=old.high-detail.exports+detail.imports)
    ops.intent = assets.plan(policy.demand_model, old, rows[-2], len(I))
    row, updated = base._step(
        arm, p, shock, start, operators, states[0], previous, current, policy, signal,
        _inflation(rows, p.expectation_anchor), _recent(states, policy),
        investment=ops.investment, operations=ops, sectors=ops, term=savings)
    return row, updated, ops.close(row, updated, sale, policy, ops.intent)
