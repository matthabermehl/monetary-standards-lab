"""Funded imported inputs for the Canadian fiat model."""
from dataclasses import dataclass, replace

from studies.fit.adaptive.model import I, ZERO
from studies.fit.fiscal import external, model as fiscal, projects
from studies.fit.fiscal.import_use import CANADIAN_BPS
from studies.fit.public import model as public
from studies.fit.transition import capital
from . import production_volume

BPS = 10_000


@dataclass(frozen=True, slots=True)
class Design(fiscal.Design):
    business_imports: bool = False
    net_fiscal_basis: bool = False
    input_costs: bool = True
    faster_finished_adjustment: bool = False
    input_intensity_bps: int = 1300
    inventory_adjustment_bps: int = 2500

    def __post_init__(self):
        super(Design, self).__post_init__()
        if (type(self.business_imports) is not bool or type(self.net_fiscal_basis) is not bool or type(self.input_costs) is not bool
                or type(self.faster_finished_adjustment) is not bool
                or type(self.input_intensity_bps) is not int
                or not 0 <= self.input_intensity_bps <= 2500
                or type(self.inventory_adjustment_bps) is not int
                or not 0 <= self.inventory_adjustment_bps <= BPS):
            raise ValueError("invalid imported input controls")


@dataclass(frozen=True, slots=True)
class Inputs:
    stock: tuple = ZERO
    received: tuple = ZERO
    used: tuple = ZERO
    equipment: tuple = ZERO
    equipment_requested: tuple = ZERO
    unfilled: tuple = ZERO
    paid: tuple = ZERO
    opening_use: tuple = ZERO


@dataclass(frozen=True, slots=True)
class Detail(fiscal.Detail):
    inputs: Inputs = Inputs()


def required(production, intensity):
    return (production * intensity + BPS - 1) // BPS


def procure(*, stock, produced, forecast, cash, reserve, quote, equipment, intensity, adjustment):
    """Use opening inputs, restock and buy equipment from the same free cash."""
    if (any(type(n) is not int or n < 0 for n in (
            stock, produced, forecast, cash, reserve, quote, equipment, intensity, adjustment))
            or quote == 0 or intensity > BPS or adjustment > BPS):
        raise ValueError("invalid firm import commitment")
    used = required(produced, intensity)
    if used > stock:
        raise ArithmeticError("production consumed undelivered imported inputs")
    remaining = stock - used
    expected_use = required(forecast, intensity)
    # Hold half a planned quarter in reserve beyond the next production need.
    gap = expected_use // 2 - remaining
    desired = max(0, max(used, expected_use) + round(gap * adjustment / BPS))
    # Cover the entire next quarter if possible, before optional buffer or equipment.
    essential = max(0, expected_use - remaining)
    desired = max(essential, desired)
    affordable = max(0, cash - reserve) // quote
    received = min(desired, affordable)
    installed = min(equipment, affordable - received)
    return remaining + received, received, used, installed, desired - received, (received + installed) * quote


