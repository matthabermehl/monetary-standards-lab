"""Dated national and union policy inputs for the synthetic replay."""

from dataclasses import dataclass
from fractions import Fraction

from lab.ledger import require
from lab.policy.rates import RateDecision, RateRule, Release, latest
from lab.state import Unit


@dataclass(frozen=True, slots=True)
class RegionalRelease:
    region: str
    release: Release


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    currency: Unit
    regions: tuple[str, ...]
    decision: RateDecision
    inputs: tuple[RegionalRelease, ...]


def decide(when, groups, releases, weights, previous, rule: RateRule):
    """Use only published, lagged data for a common observation period in each currency area."""
    require(all(isinstance(row, RegionalRelease) and row.region in weights and isinstance(row.release, Release)
                for row in releases), 'invalid regional release')
    decisions = []
    for currency, regions in groups.items():
        areas = {region: tuple(row.release for row in releases if row.region == region) for region in regions}
        aggregates, components = [], []
        for series in ('inflation', 'output_gap'):
            eligible_dates = [{row.observed for row in areas[region] if row.series == series
                               and row.published <= when
                               and row.observed.quarter + rule.lag_quarters <= when.period.quarter}
                              for region in regions]
            common_dates = set.intersection(*eligible_dates)
            require(bool(common_dates), f'no common published lagged {series}')
            observed = max(common_dates)
            chosen = {region: latest(tuple(row for row in areas[region] if row.observed == observed),
                                     series, when, rule.lag_quarters) for region in regions}
            components.extend(RegionalRelease(region, row) for region, row in chosen.items())
            value = (sum(row.value * weights[region] for region, row in chosen.items())
                     / Fraction(sum(weights[region] for region in regions)))
            published = max(row.published for row in chosen.values())
            aggregates.append(Release(series, observed, published, value))
        decisions.append(PolicyDecision(currency, regions, rule.decide(when, previous[currency], tuple(aggregates)),
                                        tuple(components)))
    return tuple(decisions)
