"""Settlement policies whose inputs are fixed before a branch starts."""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

from lab.bank import require
from lab.policy import RateRule
from lab.state import Amount


@dataclass(frozen=True, slots=True)
class SubsidySchedule:
    authority: int
    producer: str
    first_height: int
    blocks_per_quarter: tuple[int, ...]
    initial_reward_ticks: int
    halving_interval: int
    source: str

    def __post_init__(self):
        require(type(self.first_height) is int and self.first_height >= 0
                and type(self.initial_reward_ticks) is int and self.initial_reward_ticks >= 0
                and type(self.halving_interval) is int and self.halving_interval > 0
                and type(self.blocks_per_quarter) is tuple
                and all(type(n) is int and n >= 0 for n in self.blocks_per_quarter)
                and type(self.source) is str and bool(self.source.strip()),
                'invalid subsidy schedule')

    def reward(self, height: int, blocks: int) -> int:
        """Sum rewards over [height, height + blocks), once per subsidy era."""
        require(type(height) is int and height >= 0 and type(blocks) is int and blocks >= 0,
                'invalid block interval')
        end = height + blocks
        total = 0
        while height < end:
            era = height // self.halving_interval
            if era >= self.initial_reward_ticks.bit_length():
                break
            stop = min(end, (era + 1) * self.halving_interval)
            total += (stop - height) * (self.initial_reward_ticks >> era)
            height = stop
        return total


@dataclass(frozen=True, slots=True)
class TransferGrowth:
    authority: int
    households: tuple[str, ...]
    annual_growth: Fraction = Fraction(0)

    def __post_init__(self):
        require(type(self.households) is tuple and len(set(self.households)) == len(self.households)
                and type(self.annual_growth) in (int, Fraction) and self.annual_growth >= 0,
                'invalid uniform transfer rule')

    def cumulative_share(self, opening_stock: int, quarters: int) -> int:
        if not self.households:
            return 0
        # Fourth power comparison gives the exact integer floor at every quarter.
        fourth_power = opening_stock**4 * (1 + Fraction(self.annual_growth))**quarters
        target = isqrt(isqrt(fourth_power.numerator // fourth_power.denominator))
        return (target - opening_stock) // len(self.households)


@dataclass(frozen=True, slots=True)
class FiatPolicy:
    issuer: int
    remittance_source: str
    reserve_funding: tuple[tuple[str, str], ...]
    rule: RateRule
    initial_rate: Fraction = Fraction(3, 100)


@dataclass(frozen=True, slots=True)
class EmergencyFund:
    source: str
    limit: Amount
    recipients: tuple[str, ...]
