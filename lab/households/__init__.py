"""Quarterly household budgets, local housing options and exact service hardship."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from fractions import Fraction

from evidence.population import SampledHousehold
from lab.workout import Estate


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"invalid {name}")


def _nonnegative(value, name):
    if type(value) not in (int, Fraction) or value < 0:
        raise ValueError(f"invalid {name}")


def _name(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"invalid {name}")


@dataclass(frozen=True, slots=True)
class Need:
    service: str
    quantity: int
    unit_price_ticks: int
    weight: Fraction
    available: int | None = None

    def __post_init__(self):
        _name(self.service, "service")
        _integer(self.quantity, "reference quantity", 1)
        _integer(self.unit_price_ticks, "reference unit price", 1)
        _nonnegative(self.weight, "need weight")
        if self.available is not None:
            _integer(self.available, "available quantity")
            if self.service == "housing":
                raise ValueError("housing availability belongs to housing offers")


@dataclass(frozen=True, slots=True)
class Basket:
    region: str
    people: int
    needs: tuple[Need, ...]

    def __post_init__(self):
        _name(self.region, "region")
        _integer(self.people, "people", 1)
        if not isinstance(self.needs, tuple):
            raise ValueError("needs must be an ordered tuple")
        services = {need.service for need in self.needs}
        if len(services) != len(self.needs) or "housing" not in services:
            raise ValueError("basket requires unique services including housing")
        if sum(need.weight for need in self.needs) != 1:
            raise ValueError("need weights must sum to one")

    @property
    def reference_ticks(self):
        return sum(need.quantity * need.unit_price_ticks for need in self.needs)

    @property
    def nonhousing_reference_ticks(self):
        return sum(need.quantity * need.unit_price_ticks for need in self.needs
                   if need.service != "housing")


@dataclass(frozen=True, slots=True)
class Housing:
    kind: str
    quantity: int
    cost_ticks: int = 0

    def __post_init__(self):
        if self.kind not in ("owner", "rental", "temporary"):
            raise ValueError("invalid housing kind")
        _integer(self.quantity, "housing quantity", 1)
        _integer(self.cost_ticks, "housing cost")


@dataclass(frozen=True, slots=True)
class Move:
    housing: Housing
    ready_at: int


@dataclass(frozen=True, slots=True)
class Household:
    household_id: int
    people: int
    region: str
    liquid_ticks: int
    housing: Housing | None = None
    rental_requested_at: int | None = None
    move: Move | None = None
    last_quarter: int | None = None

    def __post_init__(self):
        _integer(self.household_id, "household ID", 1)
        _integer(self.people, "people", 1)
        _name(self.region, "region")
        _integer(self.liquid_ticks, "liquid balance")
        if self.housing is not None and self.housing.kind == "temporary":
            raise ValueError("temporary housing is a quarter-specific fallback")
        if self.rental_requested_at is not None:
            _integer(self.rental_requested_at, "rental request date")
            if self.housing is not None:
                raise ValueError("housing and an open rental request are mutually exclusive")
        if self.move is not None:
            _integer(self.move.ready_at, "move completion date")
            if (self.move.housing.kind != "rental" or self.rental_requested_at is None
                    or self.move.ready_at <= self.rental_requested_at):
                raise ValueError("move requires an earlier rental request")
        if self.last_quarter is not None:
            _integer(self.last_quarter, "last budget quarter")

    @classmethod
    def from_profile(cls, sample: SampledHousehold, *, people: int, region: str,
                     housing: Housing | None = None):
        """Use C03's actor ID and cleared buffer. Location and housing are scenario inputs."""
        tenure_for_kind = {"owner": "owner", "rental": "renter"}
        if sample.representation_weight != 1:
            raise ValueError("household budgets require unit-weight sampled actors")
        if housing is not None and sample.household.tenure != tenure_for_kind.get(housing.kind):
            raise ValueError("opening housing contradicts the sampled tenure")
        return cls(sample.household_id, people, region, sample.household.liquid_buffer_ticks, housing)


@dataclass(frozen=True, slots=True)
class Work:
    paid_hours: int | Fraction
    hourly_take_home_ticks: int | Fraction

    def __post_init__(self):
        _nonnegative(self.paid_hours, "paid work hours")
        _nonnegative(self.hourly_take_home_ticks, "take-home wage")
        if self.paid_hours and not self.hourly_take_home_ticks:
            raise ValueError("paid hours require a positive wage")
        if Fraction(self.paid_hours * self.hourly_take_home_ticks).denominator != 1:
            raise ValueError("cleared earnings must be whole ticks")

    @property
    def earnings_ticks(self):
        return int(self.paid_hours * self.hourly_take_home_ticks)

    def hours_for(self, ticks: int) -> Fraction | None:
        if self.hourly_take_home_ticks == 0:
            return None
        return Fraction(ticks) / self.hourly_take_home_ticks


