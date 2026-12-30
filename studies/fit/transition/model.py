"""One quarterly engine for fiat, Bitcoin and a relabelled fixed base."""
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from math import prod

from studies.fit.adaptive import beliefs, conditions
from studies.fit.adaptive.model import I, ZERO
from studies.fit.continuity import model as base
from studies.fit.formation import assets, model as formation, projects, savings
from studies.fit.formation.model import _inflation, _policy, _recent, settle_advance
from studies.fit.growing.model import FundingError, Shock
from studies.fit.labour.supply import Labour, quarter
from studies.fit.network.model import History
from . import capital, entry, finance, household, network, prices


@dataclass(frozen=True, slots=True)
class Design(formation.Design):
    cash_method: str = "matched"
    switching: bool = True
    entry: bool = True
    buffer_months: int = 1
    pricing: str = "structural"
    separate_assets: bool = True
    mortgage: bool = True
    cash_data: finance.FinanceBasis | None = None
    wear_rates: tuple = ()
    account_rule: household.HouseholdRule | None = None


@dataclass(frozen=True, slots=True)
class Detail:
    stocks: tuple
    balance: household.Balance
    age: tuple = ZERO
    losses: tuple = ZERO
    sale: entry.Sale | None = None
    route: network.Plan | None = None
    service: household.Service | None = None
    wage_signal: prices.WageSignal | None = None
    wear: tuple = ()
    installed: tuple = ()

    @property
    def setup(self):
        return sum(self.route.resource_cost) if self.route else 0


@dataclass(frozen=True, slots=True)
class Start(History):
    details: tuple


@dataclass(frozen=True, slots=True)
class Run(formation.Run):
    details: tuple


def _housing(stocks, quote):
    return quote * sum(row[0] for row in stocks)


def _initial(row, state, policy):
    stocks = capital.opening(state.capital, policy.demand_model.weights)
    value = _housing(stocks, row.quote)
    mortgage = (household.open_balance(value, row.quote * row.purchases, policy.account_rule)
                if policy.mortgage else household.Balance(value, 0))
    return Detail(stocks, mortgage)


class Operations:
    """Pending entries for one settlement. Only a completed close enters history."""

    def __init__(self, old, prior, detail, policy, t, projection):
        self.before = detail
        self.prior = prior
        self.service = None
        signals = prices.signals(old, prior)
        slope = projection.advance(t, signals) if t else prices.STEADY_SLOPE
        self.wage_signal = prices.adjustment(signals, policy.pricing, slope=slope)
        rates = policy.wear_rates if policy.separate_assets else capital.NEUTRAL_RATES
        self.depreciation = capital.depreciation(detail.stocks, rates=rates)
        self.wear = capital.buyer_totals(self.depreciation)

    def route(self, policy, prior, active, approved):
        last = self.before.route
        plan = network.plan(policy.matrix, last.state if last else None,
                            active=self.prior.active, available=active,
                            shipments=prior.shipments, inventory=prior.inventory,
                            requested=approved, enabled=policy.switching)
        self.routing = plan
        if any(plan.resource_cost):
            usable, _ = network.charge(plan, prior.inventory)
            return replace(policy, matrix=plan.matrix), replace(prior, inventory=usable)
        return policy, prior

    def setup_costs(self):
        return self.before.setup, sum(self.routing.resource_cost)

    def payment(self, liquid, policy):
        self.service = household.service(self.before.balance, liquid, policy.account_rule)
        return self.service.paid

    def installations(self, state, policy, intent):
        return capital.installations(state.investment, policy.demand_model.weights, intent)

    def close(self, row, state, sale, policy, intent):
        additions = self.installations(state, policy, intent)
        stocks = capital.close(self.before.stocks, self.depreciation, additions)
        if capital.buyer_totals(stocks) != state.capital:
            raise ArithmeticError("capital categories disagree with physical ledger")
        age, losses = [], []
        for i in I:
            if (state.inventory[i] + self.routing.resource_cost[i] + state.sales[i]
                    != self.prior.inventory[i] + state.produced[i]):
                raise ArithmeticError("switching resources do not reconcile")
            if state.defaults[i]:
                age.append(1)
                losses.append(state.losses[i])
            elif state.active[i]:
                age.append(0)
                losses.append(0)
            else:
                age.append(self.before.age[i] + 1)
                losses.append(self.before.losses[i])
        balance = self.service.balance if self.service else self.before.balance
        return Detail(stocks, balance.remark(_housing(stocks, row.quote)), tuple(age), tuple(losses),
                      sale, self.routing, self.service, self.wage_signal, self.depreciation, additions)


