"""Plan project renewals and dated demand within the existing project ledger."""
from dataclasses import replace
from math import ceil, exp, isfinite

from studies.fit.adaptive.model import I
from studies.fit.growing.model import CAPITAL_RATIO, LOTS, WEAR
from studies.fit.network.allocation import KEYS
from studies.fit.renewal import projects as ledger
from studies.fit.renewal.model import VINTAGES, _investment as renewal_investment


EXTRACTION = tuple(i for i in I if KEYS[i // 2] == "extraction")
MIN_REPLACEMENT_SHARE = .50


def buyer_exposure(initial):
    """Opening shares of supplier sales purchased for investment by extraction firms."""
    return tuple(0. if i in EXTRACTION else
                 sum(initial.shipments[j][i] for j in EXTRACTION) / initial.sales[i]
                 for i in I)


def _investment(old, prior, initial, p, policy, oil, capacity, normal, gap, active,
                *, asset_demand=None, wear_by_buyer=None):
    defer = getattr(policy, "defer_replacement", False)
    expose = getattr(policy, "exposed_expansion", False)
    if not policy.projects or (not defer and not expose and asset_demand is None and wear_by_buyer is None):
        return renewal_investment(old, prior, initial, p, policy, oil, capacity, normal, gap, active)
    if asset_demand is not None and (len(asset_demand) != len(I)
                                     or any(not isfinite(x) or x <= 0 for x in asset_demand)):
        raise ValueError("invalid firm asset demand multipliers")

    decisions, approved, limited = [], [], []
    weights = sum(policy.weights)
    exposures = buyer_exposure(initial) if expose else None
    for i in I:
        w = policy.weights[i] / weights
        stock = prior.capital[i]
        maintenance = prior.maintenance_gap[i]
        base = stock + maintenance
        fresh = .25 * w * (normal - WEAR * CAPITAL_RATIO)
        share = (.75 * prior.expansion_plan[i] / old.potential + fresh
                 + .01 * (w - base / (CAPITAL_RATIO * capacity)) - .01 * w * gap)
        if asset_demand is not None:
            share += max(0., fresh) * (asset_demand[i] - 1.)
        extraction = i in EXTRACTION
        impulse = oil.impulse if extraction else 1.
        supplier_demand = 1. + exposures[i] * (oil.impulse - 1.) if expose else 1.
        cost = exp(-policy.equipment[i] * oil.equipment_change)
        expansion = (max(0, round(capacity * share * impulse * oil.demand * cost * supplier_demand))
                     if active[i] else 0)

        pending = prior.decisions[i].pending if prior.decisions else ((), ())
        wear = round(WEAR * stock) if wear_by_buyer is None else wear_by_buyer[i]
        offer = ledger.propose(old.period + 1, VINTAGES[i], pending, expansion, wear,
                               maintenance_gap=maintenance, active=active[i])
        if defer and offer.replacement:
            # The annual weakness signal affects project starts. The existing
            # incremental oil change still enters renewal's return screen once.
            oil_weakness = oil.collateral if extraction else 1.
            availability = max(MIN_REPLACEMENT_SHARE,
                               min(exp(min(0., prior.confidence[i])), oil_weakness))
            offer = replace(offer, replacement=ceil(offer.replacement * availability))
        d = ledger.approve(offer, prior.confidence[i], policy.sensitivity[i], impulse, gap, active=active[i])

        sales_base = w * prior.sales[i] * LOTS / initial.sales[i]
        lien = stock * (oil.collateral if extraction else 1.)
        limit = int(1.5 * p.opening_investment * min(sales_base, lien / CAPITAL_RATIO))
        approvals = min(limit, d.requested)
        decisions.append(d)
        approved.append(approvals)
        limited.append(d.requested - approvals)
    return tuple(decisions), tuple(approved), tuple(limited)
