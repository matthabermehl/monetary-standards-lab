"""Inherit a common operating history and run the shared settlement engine."""
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from math import prod

from studies.fit.adaptive import beliefs, conditions
from studies.fit.adaptive.model import I
from studies.fit.continuity import model as base, production
from studies.fit.growing.model import FundingError, PRICE, Shock
from studies.fit.labour.supply import Labour, quarter
from studies.fit.network.model import History
from . import assets, projects, savings


@dataclass(frozen=True, slots=True)
class Design(base.Design):
    run_in: bool = True
    cash_basis: str = "revenue"
    defer_replacement: bool = True
    exposed_expansion: bool = True
    asset_demand: bool = True
    renewed_savings: bool = True
    horizon_beliefs: bool = True
    redirect_at_split: bool = False
    extra_lag: bool = False
    omit_crisis: bool = False
    activity: tuple = ()
    estimates: tuple = ()
    demand_model: assets.AssetDemand | None = None
    renewal_rule: base.savings.SavingsRule | None = None


@dataclass(frozen=True, slots=True)
class Run(History):
    prefix: History
    allocations: tuple


def settle_advance(book):
    """Retire the issuer advance at par in all arms before changing institutions."""
    if book.reserves <= book.advance:
        raise FundingError("no unencumbered opening reserves")
    return replace(book, reserves=book.reserves - book.advance, advance=0)


def _policy(policy):
    changes = {}
    if policy.renewed_savings:
        if policy.renewal_rule is None:
            raise ValueError("missing term renewal inputs")
        changes["savings_rule"] = policy.renewal_rule
    if policy.horizon_beliefs or policy.extra_lag or policy.omit_crisis:
        fit = policy.estimates[int(policy.extra_lag) + 2*int(policy.omit_crisis)]
        weight = fit.credibility if policy.horizon_beliefs else fit.fixed_credibility
        changes.update(credibility=weight, gain=fit.gain)
    return replace(policy, **changes)


def _inflation(rows, anchor):
    if len(rows) >= 5:
        return rows[-1].price / rows[-5].price - 1
    return rows[-1].price / PRICE * (1 + anchor) ** ((5 - len(rows)) / 4) - 1


def _recent(states, policy):
    return tuple(map(production.equipment_sales, states[-3:-1])) if policy.smooth_sales else ()


@lru_cache(maxsize=32)
def _prefix(p, policy):
    """Operate for eight quarters on lagged reference periods before scoring."""
    data = policy.activity
    if tuple(d.period for d in data) != tuple(quarter(t) for t in range(-8, 0)):
        raise ValueError("need 1995 Q1 through 1996 Q4 activity")
    # Set aggregate cash relative to external sales while preserving the
    # existing cross-industry distribution of liquid funds. Debt is unchanged.
    initial, firms = base.opening(p, policy)
    revenue = initial.quote * sum(firms.sales[i]-firms.shipments[i][i] for i in I)
    if policy.cash_basis == "revenue":
        target = data[0].cash_to_revenue * revenue
    elif policy.cash_basis == "payroll":
        # At unit productivity the opening hourly wage times output is
        # the implied payroll. The opening ledger has no settled wage bill.
        target = data[0].cash_to_payroll * initial.wage * initial.produced
    elif policy.cash_basis == "inherited":
        target = initial.book.firm
    else:
        raise ValueError("unknown cash basis")
    factor = target / initial.book.firm
    funds = tuple(replace(f, cash=f.cash*factor) for f in policy.funds)
    row, state = base.opening(p, replace(policy, funds=funds))
    previous = Labour(1., 1., 0.)
    rows, states = [row], [state]
    term = savings if policy.renewed_savings else None
    for index, d in enumerate(data, 1):
        hours = previous.hours*(1+d.hours_growth)
        current = Labour(1., hours, 0.)
        signal = conditions.Signal(demand=(1+d.investment_growth)/(1+d.hours_growth))
        try:
            row, state = base._step(
                "F", p, Shock(), row, state, states[0], previous, current, policy, signal,
                _inflation(rows, p.expectation_anchor), _recent(states, policy), term=term,
                wage_factor=(1+d.payroll_growth)/(1+d.hours_growth),
                demand_shift=(1+d.consumption_growth)/(1+d.hours_growth)-1)
        except FundingError as error:
            return History(tuple(rows), f"prehistory transition {index}: {error}", tuple(states))
        rows.append(row)
        states.append(state)
        previous = current
    return History(tuple(rows), None, tuple(states))