@dataclass(frozen=True, slots=True)
class Budget:
    state: Household
    basket: Basket
    work: Work
    protected_share: Fraction = Fraction(1)
    transfers_ticks: int = 0

    def __post_init__(self):
        if (self.basket.region, self.basket.people) != (self.state.region, self.state.people):
            raise ValueError("basket must match household region and size")
        _nonnegative(self.protected_share, "protected share")
        if self.protected_share > 1:
            raise ValueError("protected share must be at most one")
        _integer(self.transfers_ticks, "cleared transfers")

    @property
    def cash_ticks(self):
        return self.state.liquid_ticks + self.work.earnings_ticks + self.transfers_ticks

    @property
    def protected_ticks(self):
        """Legal threshold in ticks, rounded down before limiting creditor collections."""
        return int(self.basket.reference_ticks * self.protected_share)

    @property
    def creditor_capacity_ticks(self):
        return max(0, self.cash_ticks - self.protected_ticks)


@dataclass(frozen=True, slots=True)
class Plan:
    budget: Budget
    claim_paid_ticks: int = 0
    seek_rental: bool = False
    estate: Estate | None = None
    fallback: Housing | None = None

    def __post_init__(self):
        _integer(self.claim_paid_ticks, "cleared claim payment")
        if self.claim_paid_ticks > self.budget.creditor_capacity_ticks:
            raise ValueError("claim payment exceeds unprotected cash")
        if type(self.seek_rental) is not bool:
            raise ValueError("rental search decision must be boolean")
        if self.fallback is not None and self.fallback.kind != "temporary":
            raise ValueError("fallback must be temporary housing")
        if self.estate is not None and self.estate.borrower_id != self.budget.state.household_id:
            raise ValueError("estate belongs to a different household")


@dataclass(frozen=True, slots=True)
class RentalOffer:
    region: str
    housing: Housing
    slots: int
    move_cost_ticks: int = 0
    move_delay: int = 0

    def __post_init__(self):
        _name(self.region, "rental region")
        if self.housing.kind != "rental":
            raise ValueError("rental offer requires rental housing")
        _integer(self.slots, "available rental slots")
        _integer(self.move_cost_ticks, "moving cost")
        _integer(self.move_delay, "moving delay")


@dataclass(frozen=True, slots=True)
class Delivery:
    service: str
    required: int
    quantity: int
    paid_ticks: int
    reason: str

    @property
    def shortfall(self) -> Fraction:
        return Fraction(self.required - self.quantity, self.required)


@dataclass(frozen=True, slots=True)
class Outcome:
    quarter: int
    state: Household
    budget: Budget
    claim_paid_ticks: int
    housing_reason: str
    rental_wait_quarters: int | None
    move_paid_ticks: int
    displaced: bool
    delivered: tuple[Delivery, ...]

    @property
    def shortfall(self) -> Fraction:
        return sum((need.weight * delivery.shortfall
                    for need, delivery in zip(self.budget.basket.needs, self.delivered)), Fraction(0))

    @property
    def paid_hours(self):
        return self.budget.work.paid_hours

    @property
    def required_hours(self) -> Fraction | None:
        return self.budget.work.hours_for(self.budget.basket.reference_ticks)


def _updated_tenure(plan, quarter):
    state = plan.budget.state
    if state.last_quarter is not None and state.last_quarter + 1 != quarter:
        raise ValueError("household budgets must advance one quarter")
    if state.rental_requested_at is not None and state.rental_requested_at > quarter:
        raise ValueError("future rental request")
    if plan.estate is not None and (plan.estate.quarter > quarter
                                    or (plan.estate.displaced_at is not None
                                        and plan.estate.displaced_at > quarter)):
        raise ValueError("future estate information")
    displaced = (
        plan.estate is not None and plan.estate.displaced_at is not None
        and state.housing is not None and state.housing.kind == "owner"
    )
    if displaced:
        state = replace(state, housing=None, rental_requested_at=plan.estate.displaced_at)
    if (state.housing is not None and state.housing.kind == "rental"
            and state.housing.cost_ticks > _available(plan)):
        # In this benchmark a rental with an unfunded quarterly renewal expires.
        state = replace(state, housing=None, rental_requested_at=quarter)
    if plan.seek_rental and state.housing is None and state.rental_requested_at is None:
        state = replace(state, rental_requested_at=quarter)
    return state, displaced


def _available(plan):
    return plan.budget.cash_ticks - plan.claim_paid_ticks


