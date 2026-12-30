"""Funded fiat trade with a lagged, floating CAD import quote."""
from dataclasses import dataclass
from math import exp, isfinite, log

from studies.fit.network.allocation import split


@dataclass(frozen=True, slots=True)
class Basis:
    export_share: float
    energy_share: float
    import_share: float
    fx: float
    petroleum_share: float = .75

    def __post_init__(self):
        if (any(not 0 < share < 1 for share in
                (self.export_share, self.energy_share, self.import_share, self.petroleum_share))
                or not isfinite(self.fx) or self.fx <= 0):
            raise ValueError("invalid training trade scale")


@dataclass(frozen=True, slots=True)
class State:
    cash: int
    fx: float
    net_exports: float = 0.

    def __post_init__(self):
        if (type(self.cash) is not int or self.cash < 0 or not isfinite(self.fx)
                or self.fx <= 0 or not isfinite(self.net_exports)):
            raise ValueError("invalid foreign deposit or FX state")


@dataclass(frozen=True, slots=True)
class Signal:
    foreign_demand: float = 1.
    oil: float = 1.
    fx: float | None = None
    import_prices: float = 1.

    def __post_init__(self):
        if any(not isfinite(value) or value <= 0 for value in
               (self.foreign_demand, self.oil, self.import_prices, 1. if self.fx is None else self.fx)):
            raise ValueError("invalid lagged foreign benchmark")


@dataclass(frozen=True, slots=True)
class Orders:
    opening_cash: int
    fx: float
    scale: int
    quote: int
    import_quote: int
    imports: tuple[int, int]
    import_cost: tuple[int, int]
    domestic: tuple[int, int]
    exports: tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class Settlement:
    state: State
    import_quote: int
    imports: tuple[int, int]
    import_cost: tuple[int, int]
    exports: tuple[int, int, int]
    export_receipts: int


def snapshot(basis, cash, *, quote=1):
    """Opening balance and price weight before any cross-border delivery."""
    if type(quote) is not int or quote < 1:
        raise ValueError("invalid opening import quote")
    return Settlement(State(cash, basis.fx), quote, (0, 0), (0, 0), (0, 0, 0), 0)


def prepare(basis: Basis, state: State, signal: Signal, *, budgets: tuple[int, int],
            quote: int, scale: int, students: int, reference_quote: int | None = None,
            fixed_fx: bool = False, fixed_commodity: bool = False,
            pass_through: float = 1., cash_buffer_bps: int = 0) -> Orders:
    """Buy imports from group budgets, then reserve funded foreign orders."""
    if (len(budgets) != 2 or any(type(value) is not int or value < 0
                                for value in (*budgets, students))
            or any(type(value) is not int or value <= 0 for value in
                   (quote, scale, quote if reference_quote is None else reference_quote))):
        raise ValueError("invalid trade budget, quote, or quantity")

    oil = 1. if fixed_commodity else signal.oil
    if fixed_fx:
        fx = basis.fx
    else:
        benchmark = basis.fx if signal.fx is None else signal.fx
        # Positive X-M generates demand for CAD. The oil term represents
        # stronger commodity terms of trade, conditional on the lagged anchor.
        fx = exp(.65*log(state.fx) + .35*log(benchmark)
                 - .10*state.net_exports - .02*log(oil))
    fx_ratio = fx/basis.fx
    usd_reference = quote if reference_quote is None else reference_quote
    if not 0 <= pass_through <= 1:
        raise ValueError("invalid foreign price pass-through")
    border_quote = usd_reference*signal.import_prices*fx_ratio
    import_quote = max(1, round(quote + pass_through*(border_quote-quote)))

    # With a substitution elasticity of 1.5, import spending odds fall as the
    # import price rises relative to the domestic alternative.
    odds = basis.import_share/(1-basis.import_share) * (import_quote/quote)**(-.5)
    fraction = odds/(1+odds)
    imports = tuple(round(budget*fraction)//import_quote for budget in budgets)
    costs = tuple(import_quote*lots for lots in imports)
    domestic = tuple((budget-cost)//quote for budget, cost in zip(budgets, costs))

    # All three exports compete for one finite foreign deposit. Tuition and
    # living services are already part of total non-energy exports.
    total = scale*basis.export_share
    energy_shift = basis.petroleum_share*oil**.5 + (1-basis.petroleum_share)*oil**.2
    energy = round(total*basis.energy_share * energy_shift
                   * signal.foreign_demand**.75 * fx_ratio**.35)
    non_energy = round(total*(1-basis.energy_share)*signal.foreign_demand*fx_ratio**.7)
    tuition = round(students*fx_ratio**.35)
    desired = (energy, max(0, non_energy-tuition), tuition)
    if type(cash_buffer_bps) is not int or not 0 <= cash_buffer_bps <= 10_000:
        raise ValueError("invalid foreign working balance")
    held = sum(costs)*cash_buffer_bps//10_000
    affordable = (state.cash+sum(costs)-held)//quote
    exports = desired if sum(desired) <= affordable else split(affordable, desired)
    return Orders(state.cash, fx, scale, quote, import_quote, imports, costs, domestic, exports)


def close(orders: Orders, filled: tuple[int, int, int]) -> Settlement:
    """Settle actual exports after the domestic supplier capacity check."""
    if len(filled) != 3 or any(type(lots) is not int or not 0 <= lots <= requested
                              for lots, requested in zip(filled, orders.exports)):
        raise ValueError("export delivery exceeds funded orders")
    receipts = orders.quote*sum(filled)
    imports = sum(orders.import_cost)
    net_exports = receipts-imports
    state = State(orders.opening_cash-net_exports, orders.fx, net_exports/(orders.scale*orders.quote))
    return Settlement(state, orders.import_quote, orders.imports, orders.import_cost, filled, receipts)
