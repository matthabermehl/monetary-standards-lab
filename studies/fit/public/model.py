"""Fiat-only extension. External, treasury and title deposits are segregated within high."""
from __future__ import annotations
from dataclasses import dataclass, fields, replace

from studies.fit.adaptive.model import I
from studies.fit.continuity import model as base, savings
from studies.fit.formation import assets, savings as renewal
from studies.fit.formation.model import _recent
from studies.fit.growing.credit import FundingError
from studies.fit.housing import model as housing
from studies.fit.network.allocation import split
from studies.fit.transition import capital, entry, model as engine
from . import bonds, projects, services, trade, volume


@dataclass(frozen=True, slots=True)
class Staff:
    market_hours: int
    public_hours: int
    market_jobs: int
    public_jobs: int


@dataclass(frozen=True, slots=True)
class Design(housing.Design):
    staff: tuple = ()
    border: trade.Basis | None = None
    signals: tuple = ()
    wage_response: float = 1.
    broad_levy: int = 1300
    pass_through: float = .25
    cash_buffer_bps: int = 0
    joint_appropriation: bool = False
    primary: bool = True
    borrowing: bool = True
    foreign_bids: bool = True
    stabilizers: bool = True
    fixed_fx: bool = False
    fixed_commodity: bool = False
    residential_market: bool = True
    oil_sensitive: bool = True
    rules: services.Rules = services.DEFAULT_RULES


def items(record):
    return {f.name: getattr(record, f.name) for f in fields(record)}


def design(previous, staff, border, signals):
    if len(staff) != len(signals)+1 or len(staff) != len(previous.census):
        raise ValueError("inconsistent fiscal calendar")
    return Design(**items(previous), staff=staff, border=border, signals=signals)


@dataclass(frozen=True, slots=True)
class Posting:
    low: int
    high: int
    reserves: int


@dataclass(frozen=True, slots=True)
class Demand:
    public: int
    tax_low: int
    tax_high: int
    payment: int
    delivered: tuple
    requests: tuple
    balances: tuple
    funds: tuple
    spending: tuple
    protected: tuple
    posting: Posting


@dataclass(frozen=True, slots=True)
class Detail(housing.Detail):
    treasury: bonds.State = bonds.State()
    auction: bonds.Settlement | None = None
    services: services.Result | None = None
    trade: trade.Settlement | None = None
    previous_market: object = None
    consumer_prices: tuple = ()
    market_share: float = 1.
    opening_quote: int = 0
    orders: tuple = ()
    previous_orders: tuple = ()
    excess_demand: int = 0

    @property
    def protected(self):
        return self.investors.cash + self.trade.state.cash + self.treasury.cash


opening = housing.opening


def transfer(row, state, detail, policy):
    """Move existing public capital and distinguish public inputs in the opening basket."""
    weights = policy.demand_model.weights
    stocks = tuple((*x[:3], 0, x[4]) for x in detail.stocks)
    public = sum(x[3] for x in detail.stocks)
    state = projects.remove_public_projects(state, weights=weights)
    state = replace(state, capital=capital.buyer_totals(stocks))
    staff = policy.staff[0]
    start = services.opening(gdp_lots=row.produced, price=row.quote, wage=row.wage,
                             labour_hours=staff.market_hours+staff.public_hours,
                             labour_jobs=staff.market_jobs+staff.public_jobs,
                             capital_stock_lots=public, rules=policy.rules)
    # Carve operating services out of the pooled opening output. Purchased
    # inputs remain business sales. Preserve inventory changes exactly.
    produced = row.produced - row.public + sum(x.procurement_lots for x in start.sectors)
    share = produced / row.produced
    if not 0 < share <= 1:
        raise FundingError("inconsistent public opening")
    # Withdraw the same final sales and production from each opening
    # operator so the inherited per-firm inventory change also survives.
    weights = tuple(min(x, y) for x, y in zip(state.final, state.produced, strict=True))
    removed = split(row.produced-produced, weights)
    flows = {key: tuple(x-y for x, y in zip(getattr(state, key), removed, strict=True))
             for key in ("final", "sales", "produced")}
    if min(map(min, flows.values())) < 0:
        raise FundingError("insufficient operating sales at public split")
    state = replace(state, **flows)
    wage = round(row.wage*share)
    start = replace(start, wage=wage, basis=replace(start.basis, wage=wage))
    flow = services.snapshot(start)
    treasury = bonds.State()
    exports = trade.snapshot(policy.border, detail.education_cash, quote=row.quote)
    detail = Detail(**dict(items(detail), stocks=stocks), services=flow, trade=exports,
                    consumer_prices=(row.price,), market_share=share, opening_quote=row.quote,
                    treasury=treasury, orders=(row.low, row.high))
    if sum(state.capital)+flow.capital_stock_lots != row.capital:
        raise ArithmeticError("public capital lost or duplicated at opening")
    # The prehistory contributed pooled investment. Reclassify its public portion.
    if row.investment < flow.capital_lots:
        raise FundingError("opening public investment exceeds pooled investment")
    row = replace(row, produced=produced, potential=row.potential*share, wage=wage,
                  capital=sum(state.capital), investment=row.investment-flow.capital_lots,
                  public=flow.procurement_lots+flow.capital_lots)
    return row, state, detail