def _settle(quarter, plan, state, displaced, rental, vacancy):
    cash = _available(plan)
    housing = state.housing
    requested_at = state.rental_requested_at
    wait = None if requested_at is None else quarter - requested_at
    move = state.move
    move_paid = 0
    reason = "no_housing"
    if housing is not None:
        reason = "existing_" + housing.kind
        if housing.cost_ticks > cash:
            reason = "unaffordable_owner_operations"
    elif move is not None and quarter < move.ready_at:
        reason = "moving_delay"
    elif move is not None:
        if cash >= move.housing.cost_ticks:
            housing, reason = move.housing, "rehoused"
        else:
            reason = "unaffordable_rental"
        move = None
        if housing is None:
            # The reserved slot is forfeited. Reapply under a new queue date.
            requested_at = quarter
    elif requested_at is not None:
        if rental is None:
            reason = "no_rental_offer"
        elif not vacancy:
            reason = "rental_queue"
        elif cash < rental.move_cost_ticks + rental.housing.cost_ticks:
            reason = "unaffordable_rental"
        else:
            vacancy -= 1
            cash -= rental.move_cost_ticks
            move_paid = rental.move_cost_ticks
            if rental.move_delay:
                move = Move(rental.housing, quarter + rental.move_delay)
                reason = "moving_delay"
            else:
                housing, reason = rental.housing, "rehoused"
    if housing is not None:
        requested_at = None
    actual_housing = housing if housing is not None and cash >= housing.cost_ticks else None
    housing_status = reason
    if actual_housing is None and plan.fallback is not None:
        if cash >= plan.fallback.cost_ticks:
            actual_housing = plan.fallback
            housing_status = "temporary_housing"
        else:
            housing_status = "unaffordable_temporary"

    housing_paid = 0 if actual_housing is None else actual_housing.cost_ticks
    cash -= housing_paid
    delivered = []
    for need in plan.budget.basket.needs:
        if need.service == "housing":
            quantity = 0 if actual_housing is None else min(need.quantity, actual_housing.quantity)
            delivered.append(Delivery(need.service, need.quantity, quantity, housing_paid,
                                      housing_status))
            continue
        available = need.quantity if need.available is None else min(need.quantity, need.available)
        quantity = min(available, cash // need.unit_price_ticks)
        paid = quantity * need.unit_price_ticks
        cash -= paid
        status = "filled"
        if quantity < available:
            status = "unaffordable"
        elif quantity < need.quantity:
            status = "stockout"
        delivered.append(Delivery(need.service, need.quantity, quantity, paid, status))

    closing = replace(state, housing=housing, liquid_ticks=cash, rental_requested_at=requested_at,
                      move=move, last_quarter=quarter)
    row = Outcome(quarter, closing, plan.budget, plan.claim_paid_ticks, reason, wait,
                  move_paid, displaced, tuple(delivered))
    return row, vacancy


def clear_quarter(quarter: int, plans: Iterable[Plan], rentals: Iterable[RentalOffer] = ()
                  ) -> tuple[Outcome, ...]:
    """Clear a batch against one published vacant-unit offer per region for the quarter."""
    _integer(quarter, "quarter")
    offers = {}
    for rental in rentals:
        if rental.region in offers:
            raise ValueError("duplicate regional rental offer")
        offers[rental.region] = rental
    vacancies = {region: offer.slots for region, offer in offers.items()}
    ordered = []
    seen = set()
    for plan in plans:
        state, displaced = _updated_tenure(plan, quarter)
        if state.household_id in seen:
            raise ValueError("duplicate household budget")
        seen.add(state.household_id)
        priority = quarter if state.rental_requested_at is None else state.rental_requested_at
        ordered.append((priority, state.household_id, plan, state, displaced))

    outcomes = []
    for _, _, plan, state, displaced in sorted(ordered):
        row, vacancies[state.region] = _settle(quarter, plan, state, displaced,
                                               offers.get(state.region), vacancies.get(state.region, 0))
        outcomes.append(row)
    return tuple(sorted(outcomes, key=lambda row: row.state.household_id))


@dataclass(frozen=True, slots=True)
class Hardship:
    person_quarters: int
    shortfall_person_quarters: Fraction
    hardship_person_quarters: int
    undefined_hours_person_quarters: int

    @property
    def mean_shortfall(self) -> Fraction | None:
        if self.person_quarters == 0:
            return None
        return self.shortfall_person_quarters / self.person_quarters


def aggregate_hardship(rows: Iterable[Outcome]) -> Hardship:
    """Count every supplied household-quarter, including households with no paid work."""
    seen = set()
    people = hardship_people = undefined_hours_people = 0
    depth = Fraction(0)
    for row in rows:
        key = row.quarter, row.state.household_id
        if key in seen:
            raise ValueError("duplicate household-quarter in hardship totals")
        seen.add(key)
        count = row.state.people
        people += count
        shortfall = row.shortfall
        depth += count * shortfall
        if shortfall > 0:
            hardship_people += count
        if row.required_hours is None:
            undefined_hours_people += count
    return Hardship(people, depth, hardship_people, undefined_hours_people)
