"""Quarterly chain Fisher accounts for the fiat public and external ledgers."""
from dataclasses import dataclass
from fractions import Fraction
from math import isclose, isfinite, sqrt
from typing import NamedTuple


class Breakdown(NamedTuple):
    domestic_goods: float
    imported_goods: float
    shelter: float
    government_procurement: float
    government_labour: float
    government_depreciation: float
    private_investment: float
    government_investment: float
    exports: float
    imports: float
    inventory: float

    @property
    def consumption(self):
        return self.domestic_goods + self.imported_goods + self.shelter

    @property
    def public_value_added(self):
        return self.government_labour + self.government_depreciation

    @property
    def government(self):
        return self.government_procurement + self.public_value_added

    @property
    def investment(self):
        return self.private_investment + self.government_investment

    @property
    def business(self):
        return (self.domestic_goods + (self.imported_goods + self.imports)
                + self.government_procurement + self.investment + self.exports + self.inventory)

    @property
    def output(self):
        return self.business + self.shelter + self.public_value_added


@dataclass(frozen=True, slots=True)
class Volume:
    consumption: float
    output: float
    price: float
    business: float
    nominal: Breakdown
    contribution: Breakdown


@dataclass(frozen=True, slots=True)
class _Line:
    price: float
    quantity: float | Fraction
    nominal: int | None = None

    @property
    def value(self):
        return self.nominal if self.nominal is not None else self.price * self.quantity


@dataclass(frozen=True, slots=True)
class _Basket:
    lines: tuple[tuple[_Line, ...], ...]
    regions: tuple[str, ...]

    def values_at(self, prices):
        if self.regions != prices.regions:
            raise ValueError("shelter regions changed between Fisher baskets")
        if self is prices:
            return Breakdown(*(sum(line.value for line in group) for group in self.lines))
        return Breakdown(*(
            sum(item.quantity * price.price for item, price in zip(group, price_group, strict=True))
            for group, price_group in zip(self.lines, prices.lines, strict=True)
        ))


def _basket(row, detail, previous):
    period = f"quarter {row.period}"
    if not all(isfinite(price) and price > 0 for price in (row.quote, row.conversion)):
        raise ValueError(f"{period}: invalid goods price or conversion")

    trade = detail.trade
    if any(lots < 0 for lots in (*trade.exports, *trade.imports)):
        raise ValueError(f"{period}: negative settled trade quantity")
    exports, imports = sum(trade.exports), sum(trade.imports)
    if exports > row.purchases:
        raise ValueError(f"{period}: exports exceed delivered purchases")
    if trade.export_receipts != exports * row.quote:
        raise ValueError(f"{period}: export receipts differ from the domestic producer quote")
    if trade.import_cost != tuple(lots * trade.import_quote for lots in trade.imports):
        raise ValueError(f"{period}: import costs differ from the settled import quote")

    services = detail.services
    procurement, capital = services.procurement_lots, services.capital_lots
    labour, labour_price = services.service_volume, services.service_price
    compensation, depreciation = services.compensation_ticks, services.depreciation_lots
    if procurement + capital != row.public:
        raise ValueError(f"{period}: public procurement and investment identity does not balance")
    if any(lots < 0 for lots in (
            procurement, capital, labour, depreciation, row.investment, detail.setup)):
        raise ValueError(f"{period}: negative public, private investment or setup quantity")
    if not isclose(labour * labour_price, compensation):
        raise ValueError(f"{period}: government labour does not reconcile to compensation")
    if depreciation * row.quote != services.depreciation_ticks:
        raise ValueError(f"{period}: government depreciation does not reconcile to replacement cost")

    net_output = row.produced - detail.setup
    used = row.purchases + row.investment + row.public
    inventory = net_output - used if previous is None else row.inventory - previous.inventory
    if net_output != used + inventory:
        raise ValueError(f"{period}: expenditure identity does not balance")

    domestic = row.purchases - exports
    regions = detail.market.regions
    if any(region.occupied < 0 for region in regions):
        raise ValueError(f"{period}: negative occupied shelter")
    lines = (
        (_Line(row.price, domestic * row.conversion, domestic * row.quote),),
        (_Line(trade.import_quote, imports),),
        tuple(_Line(region.rent, region.occupied) for region in regions),
        (_Line(row.quote, procurement),),
        (_Line(labour_price, labour, compensation),),
        (_Line(row.quote, depreciation),),
        (_Line(row.quote, row.investment),),
        (_Line(row.quote, capital),),
        (_Line(row.quote, exports),),
        (_Line(trade.import_quote, -imports),),
        (_Line(row.quote, inventory),),
    )
    if any(not isfinite(line.price) or line.price <= 0 or not isfinite(line.quantity)
           for group in lines for line in group):
        raise ValueError(f"{period}: nonpositive or nonfinite price or nonfinite quantity")
    return _Basket(lines, tuple(region.name for region in regions))


def _fisher(period, base, prior_at_current, current_at_prior, current):
    if any(not isfinite(value) or value <= 0 for value in (base, prior_at_current, current_at_prior, current)):
        raise ValueError(f"quarter {period}: nonpositive or nonfinite Fisher valuation")
    return current_at_prior / base, current / prior_at_current


def _contribution(prior, prior_at_current, current_at_prior, current, fisher):
    # Statistics Canada's contribution to percentage change, in decimal units.
    denominator = current.output + fisher * prior_at_current.output
    earlier_weight = (current.output / prior.output) / denominator
    later_weight = fisher / denominator
    return Breakdown(*(
        earlier_weight * (c - a) + later_weight * (d - b)
        for a, b, c, d in zip(prior, prior_at_current, current_at_prior, current, strict=True)
    ))


def measure(rows, details):
    """Return chained levels, nominal ticks, and additive GDP growth contributions per row."""
    indices = []
    previous_row = previous = None
    for row, detail in zip(rows, details, strict=True):
        basket = _basket(row, detail, previous_row)
        nominal = basket.values_at(basket)
        if previous is None:
            if any(not isfinite(value) or value <= 0 for value in
                   (nominal.consumption, nominal.output, nominal.business)):
                raise ValueError(f"quarter {row.period}: nonpositive or nonfinite opening valuation")
            current = Volume(nominal.consumption / row.price, nominal.output / row.quote, row.price,
                             nominal.business / row.quote, nominal, Breakdown(*(0 for _ in nominal)))
        else:
            prior = indices[-1]
            before = prior.nominal
            prior_at_current = previous.values_at(basket)
            current_at_prior = basket.values_at(previous)
            c_l, c_p = _fisher(row.period, before.consumption, prior_at_current.consumption,
                              current_at_prior.consumption, nominal.consumption)
            y_l, y_p = _fisher(row.period, before.output, prior_at_current.output,
                              current_at_prior.output, nominal.output)
            b_l, b_p = _fisher(row.period, before.business, prior_at_current.business,
                              current_at_prior.business, nominal.business)
            consumption, output, business = sqrt(c_l * c_p), sqrt(y_l * y_p), sqrt(b_l * b_p)
            contribution = _contribution(before, prior_at_current, current_at_prior, nominal, output)
            price = prior.price * (nominal.consumption / before.consumption) / consumption
            current = Volume(prior.consumption * consumption, prior.output * output, price,
                             prior.business * business, nominal, contribution)
        indices.append(current)
        previous_row, previous = row, basket
    return tuple(indices)