def history(p, policy):
    if not policy.run_in:
        row, state = base.opening(p, _policy(policy))
        return History((row,), None, (state,))
    # Both regimes inherit the same old contracts. Changing post-transition
    # project returns, uncertainty or beliefs cannot rewrite these transactions.
    seed = replace(p, expectation_anchor=.02, technology_sd=0., demand_sd=0., cost_sd=0.)
    before = replace(policy, horizon_beliefs=False, extra_lag=False, omit_crisis=False,
                     pressure="change", defer_replacement=False, exposed_expansion=False,
                     asset_demand=False)
    return _prefix(seed, _policy(before))


def surviving_links(matrix, active):
    """Drop closed suppliers once at the split, only if an alternative exists."""
    rows = []
    for row in matrix:
        reduced = tuple(w if live else 0 for w, live in zip(row, active, strict=True))
        rows.append(reduced if any(reduced) else row)
    return tuple(rows)


def simulate(arm, shocks, p, labour, policy, oil):
    if arm not in ("F", "B", "K"):
        raise ValueError("unknown monetary arm")
    if len(oil) != len(labour)-1 or any(q.investment_factor != 1 for q in labour):
        raise ValueError("check calendar or duplicate oil response")
    prefix = history(p, policy)
    context = _policy(policy)
    rows, states = list(prefix.rows), list(prefix.states)
    start = len(rows)-1
    row, state = rows[-1], states[-1]
    allocations = [()]
    if prefix.failure:
        return Run((row,), prefix.failure, (state,), prefix, tuple(allocations))
    if policy.run_in:
        try:
            book = settle_advance(row.book)
        except FundingError as error:
            return Run((row,), f"opening: {error}", (state,), prefix, tuple(allocations))
        # Change hours units only at the split. Earlier settlements cannot
        # depend on hours or wage information from later reference periods.
        scale = prod(1+d.hours_growth for d in policy.activity) / labour[0].hours
        row = rows[start] = replace(row, book=book, efficiency=row.efficiency*scale,
                                    wage=round(row.wage*scale))
        if policy.redirect_at_split:
            context = replace(context, matrix=surviving_links(policy.matrix, state.active))
        belief = replace(beliefs.initial(p.expectation_anchor), credibility=context.credibility)
        state = states[start] = replace(state, belief=belief, expected=p.expectation_anchor)
    term = savings if policy.renewed_savings else None
    failure = None
    for shock, previous, current, signal in zip(shocks, labour[:-1], labour[1:], oil, strict=True):
        intent = None
        if policy.asset_demand:
            intent = assets.plan(policy.demand_model, row, rows[-2] if len(rows)>1 else None, len(I))
        plan = partial(projects._investment, asset_demand=intent.multipliers if intent else None)
        try:
            row, state = base._step(arm, p, shock, row, state, states[0], previous, current,
                                    context, signal, _inflation(rows, p.expectation_anchor),
                                    _recent(states, context), investment=plan, term=term)
        except FundingError as error:
            failure = f"quarter {len(rows)-start}: {error}"
            break
        rows.append(row)
        states.append(state)
        lots = assets.allocate(state.investment, intent) if intent else ()
        if intent and sum(lots) != row.investment:
            raise ArithmeticError("asset installations differ from payments")
        allocations.append(lots)
    return Run(tuple(rows[start:]), failure, tuple(states[start:]), prefix, tuple(allocations))


def compare(shocks, p, labour, policy, oil, common=False):
    fixed = p if common else replace(p, expectation_anchor=-.02)
    tape = tuple(shocks)
    runs = {arm: simulate(arm, tape, p if arm=="F" else fixed, labour, policy, oil)
            for arm in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed-stock label changed outcomes")
    if policy.run_in and runs["F"].prefix != runs["B"].prefix:
        raise ArithmeticError("monetary treatment changed prehistory")
    return runs