def transfer(row, state, detail, policy):
    row, state, item = public.transfer(row, state, detail, policy)
    opening_use = (tuple(required(formed, policy.input_intensity_bps) for formed in state.produced)
                   if policy.business_imports else ZERO)
    row, state, item = fiscal.fund_opening(
        row, state, item, policy, opening_input_lots=sum(opening_use) if policy.net_fiscal_basis else 0)
    if not policy.business_imports:
        return row, state, Detail(**public.items(item))
    quote = item.trade.import_quote
    # Opening stock is a purchase before scored transitions, paid from deposits.
    # No imported input is assumed available free of charge.
    stock = tuple(min((required(output, policy.input_intensity_bps) * 3 + 1) // 2,
                      cash * 3 // (5 * quote)) if live else 0
                  for output, cash, live in zip(state.produced, row.book.cash, state.active, strict=True))
    paid = tuple(lots * quote for lots in stock)
    row, item = settle(row, item, paid, policy.portfolio_mode)
    # Impute the inputs consumed while producing the inherited opening output.
    # This measurement falls before the simulated opening stock and purchases.
    # It does not add receipts, cash or lots anywhere on the transaction ledger.
    return row, state, Detail(
        **public.items(item), inputs=Inputs(stock=stock, paid=paid, opening_use=opening_use))


def settle(row, detail, paid, mode):
    """Transfer bank deposits between finite holders after domestic clearing."""
    if any(type(bill) is not int or bill < 0 for bill in paid):
        raise ValueError("import payments must be nonnegative integer ticks")
    cash = tuple(balance - bill for balance, bill in zip(row.book.cash, paid, strict=True))
    if min(cash) < 0:
        raise ArithmeticError("unfunded business imports")
    total = sum(paid)
    foreign = external.settle(detail.foreign, imports=total, mode=mode)
    book = replace(row.book, cash=cash, high=row.book.high + total)
    if book.deposits != row.book.deposits or foreign.cash - detail.foreign.cash != total:
        raise ArithmeticError("firm and foreign deposits do not reconcile")
    trade = replace(detail.trade, state=replace(detail.trade.state, cash=foreign.cash))
    return replace(row, book=book), replace(
        detail, trade=trade, foreign=foreign, education_cash=foreign.cash)


class Operations(fiscal.Operations):
    def capacities(self, *args):
        capacities = super().capacities(*args)
        if not self.policy.business_imports or not self.policy.input_intensity_bps:
            return capacities
        # The inherited producer can plan up to 115% of conditional capacity.
        # This cap ensures production always fits the already acquired inputs.
        intensity = self.policy.input_intensity_bps
        return tuple(min(cap, (stock * BPS // intensity) / 1.15)
                     for cap, stock in zip(capacities, self.before.inputs.stock, strict=True))

    def prior_import_receipts(self, detail):
        return super().prior_import_receipts(detail) + sum(detail.inputs.paid)

    def investment(self, *args):
        decisions, approved, limited = super().investment(*args)
        self.equipment = ZERO
        if not self.policy.business_imports:
            return decisions, approved, limited
        # Divert only expansion offers. Existing maintenance stays with its
        # established supplier and on the inherited category backlog ledger.
        self.equipment = tuple(item.expansion[projects.EQUIPMENT] * 6 // 10
                               for item in self.plans)
        self.plans = tuple(replace(item, expansion=tuple(
            value - lots if k == projects.EQUIPMENT else value
            for k, value in enumerate(item.expansion)
        )) for item, lots in zip(self.plans, self.equipment, strict=True))
        return (decisions, tuple(a - q for a, q in zip(approved, self.equipment, strict=True)),
                tuple(l + q for l, q in zip(limited, self.equipment, strict=True)))

    def close(self, row, state, sale, policy, intent):
        item = super().close(row, state, sale, policy, intent)
        return Detail(**public.items(item), inputs=Inputs(equipment_requested=self.equipment))


def _add_equipment(stocks, equipment):
    return tuple(tuple(lots + purchased if k == projects.EQUIPMENT else lots
                       for k, lots in enumerate(assets))
                 for assets, purchased in zip(stocks, equipment, strict=True))


def close_production(row, state, before, detail, policy):
    reserve = tuple(next_service + payroll // 4
                    for next_service, payroll in zip(state.credit.next_service, state.payroll, strict=True))
    quote = detail.trade.import_quote
    entries = []
    for i in I:
        demand = max(state.planned[i], state.produced[i], state.sales[i])
        if not state.active[i]:
            # Existing inputs remain with the estate pending an acquisition.
            # The inherited estate sale prices the domestic asset bundle.
            entries.append((before.inputs.stock[i], 0, 0, 0, 0, 0))
            continue
        entries.append(procure(
            stock=before.inputs.stock[i], produced=state.produced[i], forecast=demand,
            cash=row.book.cash[i], reserve=reserve[i], quote=quote,
            equipment=detail.inputs.equipment_requested[i], intensity=policy.input_intensity_bps,
            adjustment=policy.inventory_adjustment_bps))
    stock, received, used, equipment, unfilled, paid = map(tuple, zip(*entries, strict=True))
    row, detail = settle(row, detail, paid, policy.portfolio_mode)
    previous = detail.trade.state
    net_exports = detail.trade.export_receipts - sum(detail.trade.import_cost) - sum(paid)
    scale = round(row.potential / detail.market_share)
    detail = replace(detail, trade=replace(detail.trade, state=replace(
        previous, net_exports=net_exports / (scale * row.quote))))
    stocks = _add_equipment(detail.stocks, equipment)
    stock_totals = capital.buyer_totals(stocks)
    if sum(stock_totals) != row.capital + sum(equipment):
        raise ArithmeticError("capital installation failed to reconcile")
    row = replace(row, capital=sum(stock_totals))
    state = replace(state, capital=stock_totals)
    inputs = Inputs(stock, received, used, equipment, detail.inputs.equipment_requested, unfilled, paid)
    return row, state, replace(detail, stocks=stocks, inputs=inputs)


def _cost_shock(p, shock, old, detail, policy):
    if not policy.input_costs or not policy.input_intensity_bps:
        return p, shock
    # A producer passes through the lagged relative input price at the input
    # intensity, bounded to keep this modest linear cost rule in its domain.
    relative = detail.trade.import_quote / old.quote - 1
    exposure = policy.input_intensity_bps / BPS
    pressure = max(-.25, min(.25, relative * exposure))
    combined = max(-.35, min(.35, p.cost_sd * shock.costs + pressure))
    sd = min(.05, max(p.cost_sd, abs(combined) / 6))
    if not sd:
        return p, shock
    return replace(p, cost_sd=sd), replace(shock, costs=max(-7., min(7., combined / sd)))


def step(arm, p, shock, rows, states, detail, previous, current, policy, signal, *,
         t, projection, opening):
    if policy.faster_finished_adjustment:
        policy = replace(policy, phase_inventory=False)
    if not policy.business_imports:
        return public.step(arm, p, shock, rows, states, detail, previous, current, policy, signal,
                           t=t, projection=projection, opening=opening, operations_type=Operations)
    p, shock = _cost_shock(p, shock, rows[-1], detail, policy)
    row, state, result = public.step(
        arm, p, shock, rows, states, detail, previous, current, policy, signal,
        t=t, projection=projection, opening=opening, operations_type=Operations)
    row, state, result = close_production(row, state, detail, result, policy)
    growth = production_volume.business_growth(rows[-1], row, detail, result)
    return replace(row, output=rows[-1].output * growth), state, result



def all_allocations(run):
    """Use after the engine has reconciled its domestic investment receipts."""
    result = []
    for domestic, detail in zip(run.allocations, run.details, strict=True):
        if not domestic:
            result.append(())
            continue
        imported = sum(detail.inputs.equipment) if hasattr(detail, "inputs") else 0
        result.append(tuple(value + imported if k == projects.EQUIPMENT else value
                            for k, value in enumerate(domestic)))
    return tuple(result)


opening = fiscal.opening


def run(shocks, p, labour, policy, oil):
    from . import production
    if policy.cash_buffer_bps or len(policy.deterioration) != len(shocks):
        raise ValueError("inconsistent production experiment calendar or cash buffer")
    if policy.business_imports:
        # Attribute end-use proxy's household and unclassified spend to the
        # resident basket. Firms now demand their own inputs and equipment.
        household_and_residual = (CANADIAN_BPS[0] + CANADIAN_BPS[3]) / BPS
        policy = replace(policy, border=replace(
            policy.border, import_share=policy.border.import_share * household_and_residual))
    return public.run(shocks, p, labour, policy, oil, extension=production, split_opening=transfer)
