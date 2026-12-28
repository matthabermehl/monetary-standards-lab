"""Dated synthetic policy rules, with annual rates expressed as fractions."""
from dataclasses import dataclass
from fractions import Fraction

from lab.bank import require
from lab.state import Period, Stamp


def rate(value, *, lower=None, upper=None):
    require(type(value) in (int, Fraction)
            and (lower is None or value >= lower)
            and (upper is None or value <= upper), 'invalid policy rate')
    return Fraction(value)


@dataclass(frozen=True, slots=True)
class Release:
    series: str
    observed: Period
    published: Stamp
    value: Fraction

    def __post_init__(self):
        require(type(self.series) is str and self.series and type(self.observed) is Period
                and type(self.published) is Stamp and self.observed <= self.published.period,
                'invalid dated release')
        rate(self.value)


def vintage_key(release):
    return release.observed, release.published


def latest(releases, series, when, lag_quarters):
    eligible = [
        release for release in releases
        if release.series == series and release.published <= when
        and release.observed.quarter + lag_quarters <= when.period.quarter
    ]
    require(bool(eligible), f'no published lagged {series}')
    require(len({vintage_key(release) for release in eligible}) == len(eligible),
            f'ambiguous vintage for {series}')
    return max(eligible, key=vintage_key)


@dataclass(frozen=True, slots=True)
class RateDecision:
    when: Stamp
    annual_rate: Fraction
    target: Fraction
    inflation: Release
    output_gap: Release


@dataclass(frozen=True, slots=True)
class RateRule:
    inflation_target: Fraction = Fraction(1, 50)
    neutral_real: Fraction = Fraction(1, 100)
    inflation_weight: Fraction = Fraction(3, 2)
    output_weight: Fraction = Fraction(1, 2)
    smoothing: Fraction = Fraction(3, 4)
    floor: Fraction = Fraction(0)
    lag_quarters: int = 1

    def __post_init__(self):
        rate(self.inflation_target)
        rate(self.neutral_real)
        rate(self.inflation_weight, lower=0)
        rate(self.output_weight, lower=0)
        rate(self.smoothing, lower=0, upper=1)
        rate(self.floor, lower=0)
        require(type(self.lag_quarters) is int and self.lag_quarters >= 1,
                'policy rule must use prior quarters')

    def decide(self, when: Stamp, previous: Fraction, releases: tuple[Release, ...]):
        rate(previous, lower=0)
        inflation = latest(releases, 'inflation', when, self.lag_quarters)
        gap = latest(releases, 'output_gap', when, self.lag_quarters)
        target = (self.neutral_real + self.inflation_target
                  + self.inflation_weight * (inflation.value - self.inflation_target)
                  + self.output_weight * gap.value)
        smoothed = self.smoothing * previous + (1 - self.smoothing) * target
        return RateDecision(when, max(self.floor, smoothed), Fraction(target), inflation, gap)


@dataclass(frozen=True, slots=True)
class FiscalRule:
    labour_rate: Fraction
    replacement_rate: Fraction
    debt_response: Fraction = Fraction(0)
    debt_target: Fraction = Fraction(0)

    def __post_init__(self):
        rate(self.labour_rate, lower=0, upper=1)
        rate(self.replacement_rate, lower=0, upper=1)
        rate(self.debt_response, lower=0)
        rate(self.debt_target, lower=0)

    def tax_rate(self, when: Stamp, releases: tuple[Release, ...] = ()):
        if not self.debt_response:
            return Fraction(self.labour_rate)
        debt = latest(releases, 'debt_gdp', when, 1)
        adjustment = self.debt_response * (rate(debt.value, lower=0) - self.debt_target)
        return min(Fraction(1), max(Fraction(0), self.labour_rate + adjustment))

    def benefit_ticks(self, insured_wage_ticks: int):
        require(type(insured_wage_ticks) is int and insured_wage_ticks >= 0, 'invalid insured wage')
        return int(insured_wage_ticks * self.replacement_rate)
