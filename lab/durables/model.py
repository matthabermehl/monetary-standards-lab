"""Immutable input and output records for the synthetic durable market."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


def whole(**values: int) -> None:
    if any(type(value) is not int or value < 0 for value in values.values()):
        raise ValueError("quantities, dates and ticks must be nonnegative integers")


def positive(**values: int) -> None:
    whole(**values)
    if not all(values.values()):
        raise ValueError("capacities and IDs must be positive")


@dataclass(frozen=True)
class Component:
    name: str
    age: int = 0
    cycles: int = 0
    failed: bool = False
    age_rate: Fraction = Fraction(0)
    wear_rate: Fraction = Fraction(0)

    def __post_init__(self):
        whole(age=self.age, cycles=self.cycles)
        if not self.name or any(type(rate) not in (int, Fraction) or rate < 0
                                for rate in (self.age_rate, self.wear_rate)):
            raise ValueError("component name and nonnegative rational rates are required")

    def hazard(self, exposure_cycles: int) -> Fraction:
        return self.age * self.age_rate + exposure_cycles * self.wear_rate


@dataclass(frozen=True)
class Warranty:
    payer: int
    through: int

    def __post_init__(self):
        positive(payer=self.payer)
        whole(through=self.through)


@dataclass(frozen=True)
class Machine:
    serial: int
    owner: int
    user: int | None
    region: str
    model: str
    vintage: int
    capacity_cycles: int
    components: tuple[Component, ...]
    cycles: int = 0
    parts_through: int | None = None
    warranty: Warranty | None = None
    energy_wh_per_cycle: int = 0
    minutes_per_cycle: int = 0
    repair_since: int | None = None
    retired_at: int | None = None
    commissioned: bool = False

    def __post_init__(self):
        positive(serial=self.serial, owner=self.owner, capacity=self.capacity_cycles)
        whole(vintage=self.vintage, cycles=self.cycles, energy=self.energy_wh_per_cycle,
              minutes=self.minutes_per_cycle)
        if self.user is not None:
            positive(user=self.user)
        for date in (self.parts_through, self.repair_since, self.retired_at):
            if date is not None and (type(date) is not int or date < self.vintage):
                raise ValueError("machine dates cannot precede vintage")
        names = [part.name for part in self.components]
        if not self.region or not self.model or not names or len(set(names)) != len(names):
            raise ValueError("machine requires region, model and uniquely named components")
        if (any(part.cycles > self.cycles for part in self.components)
                or sum(part.failed for part in self.components) > 1):
            raise ValueError("invalid wear or multiple faults outside the single-fault model")
        if self.retired_at is not None and (self.user is not None or self.repair_since is not None):
            raise ValueError("a retired machine cannot have a user or repair request")
        if self.repair_since is not None and self.failed_part is None:
            raise ValueError("only a failed machine can have a repair request")

    @property
    def failed_part(self) -> str | None:
        return next((part.name for part in self.components if part.failed), None)


@dataclass(frozen=True)
class RepairOffer:
    region: str
    component: str
    provider: int
    price_ticks: int
    parts: int
    ready_at: int = 0
    manufacturer_supply: bool = False

    def __post_init__(self):
        positive(provider=self.provider)
        whole(price=self.price_ticks, parts=self.parts, date=self.ready_at)
        if not self.region or not self.component:
            raise ValueError("repair requires region and component")


@dataclass(frozen=True)
class SaleOffer:
    serial: int
    price_ticks: int
    ready_at: int = 0

    def __post_init__(self):
        positive(serial=self.serial)
        whole(price=self.price_ticks, date=self.ready_at)


@dataclass(frozen=True)
class AccessOffer:
    region: str
    kind: Literal["rent", "share"]
    provider: int
    price_ticks: int
    slots: int
    capacity_cycles: int
    energy_wh_per_cycle: int = 0
    minutes_per_cycle: int = 0
    trips: int = 0
    ready_at: int = 0

    def __post_init__(self):
        positive(provider=self.provider, capacity=self.capacity_cycles)
        whole(price=self.price_ticks, slots=self.slots, energy=self.energy_wh_per_cycle,
              minutes=self.minutes_per_cycle, trips=self.trips, date=self.ready_at)
        if not self.region or self.kind not in ("rent", "share"):
            raise ValueError("access requires region and a rent or share offer")


@dataclass(frozen=True)
class Market:
    repairs: tuple[RepairOffer, ...] = ()
    technician_slots: tuple[tuple[str, int], ...] = ()
    sales: tuple[SaleOffer, ...] = ()
    access: tuple[AccessOffer, ...] = ()
    insolvent_warrantors: tuple[int, ...] = ()


Action = Literal["keep", "repair", "wait", "buy", "upgrade", "rent", "share", "forgo", "retire"]


@dataclass(frozen=True)
class Plan:
    actor: int
    region: str
    requested_cycles: int
    action: Action
    serial: int | None = None
    exposure_cycles: int | None = None
    substitute: Literal["rent", "share"] | None = None

    def __post_init__(self):
        positive(actor=self.actor)
        whole(requested=self.requested_cycles)
        if self.exposure_cycles is not None:
            whole(exposure=self.exposure_cycles)
        if not self.region or self.action not in (
            "keep", "repair", "wait", "buy", "upgrade", "rent", "share", "forgo", "retire"
        ):
            raise ValueError("plan requires a region and an allowed action")
        if self.action in ("buy", "upgrade", "repair", "retire"):
            positive(serial=self.serial)
        elif self.serial is not None:
            raise ValueError("this action does not accept a machine serial")
        if self.substitute not in (None, "rent", "share"):
            raise ValueError("unknown substitute")


@dataclass(frozen=True)
class Payment:
    payer: int
    recipient: int
    ticks: int
    purpose: str
    serial: int | None


@dataclass(frozen=True)
class Event:
    serial: int
    kind: str
    actor: int
    previous_owner: int | None = None
    component: str | None = None


@dataclass(frozen=True)
class Delivery:
    actor: int
    requested_cycles: int
    delivered_cycles: int
    kilograms_per_cycle: int
    action_result: str
    service_source: str | None
    service_reason: str
    serial: int | None
    warranty_status: str | None = None
    repair_wait_quarters: int | None = None
    energy_wh: int = 0
    user_minutes: int = 0
    trips: int = 0

    @property
    def requested_kg(self) -> int:
        return self.requested_cycles * self.kilograms_per_cycle

    @property
    def delivered_kg(self) -> int:
        return self.delivered_cycles * self.kilograms_per_cycle

    @property
    def unmet_kg(self) -> int:
        return (self.requested_cycles - self.delivered_cycles) * self.kilograms_per_cycle

    @property
    def without_access(self) -> bool:
        return self.requested_cycles > 0 and self.delivered_cycles == 0


@dataclass(frozen=True)
class Quarter:
    period: int
    machines: tuple[Machine, ...]
    balances: tuple[tuple[int, int], ...]
    outcomes: tuple[Delivery, ...]
    payments: tuple[Payment, ...]
    events: tuple[Event, ...]
    remaining_market: Market
