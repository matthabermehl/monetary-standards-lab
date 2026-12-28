"""CPU reference for addressed innovations. Addresses are independent of policy."""
from dataclasses import dataclass
from types import MappingProxyType

from numpy.random import Philox

ADDRESS_VERSION = 1
PARTITIONS = MappingProxyType({"training": 1, "development": 2, "held_out": 3})
CHANNELS = MappingProxyType({
    "global_shock": 1,
    "earnings": 2,
    "durable_failure": 3,
    "credit_lottery": 4,
})
FIELD_WIDTHS = MappingProxyType({
    "study": 64,
    "world": 64,
    "actor": 64,
    "peer": 64,
    "period": 32,
    "channel": 32,
    "slot": 64,
})


def bounded(name: str, value: int, bits: int) -> None:
    if type(value) is not int or not 0 <= value < 2**bits:
        raise ValueError(f"{name} must be an unsigned {bits}-bit integer")


@dataclass(frozen=True, slots=True)
class DrawAddress:
    study: int
    world: int
    actor: int
    peer: int
    period: int
    channel: int
    slot: int

    def __post_init__(self):
        for name, bits in FIELD_WIDTHS.items():
            bounded(name, getattr(self, name), bits)


def draw(address: DrawAddress) -> tuple[int, float]:
    """Return the first raw word and its binary64 open-interval uniform."""
    if type(address) is not DrawAddress:
        raise ValueError("expected DrawAddress")
    key = (address.study << 64) | address.world
    counter = (address.actor | (address.peer << 64) | (address.period << 128)
               | (address.channel << 160) | (address.slot << 192))
    raw = int(Philox(key=key, counter=counter).random_raw())
    return raw, ((raw >> 12) + 0.5) * 2**-52


def validate_addresses(addresses):
    """Materialize one branch's plan and reject any repeated address within it."""
    plan = tuple(addresses)
    if any(type(address) is not DrawAddress for address in plan):
        raise ValueError("expected DrawAddress")
    if len(set(plan)) != len(plan):
        raise ValueError("duplicate draw address")
    return plan


def draw_batch(addresses) -> tuple[tuple[int, float], ...]:
    """Produce draws in request order after validating the entire batch."""
    return tuple(draw(address) for address in validate_addresses(addresses))


def initial_actor_id(number: int) -> int:
    """Validate an initial actor ID in the lower half of the identifier space."""
    bounded("initial actor id", number, 63)
    if number == 0:
        raise ValueError("actor zero is reserved for global draws")
    return number


def potential_entrant_id(origin: int, birth_cohort: int, candidate: int) -> int:
    """Pack a stable entrant ID from its immutable origin, cohort and number."""
    bounded("origin", origin, 12)
    bounded("birth cohort", birth_cohort, 32)
    bounded("candidate", candidate, 19)
    return (1 << 63) | (origin << 51) | (birth_cohort << 19) | candidate