def finance(d, policy, t, demand, domestic, rate, expected):
    """Offer a dated coupon. Neither a domestic purchase nor a foreign one creates reserves."""
    state = d.treasury
    external = d.trade.state.cash
    coupon = round(max(rate+.0125, expected+.0125, .03), 6)
    local_bid = bonds.market_bid(domestic, rate=coupon, inflation=expected, outside_rate=rate,
                                  max_bps=2000) if policy.borrowing else None
    foreign_bid = (bonds.market_bid(external, rate=coupon, inflation=.02, outside_rate=.02, max_bps=2000)
                   if policy.foreign_bids and policy.borrowing else None)
    cap = bonds.primary_bps_for(1997+t//4, 1+t%4) if policy.primary else 0
    return bonds.settle(state, revenue=demand.tax_ticks, requested=demand.spending_ticks,
                        domestic_cash=domestic, domestic_bid=local_bid, foreign_cash=external,
                        foreign_bid=foreign_bid, rate=coupon, primary_bps=cap,
                        primary_limit=demand.spending_ticks//10)


class Operations(housing.Operations):
    def capacities(self, *args):
        # The inherited normal sales vector predates the eight-quarter prefix.
        return tuple(x*self.start.market_share for x in super().capacities(*args))

    def investment(self, *args):
        old, d = args[0], self.before
        signals = projects.housing_signals(d.market, self.start.market, old.annual_rate+.015,
                                           previous_market=d.previous_market)
        decisions, orders, cuts, self.plans = projects.plan(
            *args, stocks=d.stocks, depreciation=self.depreciation, intent=self.intent,
            housing_factor=d.market.factor, prior_plans=d.plans, opening_stocks=self.start.stocks,
            housing=signals, residential_market=self.policy.residential_market,
            oil_sensitive=self.policy.oil_sensitive)
        return decisions, orders, cuts

    def installations(self, state, policy, intent):
        return projects.installations(state.investment, self.plans)

    def wage(self, proposed, last, expected, growth):
        # A wage bargain can pass through only part of efficiency growth.
        return round(proposed + last*(self.policy.wage_response-1)*growth)

    def government(self, old, price, wage, pay, available, liquid, rate, expected):
        p, t, d = self.policy, self.t, self.before
        staff = p.staff[t]
        pop = p.census[t-1].total/p.census[max(0, t-2)].total
        slack = old.produced/old.potential-1
        planner = getattr(p, "service_planner", services.plan)
        plan = planner(d.services.state, total_labour_hours=staff.market_hours+staff.public_hours,
                             market_labour_hours=staff.market_hours, market_labour_jobs=staff.market_jobs,
                             total_labour_jobs=staff.market_jobs+staff.public_jobs,
                             population_bps=round(10000*(pop-1)),
                             activity_bps=round(10000*slack) if p.stabilizers else 0,
                             price=price, wage=wage, business_payroll=pay,
                             nonlabour_income_ticks=min(old.dividend, liquid),
                             available_goods_lots=available)
        # Effective collection on last period's purchases, assessed through
        # payroll. Accumulated fiscal cash cuts the levy. No current tax base
        # depends on consumption yet to be chosen.
        levy = sum(d.orders)*old.quote*p.broad_levy//10_000
        levy = max(0, min(pay//5, levy-d.treasury.cash//4))
        plan = replace(plan, business_tax_ticks=plan.business_tax_ticks+levy)
        auction = finance(d, p, t, plan, liquid-plan.nonlabour_tax_ticks, rate, expected)
        result = services.close(d.services.state, plan, authorized_budget=auction.spending,
                                available_goods_lots=available, joint_appropriation=p.joint_appropriation)
        remaining = auction.spending-result.spending_ticks
        if remaining < 0:
            raise ArithmeticError("unfunded public service")
        self.treasury = replace(auction.state, cash=auction.state.cash+remaining)
        self.auction, self.services = auction, result
        revenue = plan.tax_ticks
        if (self.treasury.cash - d.treasury.cash + auction.domestic_delta + auction.foreign_delta
                + result.spending_ticks - revenue != auction.reserve_delta):
            raise ArithmeticError("public budget and reserve posting differ")
        return plan

    def external_funds(self, d, issue):
        return d.trade.state.cash+issue.foreign_delta, self.policy.cash_buffer_bps

    def trade_close(self, offer, filled):
        return trade.close(offer, filled)

    def clear(self, old, prior, book, pay, low_pay, available, price, wage, potential,
              rate, prediction, order, low_buffer, high_buffer):
        d, p = self.before, self.policy
        liquid = book.high-prior.high_savings.locked-d.protected
        if liquid < 0:
            raise ArithmeticError("opening protected deposits missing")
        plan = self.government(old, price, wage, pay, available, liquid, rate, prediction)
        g, issue = self.services, self.auction
        tax_low = round(.4*plan.business_tax_ticks)
        tax_high = plan.tax_ticks-tax_low
        payroll = g.cash_wage_ticks + g.benefit_ticks
        public_low = round(.4*payroll) + round(.75*g.transfer_ticks)
        public_high = payroll+g.transfer_ticks-public_low
        poor = savings.prepare(old.book.low, prior.low_savings, book.low-old.book.low+low_pay+public_low, tax_low)
        rich = savings.prepare(old.book.high, prior.high_savings,
                               book.high-old.book.high+pay-low_pay+public_high, tax_high)
        rich = replace(rich, liquid=rich.liquid+issue.domestic_delta, income=rich.income+issue.domestic_delta)
        payment, principal = self.settle(poor, rich, low_pay+public_low-tax_low, rate, prediction, price)
        poor = replace(poor, liquid=poor.liquid-payment, income=poor.income-payment)
        # Trading in homes moves money within the high deposit. Exclude all such
        # earmarks from the household's capacity to buy goods or renew term deposits.
        self.owners = self.trade.portfolio
        transfer_high = payment+d.investors.cash-self.owners.cash
        rich = replace(rich, liquid=rich.liquid+transfer_high-d.protected, income=rich.income+transfer_high)
        if min(poor.liquid, rich.liquid) < 0:
            raise ArithmeticError("overspent after housing settlement")
        income_high = (book.high-old.book.high+pay-low_pay+public_high-tax_high+old.dividend
                       +issue.interest_domestic+payment-principal-self.investor_rent)
        low = order(d.orders[0], poor.income+principal, poor.liquid, .18, low_buffer, .16)
        high = order(d.orders[1], income_high, rich.liquid, .40, high_buffer, .12)
        student = p.census[self.t-1]
        self.orders = round(p.education_scale*student.students*student.tuition/1.02**((self.t-1)/4)) if p.students else 0
        spendable, buffer = self.external_funds(d, issue)
        rest = replace(d.trade.state, cash=spendable)
        offer = trade.prepare(p.border, rest, p.signals[self.t-1], budgets=(low*price, high*price),
                              quote=price, scale=round(potential/self.start.market_share), students=self.orders,
                              reference_quote=d.opening_quote, pass_through=p.pass_through,
                              cash_buffer_bps=buffer, fixed_fx=p.fixed_fx,
                              fixed_commodity=p.fixed_commodity)
        public = g.procurement_lots + g.capital_lots
        requests = offer.domestic + offer.exports
        filled = split(min(sum(requests), available-public), requests)
        self.cross = self.trade_close(offer, filled[2:])
        self.exports = sum(self.cross.exports)
        self.imports = sum(self.cross.imports)
        self.cash = self.cross.state.cash
        self.capital_imports = 0
        delivered = (filled[0], filled[1]+self.exports)
        if not sum(delivered):
            raise FundingError("no transaction price")
        self.short = sum(requests)-sum(delivered)
        spending = tuple(filled[i]*price+offer.import_cost[i] for i in range(2))
        self.resident = tuple(x//price for x in spending)
        # Imports paid by low move into the foreign subaccount inside high.
        # The other group's imports and all foreign purchases already settle there.
        shift = offer.import_cost[0]
        posting = Posting(public_low-shift,
                          public_high+shift+issue.domestic_delta+issue.foreign_delta
                          + self.treasury.cash-d.treasury.cash, issue.reserve_delta)
        balances = (book.low+low_pay-tax_low+posting.low-payment,
                    book.high+pay-low_pay-tax_high+posting.high+payment)
        protected = d.protected, self.owners.cash+self.cash+self.treasury.cash
        for i, fund in enumerate((poor, rich)):
            if (balances[i]-delivered[i]*price-(protected[1] if i else 0)
                    != fund.liquid+fund.savings.locked-spending[i] or spending[i] > fund.liquid):
                raise ArithmeticError("residents and external deposits do not reconcile")
        return Demand(public, tax_low, tax_high, payment, delivered,
                      (offer.domestic[0], offer.domestic[1]+sum(offer.exports)), balances,
                      (poor, rich), spending, protected, posting)

    def external_receipts(self, quote):
        return self.auction.foreign_delta + sum(self.cross.import_cost) - self.cross.export_receipts

    def close(self, row, state, sale, policy, intent):
        item = super().close(row, state, sale, policy, intent)
        out = Detail(**items(item), treasury=self.treasury, auction=self.auction, trade=self.cross,
                     services=self.services, orders=self.resident, previous_market=self.before.market,
                     previous_orders=self.before.orders,
                     market_share=self.start.market_share, opening_quote=self.start.opening_quote, excess_demand=self.short)
        if out.protected+state.high_savings.locked > row.book.high:
            raise ArithmeticError("term funds or sovereign cash spent twice")
        return out


def step(arm, p, shock, rows, states, detail, previous, current, policy, signal, *,
         t, projection, opening, operations_type=Operations):
    old, state = rows[-1], states[-1]
    ops = operations_type(old, state, detail, policy, t, projection, opening)
    start, operators, sale = entry.opening(
        old, state, states[0], detail.age, detail.losses, enabled=policy.entry,
        months=policy.buffer_months, protected=detail.protected, plant=ops.security(state).capital,
        purchases=detail.orders[1])
    # Use settled resident spending and the preceding market production signal.
    now = replace(old, low=detail.orders[0], high=detail.orders[1])
    earlier = rows[-2]
    if t > 1:
        earlier = replace(earlier, low=detail.previous_orders[0], high=detail.previous_orders[1])
    ops.intent = assets.plan(policy.demand_model, now, earlier, len(I))
    prices = detail.consumer_prices
    # Use the pooled price history only before the public economy starts.
    if len(rows) < 5:
        raise ValueError("public study requires a full price prehistory")
    inflation = prices[-1] / (prices[-5] if len(prices) >= 5 else rows[-5].price) - 1
    row, updated = base._step(
        arm, p, shock, start, operators, states[0], previous, current, policy, signal,
        inflation, _recent(states, policy),
        investment=ops.investment, operations=ops, sectors=ops, term=renewal, fiscal=ops)
    end = ops.close(row, updated, sale, policy, ops.intent)
    # Only closed receipts can update spending expectations and price signals.
    first, second = volume.measure((old, row), (detail, end))
    realized = second.price / first.price - 1
    belief = (base.survey.update_belief(state.belief, updated.expected, realized, policy.gain)
              if policy.surveyed else base.beliefs.update(state.belief, updated.expected, realized))
    end = replace(end, consumer_prices=(*prices[-4:], prices[-1]*(1+realized)))
    row = replace(row, output=old.output*(second.business/first.business))
    return row, replace(updated, belief=belief), end


def run(shocks, p, labour, policy, oil, *, extension=None, split_opening=transfer):
    from . import model
    if len(shocks) != len(oil) or len(oil) != len(policy.signals):
        raise ValueError("inconsistent public calendar")
    run = engine.simulate("F", shocks, p, labour, policy, oil, extension=extension or model, split=split_opening)
    allocations = []
    for i, values in enumerate(run.allocations):
        if not i:
            allocations.append(())
            continue
        if sum(values) != run.rows[i].investment:
            raise ArithmeticError("private investment differs from installed assets")
        if values[3]:
            raise ArithmeticError("firms acquired public capital")
        allocations.append((*values[:3], run.details[i].services.capital_lots, values[4]))
    return replace(run, allocations=tuple(allocations))
