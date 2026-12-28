"""Immutable fixture inputs for the finite producer menu."""

from dataclasses import dataclass
from fractions import Fraction

from lab.country import HOUSEHOLDS, QuarterReport
from lab.durables.model import positive, whole
from lab.state import Unit

UNIT = Unit('LAB', 'currency', 1)
REGION = 'country'
REPAIR_WAGE_PER_HOUR = 10


def probability(value):
    if type(value) not in (int, Fraction) or not 0 <= value <= 1:
        raise ValueError('probability must be exact and between zero and one')
    return Fraction(value)


@dataclass(frozen=True, slots=True)
class Design:
    name: str
    unit_ticks: int
    failure: Fraction
    repair_ticks: int
    repair_hours: int
    goods: int
    energy_wh: int
    tooling_ticks: int = 0

    def __post_init__(self):
        positive(unit_cost=self.unit_ticks, repair_cost=self.repair_ticks, repair_hours=self.repair_hours,
                 goods=self.goods)
        whole(energy=self.energy_wh, tooling=self.tooling_ticks)
        probability(self.failure)
        if type(self.name) is not str or not self.name.strip() or self.repair_ticks < self.repair_hours * REPAIR_WAGE_PER_HOUR:
            raise ValueError('design needs an identity and enough repair cost to pay its labour')


@dataclass(frozen=True, slots=True)
class Offer:
    design: Design
    price_ticks: int
    parts_margin_ticks: int = 0
    warranty: bool = True
    independent_access: bool = True
    evade: bool = False

    def __post_init__(self):
        positive(price=self.price_ticks)
        whole(parts_margin=self.parts_margin_ticks)
        if (not isinstance(self.design, Design)
                or not all(type(value) is bool for value in (self.warranty, self.independent_access, self.evade))
                or self.evade and not self.warranty):
            raise ValueError('invalid service or warranty terms')

    @property
    def repair_price_ticks(self):
        return self.design.repair_ticks + self.parts_margin_ticks


@dataclass(frozen=True, slots=True)
class Brand:
    brand: int
    parent: int
    offers: tuple[Offer, ...]
    capacity: int
    entry_ticks: int = 0

    def __post_init__(self):
        positive(brand=self.brand, parent=self.parent, capacity=self.capacity)
        whole(entry=self.entry_ticks)
        if (type(self.offers) is not tuple or not self.offers or not all(isinstance(row, Offer) for row in self.offers)
                or len(set(self.offers)) != len(self.offers)):
            raise ValueError('brand needs a finite, unique menu')


@dataclass(frozen=True, slots=True)
class Buyer:
    actor: int
    cash_ticks: int
    outside_ticks: int
    cycles: int = 2
    informed_at: int | None = 1
    likes_brand: int | None = None
    preference_ticks: int = 0

    def __post_init__(self):
        positive(actor=self.actor)
        whole(cash=self.cash_ticks, outside=self.outside_ticks, cycles=self.cycles, loyalty=self.preference_ticks)
        if self.informed_at is not None:
            whole(information_date=self.informed_at)
        if self.likes_brand is not None:
            positive(preferred_brand=self.likes_brand)


@dataclass(frozen=True, slots=True)
class Resources:
    goods: int
    production_slots: int
    parts: int
    independent_hours: int
    authorized_hours: int
    basket_ticks: int = 400
    dated_country_quarter: int | None = None

    def __post_init__(self):
        whole(goods=self.goods, production=self.production_slots, parts=self.parts,
              independent=self.independent_hours, authorized=self.authorized_hours)
        positive(basket=self.basket_ticks)
        if self.dated_country_quarter is not None:
            whole(country_quarter=self.dated_country_quarter)

    @classmethod
    def from_country(cls, report: QuarterReport, *, parts: int, available_workers: int):
        """Limit an adjacent decision by dated F04 stock and uncommitted workers."""
        whole(available_workers=available_workers)
        committed = len(report.factory.employed) + int(report.housing_worker is not None)
        if not committed <= available_workers <= len(HOUSEHOLDS):
            raise ValueError('declared workforce does not cover dated country commitments')
        available = available_workers - committed
        if report.transaction_cpi_ticks is None:
            raise ValueError('country report has no observed basket price')
        return cls(report.factory.inventory_close, available, parts, available, 0,
                   report.transaction_cpi_ticks, report.quarter)


@dataclass(frozen=True, slots=True)
class Rules:
    enforce: bool = True
    require_warranty: bool = False
    require_independent_access: bool = False
    penalty_ticks: int = 80
    escrow_ticks: int = 60
    escrow_hurdle: Fraction = Fraction(0)
    expected_repair_availability: Fraction = Fraction(1)
    closed_network_cost_ticks: int = 40
    disclosure_cost_ticks: int = 0
    guarantor_insolvent: bool = False

    def __post_init__(self):
        whole(penalty=self.penalty_ticks, escrow=self.escrow_ticks, closed_network=self.closed_network_cost_ticks,
              disclosure=self.disclosure_cost_ticks)
        probability(self.escrow_hurdle)
        probability(self.expected_repair_availability)
        if not all(type(value) is bool for value in
                   (self.enforce, self.require_warranty, self.require_independent_access, self.guarantor_insolvent)):
            raise ValueError('invalid market rules')


@dataclass(frozen=True, slots=True)
class Fixture:
    brands: tuple[Brand, ...]
    buyers: tuple[Buyer, ...]
    parent_cash: tuple[tuple[int, int], ...]
    resources: Resources
    rules: Rules = Rules()
    guarantor_cash_ticks: int = 0
    faults: tuple[int, ...] = ()
    failed_parents: tuple[int, ...] = ()
    sale_period: int = 1

    def __post_init__(self):
        whole(guarantor=self.guarantor_cash_ticks)
        positive(sale_period=self.sale_period)
        if self.sale_period >= 2**32 - 1:
            raise ValueError('product service date exceeds clock')
        if (not isinstance(self.resources, Resources) or not isinstance(self.rules, Rules)
                or type(self.brands) is not tuple or not all(isinstance(row, Brand) for row in self.brands)
                or type(self.buyers) is not tuple or not all(isinstance(row, Buyer) for row in self.buyers)
                or type(self.parent_cash) is not tuple or any(
                    type(row) is not tuple or len(row) != 2 for row in self.parent_cash)
                or type(self.faults) is not tuple or type(self.failed_parents) is not tuple):
            raise ValueError('fixture requires immutable dated records')
        parents = dict(self.parent_cash)
        for actor, ticks in self.parent_cash:
            positive(parent=actor)
            whole(cash=ticks)
        actors = {row.actor for row in self.buyers}
        brands = {row.brand for row in self.brands}
        if (len(actors) != len(self.buyers) or len(brands) != len(self.brands)
                or len(parents) != len(self.parent_cash) or actors.intersection(parents)
                or {row.parent for row in self.brands} != parents.keys()
                or any(row.likes_brand is not None and row.likes_brand not in brands for row in self.buyers)
                or not set(self.faults) <= actors or len(set(self.faults)) != len(self.faults)
                or not set(self.failed_parents) <= parents.keys()
                or len(set(self.failed_parents)) != len(self.failed_parents)):
            raise ValueError('inconsistent buyer, parent or brand chart')
        dated = self.resources.dated_country_quarter
        if dated is not None and dated >= self.sale_period:
            raise ValueError('country resources must be from a prior quarter')
