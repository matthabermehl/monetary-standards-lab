"""Quarterly regional housing stocks and quotes in physical lots and nominal ticks."""

from dataclasses import dataclass, replace
from fractions import Fraction
from math import exp, isfinite

from studies.fit.network.allocation import split


REGIONS = ("Vancouver", "Toronto", "Rest of Canada")
_STOCK_WEIGHTS = (70, 170, 760)
# Relative starting capacity per opening lot is .8, .9 and 1, respectively.
_START_WEIGHTS = (560, 1530, 7600)
_LAND_PREMIUM = (1.50, 1.30, .85)
_NEUTRAL_RATE = .04


@dataclass(frozen=True, slots=True)
class Region:
    name: str
    land_units: int
    opening_households: int
    land_premium: float
    stock: int
    pending: int
    households: int
    structure_price: int
    land_value: int
    rent: int
    factor: float = 1.
    bid: float = 0.
    pressure: float = 0.
    land_adjustment: float = 0.
    rent_adjustment: float = 0.

    @property
    def occupied(self):
        return min(self.households, self.stock)

    @property
    def vacant(self):
        return self.stock - self.occupied

    @property
    def shortage(self):
        return self.households - self.occupied

    @property
    def land_price(self):
        return round(Fraction(self.land_value, max(1, self.land_units, self.stock)))

    @property
    def price(self):
        return self.structure_price + self.land_price

    @property
    def value(self):
        land = round(Fraction(self.land_value * self.stock, max(1, self.land_units, self.stock)))
        return self.structure_price * self.stock + land


@dataclass(frozen=True, slots=True)
class Market:
    regions: tuple[Region, Region, Region]
    land_ratio: float

    @property
    def stock(self):
        return sum(region.stock for region in self.regions)

    @property
    def pending(self):
        return sum(region.pending for region in self.regions)

    @property
    def occupied(self):
        return sum(region.occupied for region in self.regions)

    @property
    def value(self):
        return sum(region.value for region in self.regions)

    @property
    def price(self):
        return round(Fraction(self.value, self.stock)) if self.stock else self.regions[0].structure_price

    @property
    def rent(self):
        let = self.occupied
        paid_at_quoted_rates = sum(region.rent * region.occupied for region in self.regions)
        return round(Fraction(paid_at_quoted_rates, let)) if let else 0

    @property
    def factor(self):
        return sum(weight * region.factor for weight, region in zip(_START_WEIGHTS, self.regions, strict=True)
                   ) / sum(_START_WEIGHTS)


def _amount(value):
    return type(value) is int and value >= 0


def _real(value):
    return type(value) in (int, float) and isfinite(value)


def _vector(values):
    return len(values) == len(REGIONS) and all(_real(value) for value in values)


def _clip(value, low, high):
    return min(high, max(low, value))


def _marks(region, quote, ratio):
    land_share = ratio / (1 + ratio)
    structure = max(1, round(quote / (1 + ratio)))
    land_per_base_lot = quote * land_share * region.land_premium
    land = round(region.land_units * land_per_base_lot * exp(region.land_adjustment))
    # Anchor the rent level to local opening costs. Clear real rent pressure
    # separately from current land asset values.
    rent_reference = .01 * (quote / (1 + ratio) + land_per_base_lot)
    rent = max(1, round(rent_reference * exp(region.rent_adjustment)))
    return replace(region, structure_price=structure, land_value=land, rent=rent)


def opening(stock, quote, *, vacancy, land_ratio):
    """Allocate completed opening lots and quote national land / structure value."""
    if not _amount(stock) or not _amount(quote) or quote == 0:
        raise ValueError("opening stock and quote must be nonnegative lots and positive ticks")
    if not _vector(vacancy) or any(not 0 <= value <= 1 for value in vacancy):
        raise ValueError("expected three opening vacancy fractions between zero and one")
    if not _real(land_ratio) or land_ratio < 0:
        raise ValueError("expected a finite nonnegative opening land to structure ratio")

    stocks = split(stock, _STOCK_WEIGHTS)
    mean_premium = sum(weight * premium for weight, premium in zip(stocks, _LAND_PREMIUM)) / max(1, stock)
    regions = []
    for name, lots, vacant, premium in zip(REGIONS, stocks, vacancy, _LAND_PREMIUM, strict=True):
        needs = lots - round(lots * Fraction(vacant))
        relative_premium = premium / mean_premium if stock else 1.
        region = Region(name, lots, needs, relative_premium, lots, 0, needs, 0, 0, 0)
        regions.append(_marks(region, quote, land_ratio))
    return Market(tuple(regions), land_ratio)


def step(prior, *, installed, worn, quote, rate, households, bids):
    """Close one quarter; current starts and bids enter their queues for next quarter."""
    if not _amount(installed) or not _amount(worn) or not _amount(quote) or quote == 0:
        raise ValueError("starts, wear and quote must be nonnegative lots and positive ticks")
    if not _real(rate):
        raise ValueError("expected a finite annual rate")
    if not _vector(households) or any(value < 0 for value in households):
        raise ValueError("expected three nonnegative household indices")
    if not _vector(bids):
        raise ValueError("expected three signed finite funded bid fractions")

    # Opening projects complete before service. Remove worn lots from the
    # older stock first, and from the maturing stock only for excess wear.
    completed = tuple(region.stock for region in prior.regions)
    maturing = tuple(region.pending for region in prior.regions)
    if worn > sum(completed) + sum(maturing):
        raise ValueError("wear exceeds physical opening lots")
    old_wear = min(worn, sum(completed))
    retirements = split(old_wear, completed)
    maturing_wear = split(worn - old_wear, maturing)
    starts = split(installed, tuple(round(weight * region.factor * 1_000)
                                   for weight, region in zip(_START_WEIGHTS, prior.regions, strict=True)))

    rate_gap = _clip(rate - _NEUTRAL_RATE, -.08, .14)
    regions = []
    for region, new, lost, lost_maturing, started, index, bid in zip(
            prior.regions, maturing, retirements, maturing_wear, starts, households, bids, strict=True):
        stock = region.stock + new - lost - lost_maturing
        needs = round(region.opening_households * Fraction(index))
        target = round(Fraction(region.opening_households * stock, max(1, region.land_units)))
        denominator = max(1, region.land_units, stock)
        tightness = _clip(needs - target, -denominator, denominator) / denominator

        # Only previously financed net bids move the market. Higher carrying
        # rates and plentiful shelter soften the asset-price impact of bids.
        pressure = _clip(.65 * region.pressure + region.bid, -.06, .06)
        bid_impact = pressure * _clip(1 + 2 * tightness - 3 * rate_gap, .5, 1.5)
        land_target = _clip(3 * tightness - 4 * rate_gap + 8 * bid_impact, -.8, .9)
        rent_target = _clip(2.5 * tightness, -.45, .45)
        factor = _clip(exp(3 * tightness - 4 * rate_gap + 4 * bid_impact), .4, 2.)
        updated = replace(
            region, stock=stock, pending=started, households=needs,
            factor=factor, bid=bid, pressure=pressure,
            land_adjustment=.6 * region.land_adjustment + .4 * land_target,
            rent_adjustment=.6 * region.rent_adjustment + .4 * rent_target,
        )
        regions.append(_marks(updated, quote, prior.land_ratio))
    return Market(tuple(regions), prior.land_ratio)
