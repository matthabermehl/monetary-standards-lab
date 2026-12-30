"""Chain Fisher accounts for the housing model's settled quarterly ledger."""
from dataclasses import dataclass
from math import isfinite, sqrt


@dataclass(frozen=True, slots=True)
class Volume:
    consumption: float
    output: float
    price: float
    business: float


@dataclass(frozen=True, slots=True)
class _Basket:
    goods_price: float
    lot_price: int
    rent: tuple[float, ...]
    household_goods: float
    final_goods: float
    other_lots: int
    occupied: tuple[int, ...]

    def values_at(self, prices):
        shelter = sum(rent * lots for rent, lots in zip(prices.rent, self.occupied, strict=True))
        consumption = prices.goods_price * self.household_goods + shelter
        business = prices.goods_price * self.final_goods + prices.lot_price * self.other_lots
        return consumption, business + shelter, business


def _basket(row, detail, previous):
    if row.quote <= 0 or not isfinite(row.conversion) or row.conversion <= 0:
        raise ValueError(f"quarter {row.period}: invalid goods price or conversion")
    if not 0 <= detail.exports <= row.high:
        raise ValueError(f"quarter {row.period}: exports exceed eligible delivered purchases")
    if detail.setup < 0 or detail.imports < 0:
        raise ValueError(f"quarter {row.period}: negative setup or imports")

    # With no preceding stock, the opening flow balance supplies the inventory entry.
    net_output = row.produced - detail.setup
    used = row.purchases + row.investment + row.public
    inventory = net_output - used if previous is None else row.inventory - previous.inventory
    if net_output != used + inventory:
        raise ValueError(f"quarter {row.period}: expenditure identity does not balance")

    domestic = row.purchases - detail.exports + detail.imports
    # Imports enter C but leave GDP. Exports receive the same quality conversion as C.
    final_goods = domestic + detail.exports - detail.imports
    regions = detail.market.regions
    if any(not isfinite(region.rent) or region.rent <= 0 or region.occupied < 0 for region in regions):
        raise ValueError(f"quarter {row.period}: invalid occupied shelter basket")
    return _Basket(row.price, row.quote, tuple(region.rent for region in regions),
                   domestic * row.conversion, final_goods * row.conversion,
                   row.investment + row.public + inventory,
                   tuple(region.occupied for region in regions))


def measure(rows, details):
    """Return growing-fit-compatible consumption, GDP, price and business-output levels."""
    indices = []
    previous_row = previous = previous_values = None
    for row, detail in zip(rows, details, strict=True):
        basket = _basket(row, detail, previous_row)
        current_values = basket.values_at(basket)
        if previous is None:
            if any(not isfinite(value) or value <= 0 for value in current_values):
                raise ValueError(f"quarter {row.period}: nonpositive or nonfinite opening valuation")
            c, y, business = current_values
            current = Volume(c / row.price, y / row.quote, row.price, business / row.quote)
        else:
            factors = []
            prior_at_current = previous.values_at(basket)
            current_at_prior = basket.values_at(previous)
            for a, b, c, d in zip(previous_values, prior_at_current, current_at_prior, current_values,
                                  strict=True):
                if any(not isfinite(value) or value <= 0 for value in (a, b, c, d)):
                    raise ValueError(f"quarter {row.period}: nonpositive or nonfinite Fisher valuation")
                factors.append(sqrt((c / a) * (d / b)))
            consumption, output, business = factors
            # Fisher factor reversal gives the consumption price change from
            # the nominal change and the chained volume relative.
            prior = indices[-1]
            price = prior.price * (current_values[0] / previous_values[0]) / consumption
            current = Volume(prior.consumption * consumption, prior.output * output, price,
                             prior.business * business)
        indices.append(current)
        previous_row, previous, previous_values = row, basket, current_values
    return tuple(indices)
