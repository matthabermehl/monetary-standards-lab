"""Matched synthetic monetary operations with independent mining arithmetic."""

from dataclasses import dataclass
from fractions import Fraction

from .accounts import Activity, Impact, exact
from .physical import Move, Stock, natural


@dataclass(frozen=True, slots=True)
class Window:
    population: int
    start_period: int
    end_period: int
    requested_payments: int
    completed_payments: int
    availability: Fraction
    settlement_terms: str

    def __post_init__(self):
        if (not all(natural(value) for value in (self.population, self.start_period, self.end_period,
                                                self.requested_payments, self.completed_payments))
                or self.end_period < self.start_period or self.completed_payments > self.requested_payments
                or not exact(self.availability) or self.availability > 1 or not self.settlement_terms):
            raise ValueError('invalid monetary service boundary')


@dataclass(frozen=True, slots=True)
class Mining:
    region: str
    subsidy_revenue: Fraction
    fee_revenue: Fraction
    electricity_share: Fraction
    tariff_per_kwh: Fraction
    rigs: int
    watts_per_rig: int
    hours: int
    cooling_multiplier: Fraction = Fraction(1)

    def __post_init__(self):
        if (not self.region or not exact(self.subsidy_revenue) or not exact(self.fee_revenue)
                or not exact(self.electricity_share)
                or self.electricity_share > 1 or not exact(self.tariff_per_kwh, positive=True)
                or not all(natural(value) for value in (self.rigs, self.watts_per_rig, self.hours))
                or not exact(self.cooling_multiplier) or self.cooling_multiplier < 1):
            raise ValueError('invalid mining power and tariff inputs')

    @property
    def real_revenue(self):
        return self.subsidy_revenue + self.fee_revenue

    @property
    def budget_wh(self):
        return Fraction(1000 * self.real_revenue * self.electricity_share, self.tariff_per_kwh)

    @property
    def equipment_wh(self):
        return self.rigs * self.watts_per_rig * self.hours * self.cooling_multiplier

    def activity(self):
        if self.equipment_wh != self.budget_wh:
            raise ValueError('mining power budget and equipment hours disagree')
        return Activity('mining', self.region, 'mining', self.budget_wh)


@dataclass(frozen=True, slots=True)
class Hardware:
    key: str
    region: str
    disposal_region: str
    opening: int
    purchased: int
    retired: int
    closing: int
    grams_each: int
    manufacturing_wh_each: int
    material: str = 'electronics'

    def __post_init__(self):
        if (not self.key or not self.region or not self.disposal_region or not self.material
                or not natural(self.grams_each, positive=True)
                or not all(natural(value) for value in (self.opening, self.purchased, self.retired, self.closing,
                                                        self.manufacturing_wh_each))
                or self.opening + self.purchased != self.retired + self.closing):
            raise ValueError('unbalanced infrastructure hardware turnover')

    def activity(self):
        return Activity(self.key, self.region, 'hardware', self.purchased * self.manufacturing_wh_each,
                        Impact(virgin_equivalent_grams=self.purchased * self.grams_each,
                               discarded_grams=self.retired * self.grams_each))

    def physical(self, window):
        bought, retired = self.purchased * self.grams_each, self.retired * self.grams_each
        opening = (Stock(self.region, 'raw', self.material, bought),
                   Stock(self.region, 'equipment', self.material, self.opening * self.grams_each))
        moves = []
        if bought:
            moves.append(Move(f'{self.key}:equipment', window.start_period, self.region, self.region,
                              'raw', 'equipment', self.material, bought))
        if retired:
            moves.append(Move(f'{self.key}:retirement', window.end_period, self.region, self.region,
                              'equipment', 'discarded', self.material, retired))
            if self.region != self.disposal_region:
                moves.append(Move(f'{self.key}:waste-shipment', window.end_period, self.region, self.disposal_region,
                                  'discarded', 'discarded', self.material, retired))
            moves.append(Move(f'{self.key}:waste-disposal', window.end_period, self.disposal_region,
                              self.disposal_region, 'discarded', 'landfill', self.material, retired))
        return opening, tuple(moves), Stock(self.region, 'equipment', self.material, self.closing * self.grams_each)


@dataclass(frozen=True, slots=True)
class Infrastructure:
    regime: str
    window: Window
    common: tuple[Activity, ...]
    payment: tuple[Activity, ...]
    hardware: tuple[Hardware, ...]
    mining: Mining | None = None

    def __post_init__(self):
        expected = {'nodes', 'custody', 'layer-two'} if self.regime == 'bitcoin' else {
            'settlement', 'cash', 'terminals', 'processing', 'custody'}
        if (self.regime not in ('bitcoin', 'fiat')
                or (self.regime == 'bitcoin') != isinstance(self.mining, Mining)
                or {row.stage for row in self.payment} != expected or len(self.payment) != len(expected)
                or not self.hardware or {row.stage for row in self.common} != {'common banking'}):
            raise ValueError('incomplete monetary infrastructure coverage')
        if self.window.start_period == 0:
            raise ValueError('infrastructure needs a positive opening period')
        if self.mining is not None and self.mining.rigs > sum(
                row.opening + row.purchased for row in self.hardware if row.region == self.mining.region):
            raise ValueError('mining rigs exceed documented hardware')

    def activities(self):
        active = self.common + self.payment + tuple(row.activity() for row in self.hardware)
        if self.mining is not None:
            active += (self.mining.activity(),)
        return active
