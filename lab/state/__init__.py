"""Immutable records for one simulation snapshot and its versioned JSON format."""
from dataclasses import asdict, dataclass, fields, is_dataclass
from functools import cache
import json
from pathlib import Path
from types import UnionType
from typing import get_args, get_origin, get_type_hints

SCHEMA_VERSION = 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


@cache
def schema(record_type):
    annotations = get_type_hints(record_type)
    return {field.name: annotations[field.name] for field in fields(record_type)}


def field_value(expected, value, label, *, from_json=False):
    """Check stored types or rebuild a record from the corresponding JSON type."""
    origin = get_origin(expected)
    if origin is UnionType:
        inner, _ = get_args(expected)
        return None if value is None else field_value(inner, value, label, from_json=from_json)
    if origin is tuple:
        item_type, _ = get_args(expected)
        require(type(value) is (list if from_json else tuple), f"{label} must be a tuple record")
        members = (field_value(item_type, item, label, from_json=from_json) for item in value)
        return tuple(members)
    if from_json and is_dataclass(expected):
        names = schema(expected)
        require(type(value) is dict and value.keys() == names.keys(), f"{label} has invalid fields")
        return expected(**{name: field_value(spec, value[name], name, from_json=True)
                           for name, spec in names.items()})
    require(type(value) is expected, f"{label} must be {expected.__name__}")
    if expected is str:
        require(bool(value.strip()), f"{label} cannot be blank")
    return value


class Record:
    __slots__ = ()

    def __post_init__(self):
        for name, expected in schema(type(self)).items():
            field_value(expected, getattr(self, name), name)


@dataclass(frozen=True, slots=True, order=True)
class Period(Record):
    quarter: int

    def __post_init__(self):
        Record.__post_init__(self)
        require(0 <= self.quarter < 2**32, "quarter outside simulation range")


@dataclass(frozen=True, slots=True, order=True)
class Stamp(Record):
    period: Period
    phase: int
    sequence: int

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.phase >= 0 and self.sequence >= 0, "phase and sequence must be nonnegative")


@dataclass(frozen=True, slots=True)
class Unit(Record):
    code: str
    dimension: str
    ticks_per_unit: int

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.ticks_per_unit > 0, "unit scale must be positive")


@dataclass(frozen=True, slots=True)
class Amount(Record):
    ticks: int
    unit: Unit


@dataclass(frozen=True, slots=True)
class Actor(Record):
    actor_id: int
    kind: str
    birth: Period
    region: str
    exit: Period | None = None
    cohort: str | None = None
    initial_group: str | None = None
    household_id: int | None = None

    def __post_init__(self):
        Record.__post_init__(self)
        require(0 < self.actor_id < 2**64, "actor id must be a nonzero unsigned 64-bit integer")
        require(self.exit is None or self.birth <= self.exit, "exit before birth")


@dataclass(frozen=True, slots=True)
class Account(Record):
    account_id: str
    holder: int
    balance: Amount
    restricted_ticks: int = 0
    issuer_or_outside: int | None = None
    instrument: str = "cash"
    seniority: int = 0
    availability: Stamp | None = None

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.balance.unit.dimension == "currency", "account balance must have a currency unit")
        require(0 <= self.restricted_ticks <= max(0, self.balance.ticks),
                "restricted ticks exceed positive account balance")
        require(self.seniority >= 0, "account seniority must be nonnegative")


@dataclass(frozen=True, slots=True)
class Asset(Record):
    asset_id: str
    owner_id: int
    location: str
    capacity: Amount

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.capacity.ticks >= 0 and self.capacity.unit.dimension != "currency",
                "asset capacity requires a nonnegative physical quantity")


@dataclass(frozen=True, slots=True)
class Event(Record):
    event_id: str
    when: Stamp
    kind: str
    actor_id: int
    reason: str
    subject_id: str | None = None


@dataclass(frozen=True, slots=True)
class Order(Record):
    order_id: str
    buyer_id: int
    requested: Amount
    filled: Amount
    residual_reason: str | None = None

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.requested.unit == self.filled.unit, "mixed units in order")
        require(self.requested.ticks > 0 and 0 <= self.filled.ticks <= self.requested.ticks,
                "fill outside requested quantity")
        require(self.filled.ticks == self.requested.ticks or self.residual_reason is not None,
                "unfilled quantity requires a reason")

    @property
    def remaining(self):
        return Amount(self.requested.ticks - self.filled.ticks, self.requested.unit)


@dataclass(frozen=True, slots=True)
class Reservation(Record):
    reservation_id: str
    account_id: str
    order_id: str
    amount: Amount
    opened_at: Stamp
    expires_at: Stamp

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.opened_at < self.expires_at, "invalid reservation interval")
        require(self.amount.ticks > 0 and self.amount.unit.dimension == "currency",
                "reservation requires positive currency ticks")


