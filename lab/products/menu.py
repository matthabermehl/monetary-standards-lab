"""Finite parent best responses and buyer allocations."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod

from .model import Buyer, Fixture, Offer, probability


BEARING_PREMIUM = 12
BEARING_SAVING = 200


def bearing_saving(failure, *, maker_pays=True):
    return probability(failure) * BEARING_SAVING * int(maker_pays) - BEARING_PREMIUM


@dataclass(frozen=True, slots=True)
class Choice:
    buyer: int
    brand: int | None
    cost_ticks: Fraction | None
    reason: str


@dataclass(frozen=True, slots=True)
class Listing:
    brand: int
    parent: int
    offer: Offer
    expected_profit_ticks: Fraction
    forecast_sales: int


@dataclass(frozen=True, slots=True)
class Solution:
    status: str
    sweeps: int
    listings: tuple[Listing, ...]
    choices: tuple[Choice, ...]
    parent_profit_ticks: tuple[tuple[int, Fraction], ...]


def expected_margin(offer, rules, *, buyer_can_pay=True):
    """Cash contribution per expected sale before fixed costs and escrow funding."""
    enforced = offer.warranty and (not offer.evade or rules.enforce)
    repair = offer.design.repair_ticks if enforced else -offer.parts_margin_ticks * int(buyer_can_pay)
    expense = rules.expected_repair_availability * repair
    if offer.evade and rules.enforce:
        expense += rules.penalty_ticks
    reserve_cost = rules.escrow_ticks * rules.escrow_hurdle if offer.warranty else 0
    disclosure_cost = rules.disclosure_cost_ticks if offer.independent_access else 0
    return (offer.price_ticks - offer.design.unit_ticks - offer.design.failure * expense
            - reserve_cost - disclosure_cost)


def _cost(buyer: Buyer, brand: int, offer: Offer, period: int, rules):
    cost = Fraction(offer.price_ticks)
    if buyer.informed_at is not None and buyer.informed_at <= period:
        uncovered = 0 if offer.warranty else offer.repair_price_ticks
        # The dated buyer can see the service terms and design. Internal denial is hidden.
        network_cost = 0 if offer.independent_access else rules.closed_network_cost_ticks
        cost += offer.design.failure * (uncovered + network_cost)
    if buyer.likes_brand == brand:
        cost -= buyer.preference_ticks
    return cost


def _evaluate(fixture, brands, profile):
    resources = fixture.resources
    remaining_goods, remaining_slots = resources.goods, resources.production_slots
    cash = dict(fixture.parent_cash)
    capacity = {brand.brand: brand.capacity for brand in brands}
    preferences = {}
    counts = Counter()
    contributions = Counter()
    for brand, offer in zip(brands, profile, strict=True):
        if offer is not None:
            cash[brand.parent] -= brand.entry_ticks + offer.design.tooling_ticks
    if min(cash.values(), default=0) < 0:
        return None
    for buyer in sorted(fixture.buyers, key=lambda row: row.actor):
        feasible, priced, desired = [], False, False
        for brand, offer in zip(brands, profile, strict=True):
            if offer is None:
                continue
            price = offer.price_ticks
            if price > buyer.cash_ticks:
                continue
            priced = True
            cost = _cost(buyer, brand.brand, offer, fixture.sale_period, fixture.rules)
            if cost > buyer.outside_ticks:
                continue
            desired = True
            startup = offer.design.unit_ticks + (fixture.rules.escrow_ticks if offer.warranty else 0)
            if offer.independent_access:
                startup += fixture.rules.disclosure_cost_ticks
            if (capacity[brand.brand] and remaining_slots and offer.design.goods <= remaining_goods
                    and startup <= cash[brand.parent]):
                feasible.append((cost, brand.brand, brand.parent, startup, offer))
        if not feasible:
            reason = 'production_rationed' if desired else 'outside_option' if priced else 'no_affordable_offer'
            preferences[buyer.actor] = Choice(buyer.actor, None, None, reason)
            continue
        cost, brand, parent, startup, offer = min(feasible, key=lambda row: (row[0], row[1]))
        remaining_goods -= offer.design.goods
        remaining_slots -= 1
        capacity[brand] -= 1
        cash[parent] -= startup
        counts[brand] += 1
        contributions[brand] += expected_margin(
            offer, fixture.rules, buyer_can_pay=buyer.cash_ticks - offer.price_ticks >= offer.repair_price_ticks)
        preferences[buyer.actor] = Choice(buyer.actor, brand, cost, 'allocated')
    profit = dict.fromkeys(cash, Fraction(0))
    listings = []
    for brand, offer in zip(brands, profile, strict=True):
        if offer is None:
            continue
        quantity = counts[brand.brand]
        value = contributions[brand.brand] - brand.entry_ticks - offer.design.tooling_ticks
        profit[brand.parent] += value
        listings.append(Listing(brand.brand, brand.parent, offer, value, quantity))
    return tuple(listings), tuple(preferences.values()), tuple(sorted(profit.items()))


def solve(fixture: Fixture, *, max_sweeps=30, start='inactive'):
    """Whole-parent best responses with a stable tie rule and explicit cycle rejection."""
    if type(max_sweeps) is not int or not 1 <= max_sweeps <= 100:
        raise ValueError('invalid best-response sweep limit')
    if start not in ('inactive', 'last'):
        raise ValueError('choose inactive or last posted menu as the starting point')
    brands = tuple(sorted(fixture.brands, key=lambda row: row.brand))
    owners = tuple(sorted(dict(fixture.parent_cash)))
    groups = {owner: tuple(i for i, brand in enumerate(brands) if brand.parent == owner)
              for owner in owners}
    rules = fixture.rules
    menus = tuple((None,) + tuple(offer for offer in brand.offers if
                                 (offer.warranty or not rules.require_warranty)
                                 and (offer.independent_access or not rules.require_independent_access))
                  for brand in brands)
    if any(prod(len(menus[i]) for i in group) > 16_384 for group in groups.values()):
        raise ValueError('parent engineering menu exceeds bounded search')
    def evaluate(indices):
        return _evaluate(fixture, brands, tuple(menu[index] for menu, index in zip(menus, indices, strict=True)))

    profile = (0,) * len(brands) if start == 'inactive' else tuple(len(menu) - 1 for menu in menus)
    if evaluate(profile) is None:
        raise ValueError('starting menu exceeds named opening funds')
    visited = {profile}
    for sweep in range(1, max_sweeps + 1):
        opening = profile
        for owner, group in groups.items():
            best = None
            for indices in product(*(range(len(menus[i])) for i in group)):
                candidate = list(profile)
                for i, index in zip(group, indices, strict=True):
                    candidate[i] = index
                candidate = tuple(candidate)
                result = evaluate(candidate)
                if result is None:
                    continue
                value = dict(result[2])[owner]
                # At equal profit retain choice when viable, then prefer fewer active
                # outlets and declared offer order for a reproducible starting point.
                key = (value, candidate == profile, -sum(bool(index) for index in indices),
                       tuple(-index for index in indices))
                if best is None or key > best[0]:
                    best = key, candidate
            profile = best[1]
        if profile == opening:
            return Solution('converged', sweep, *evaluate(profile))
        if profile in visited:
            return Solution('cycle', sweep, (), (), ())
        visited.add(profile)
    return Solution('sweep_limit', max_sweeps, (), (), ())