def _step(arm, p, shock, rows, states, detail, previous, current, policy, signal, *,
          t=0, projection=None, **kwargs):
    old, prior = rows[-1], states[-1]
    ops = Operations(old, prior, detail, policy, t, projection)
    start, operators, sale = entry.opening(old, prior, states[0], detail.age, detail.losses,
                                           enabled=policy.entry, months=policy.buffer_months)
    intent = None
    if policy.asset_demand:
        intent = assets.plan(policy.demand_model, old, rows[-2] if len(rows)>1 else None, len(I))
    plan = partial(projects._investment, asset_demand=intent.multipliers if intent else None,
                   wear_by_buyer=ops.wear if policy.separate_assets else None)
    row, state = base._step(arm, p, shock, start, operators, states[0], previous, current,
                            policy, signal, _inflation(rows, p.expectation_anchor),
                            _recent(states, policy), investment=plan, operations=ops,
                            term=savings if policy.renewed_savings else None, **kwargs)
    return row, state, ops.close(row, state, sale, policy, intent)


def _opening(p, policy):
    initial, firms = base.opening(p, policy)
    if policy.cash_method == "matched":
        payroll = tuple(round(initial.wage * lots) for lots in firms.sales)
        sales = tuple(initial.quote * (firms.sales[i] - firms.shipments[i][i]) for i in I)
        cash = finance.opening_cash(policy.cash_data, payroll, sales, initial.book.deposits)
        return base.opening(p, policy, firm_cash=cash)
    data = policy.activity
    revenue = initial.quote * sum(firms.sales[i]-firms.shipments[i][i] for i in I)
    if policy.cash_method == "revenue":
        target = data[0].cash_to_revenue * revenue
    elif policy.cash_method == "payroll":
        # At unit productivity the opening hourly wage times output is
        # the implied payroll. The opening ledger has no settled wage bill.
        target = data[0].cash_to_payroll * initial.wage * initial.produced
    elif policy.cash_method == "inherited":
        target = initial.book.firm
    else:
        raise ValueError("unknown cash basis")
    factor = target / initial.book.firm
    funds = tuple(replace(f, cash=f.cash*factor) for f in policy.funds)
    return base.opening(p, replace(policy, funds=funds))


@lru_cache(maxsize=32)
def _prefix(p, policy, cash=None):
    data = policy.activity
    if tuple(d.period for d in data) != tuple(quarter(t) for t in range(-8, 0)):
        raise ValueError("need 1995 Q1 through 1996 Q4 activity")
    row, state = (_opening(p, policy) if cash is None else base.opening(p, policy, firm_cash=cash))
    previous = Labour(1., 1., 0.)
    rows, states, details = [row], [state], [_initial(row, state, policy)]
    for index, d in enumerate(data, 1):
        hours = previous.hours*(1+d.hours_growth)
        current = Labour(1., hours, 0.)
        signal = conditions.Signal(demand=(1+d.investment_growth)/(1+d.hours_growth))
        try:
            row, state, detail = _step(
                "F", p, Shock(), rows, states, details[-1], previous, current, policy, signal,
                wage_factor=(1+d.payroll_growth)/(1+d.hours_growth),
                demand_shift=(1+d.consumption_growth)/(1+d.hours_growth)-1)
        except FundingError as error:
            return Start(tuple(rows), f"prehistory transition {index}: {error}", tuple(states), tuple(details))
        rows.append(row)
        states.append(state)
        details.append(detail)
        previous = current
    return Start(tuple(rows), None, tuple(states), tuple(details))