@dataclass(frozen=True, slots=True)
class Observation(Record):
    observation_id: str
    source_id: str
    observed_period: Period
    available_at: Stamp
    amount: Amount

    def __post_init__(self):
        Record.__post_init__(self)
        require(self.observed_period <= self.available_at.period, "release before observed period")


def by_id(rows, column):
    keyed = {getattr(row, column): row for row in rows}
    require(len(rows) == len(keyed), f"reused {column}")
    return keyed


@dataclass(frozen=True, slots=True)
class Snapshot(Record):
    study: int
    world: int
    branch: str
    as_of: Stamp
    units: tuple[Unit, ...] = ()
    actors: tuple[Actor, ...] = ()
    accounts: tuple[Account, ...] = ()
    events: tuple[Event, ...] = ()
    orders: tuple[Order, ...] = ()
    reservations: tuple[Reservation, ...] = ()
    observations: tuple[Observation, ...] = ()
    assets: tuple[Asset, ...] = ()

    def __post_init__(self):
        Record.__post_init__(self)
        require(all(0 <= key < 2**64 for key in (self.study, self.world)), "invalid study or world id")
        units = by_id(self.units, "code")
        actors = by_id(self.actors, "actor_id")
        accounts = by_id(self.accounts, "account_id")
        orders = by_id(self.orders, "order_id")
        by_id(self.events, "event_id")
        by_id(self.reservations, "reservation_id")
        by_id(self.observations, "observation_id")
        by_id(self.assets, "asset_id")
        amounts = [row.balance for row in self.accounts]
        amounts.extend(row.requested for row in self.orders)
        amounts.extend(row.capacity for row in self.assets)
        amounts.extend(row.amount for row in (*self.reservations, *self.observations))
        require(all(units.get(amt.unit.code) == amt.unit for amt in amounts),
                "unit is undeclared or its scale or dimension differs from the registry")
        for actor in self.actors:
            require(actor.household_id is None or actor.household_id in actors, "unknown household")
        for account in self.accounts:
            require(account.holder in actors and
                    (account.issuer_or_outside is None or account.issuer_or_outside in actors),
                    "unknown account actor")
        for order in self.orders:
            require(order.buyer_id in actors, "unknown order buyer")
            require(actors[order.buyer_id].birth <= self.as_of.period, "order before buyer birth")
        for asset in self.assets:
            require(asset.owner_id in actors, "unknown asset owner")
        for event in self.events:
            if event.actor_id != 0:
                require(event.actor_id in actors, "unknown event actor")
                actor = actors[event.actor_id]
                require(actor.birth <= event.when.period, "event before actor birth")
                require(actor.exit is None or event.when.period <= actor.exit,
                        "event after actor exit")
            require(event.when <= self.as_of, "future event")
        for obs in self.observations:
            require(obs.available_at <= self.as_of, "future release")
        locked = {}
        for hold in self.reservations:
            require(hold.opened_at <= self.as_of < hold.expires_at, "stale reservation")
            require(hold.account_id in accounts and hold.order_id in orders, "unknown reservation target")
            account, order = accounts[hold.account_id], orders[hold.order_id]
            require(account.holder == order.buyer_id, "reservation account does not belong to buyer")
            buyer = actors[order.buyer_id]
            require(buyer.birth <= hold.opened_at.period, "reservation before buyer birth")
            require(buyer.exit is None or self.as_of.period <= buyer.exit,
                    "reservation after buyer exit")
            require(account.balance.unit == hold.amount.unit, "mixed units in reservation")
            require(account.availability is None or account.availability <= hold.opened_at,
                    "reservation opened before account availability")
            require(order.remaining.ticks > 0, "reservation against a filled order")
            locked[hold.account_id] = locked.get(hold.account_id, 0) + hold.amount.ticks
            require(locked[hold.account_id] <= account.restricted_ticks,
                    "reservations exceed restricted account ticks")


def unique_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field")
    return result


def dump_snapshot(snapshot: Snapshot, path: str | Path) -> None:
    """Write a versioned snapshot; the caller controls publication and checkpoints."""
    field_value(Snapshot, snapshot, "snapshot")
    encoded = json.dumps({"schema_version": SCHEMA_VERSION, "snapshot": asdict(snapshot)},
                         sort_keys=True, indent=2)
    Path(path).write_text(encoded + "\n", encoding="utf-8")


def load_snapshot(path: str | Path) -> Snapshot:
    """Read a versioned snapshot and reapply all type and relationship checks."""
    encoded = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    require(type(encoded) is dict and encoded.keys() == {"schema_version", "snapshot"},
            "invalid snapshot envelope")
    version = encoded["schema_version"]
    require(type(version) is int and version == SCHEMA_VERSION, "unsupported snapshot version")
    return field_value(Snapshot, encoded["snapshot"], "snapshot", from_json=True)