def history(p, policy, *, opening_cash=None):
    if not policy.run_in:
        row, state = base.opening(p, _policy(policy))
        return Start((row,), None, (state,), (_initial(row, state, policy),))
    # Both regimes inherit the same old contracts. Changing post-transition
    # project returns, uncertainty or beliefs cannot rewrite these transactions.
    seed = replace(p, expectation_anchor=.02, technology_sd=0., demand_sd=0., cost_sd=0.)
    before = replace(policy, horizon_beliefs=False, extra_lag=False, omit_crisis=False,
                     pressure="change", defer_replacement=False, exposed_expansion=False,
                     asset_demand=False)
    return _prefix(seed, _policy(before), opening_cash)


def simulate(arm, shocks, p, labour, policy, oil, *, extension=None, split=None):
    if arm not in ("F", "B", "K"):
        raise ValueError("unknown monetary arm")
    if len(oil) != len(labour)-1 or any(q.investment_factor != 1 for q in labour):
        raise ValueError("check calendar or duplicate oil response")
    prefix = history(p, policy)
    context = _policy(policy)
    rows, states = list(prefix.rows), list(prefix.states)
    start = len(rows)-1
    row, state = rows[-1], states[-1]
    allocations, details = [()], [prefix.details[-1]]
    if prefix.failure:
        return Run((row,), prefix.failure, (state,), prefix, tuple(allocations), tuple(details))
    if policy.run_in:
        try:
            book = settle_advance(row.book)
        except FundingError as error:
            return Run((row,), f"opening: {error}", (state,), prefix, tuple(allocations), tuple(details))
        # Change hours units only at the split. Earlier settlements cannot
        # depend on hours or wage information from later reference periods.
        scale = prod(1+d.hours_growth for d in policy.activity) / labour[0].hours
        row = rows[start] = replace(row, book=book, efficiency=row.efficiency*scale,
                                    wage=round(row.wage*scale))
        if policy.redirect_at_split:
            context = replace(context, matrix=formation.surviving_links(policy.matrix, state.active))
        belief = replace(beliefs.initial(p.expectation_anchor), credibility=context.credibility)
        state = states[start] = replace(state, belief=belief, expected=p.expectation_anchor)
    step = _step
    if extension is not None:
        try:
            details[0] = extension.opening(row, state, details[0], context)
            if split is not None:
                rows[start], states[start], details[0] = split(row, state, details[0], context)
        except FundingError as error:
            return Run((row,), f"opening: {error}", (state,), prefix, tuple(allocations), tuple(details))
        step = partial(extension.step, opening=details[0])
    projection = prices.Projection()
    failure = None
    for shock, previous, current, signal in zip(shocks, labour[:-1], labour[1:], oil, strict=True):
        try:
            row, state, detail = step(arm, p, shock, rows, states, details[-1], previous,
                                       current, context, signal, t=len(details), projection=projection)
        except FundingError as error:
            failure = f"quarter {len(details)}: {error}"
            break
        rows.append(row)
        states.append(state)
        details.append(detail)
        allocations.append(capital.asset_totals(detail.installed) if policy.asset_demand else ())
    return Run(tuple(rows[start:]), failure, tuple(states[start:]), prefix, tuple(allocations), tuple(details))


def compare(shocks, p, labour, policy, oil, common=False, *, extension=None):
    fixed = p if common else replace(p, expectation_anchor=-.02)
    tape = tuple(shocks)
    runs = {arm: simulate(arm, tape, p if arm=="F" else fixed, labour, policy, oil, extension=extension)
            for arm in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed-stock label changed outcomes")
    if policy.run_in and runs["F"].prefix != runs["B"].prefix:
        raise ArithmeticError("monetary treatment changed prehistory")
    return runs
