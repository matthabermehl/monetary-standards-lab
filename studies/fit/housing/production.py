"""Capital services and funded project intentions by asset category."""
from dataclasses import dataclass, replace
from math import ceil, exp, isfinite, log
from statistics import fmean

from studies.fit.adaptive.model import I
from studies.fit.formation.assets import COMPONENTS
from studies.fit.formation.projects import EXTRACTION, MIN_REPLACEMENT_SHARE, buyer_exposure
from studies.fit.growing.model import CAPITAL_RATIO, LOTS, WEAR
from studies.fit.network.allocation import split
from studies.fit.renewal import projects as ledger
from studies.fit.renewal.model import VINTAGES
from studies.fit.transition.capital import NEUTRAL_RATES, RATE_SCALE, opening


ASSETS = range(len(COMPONENTS))
RESIDENTIAL, EQUIPMENT, IP, GOVERNMENT, NONPROFIT = ASSETS
BUSINESS = (EQUIPMENT, IP)
IP_SERVICE_WEIGHT = .5
DEPRECIATION_PASS_THROUGH = .25
HOUSING_RETURN_RESPONSE = .04


def capacities(stocks, opening_stocks, active, opening_sales, scale):
    """Normalize each operating buyer to its opening business capital services."""
    result = []
    for stock, base, live, sales in zip(stocks, opening_stocks, active, opening_sales, strict=True):
        services = stock[EQUIPMENT] + IP_SERVICE_WEIGHT * stock[IP]
        reference = base[EQUIPMENT] + IP_SERVICE_WEIGHT * base[IP]
        if reference <= 0:
            raise ValueError("positive opening business services required")
        result.append(sales * scale * (services / reference) ** .25 if live else 0.)
    return tuple(result)


def collateral(stocks):
    """Return tangible business lots eligible to secure firm debt."""
    return tuple(row[EQUIPMENT] for row in stocks)


def institutional_services(stocks):
    """Return government and nonprofit service capacity in stock-lot equivalents."""
    return tuple(sum(row[k] for row in stocks) for k in (GOVERNMENT, NONPROFIT))


def user_costs(rates, producer_gap):
    """Annual hurdle increments above the existing renewal base hurdle."""
    if len(rates) != len(ASSETS) or any(type(rate) is not int or not 0 <= rate <= RATE_SCALE
                                       for rate in rates):
        raise ValueError("expected five quarterly wear rates in integer millionths")
    baseline_survival = (1 - WEAR) ** 4
    return tuple(producer_gap + DEPRECIATION_PASS_THROUGH *
                 (baseline_survival - (1 - rate / RATE_SCALE) ** 4) for rate in rates)


@dataclass(frozen=True, slots=True)
class BuyerPlan:
    decisions: tuple[ledger.Portfolio, ...]
    maintenance: tuple[int, ...]
    replacement: tuple[int, ...]
    expansion: tuple[int, ...]

    @property
    def orders(self):
        return tuple(a + b for a, b in zip(self.replacement, self.expansion, strict=True))


def _delivery(total, plan):
    if type(total) is not int or not 0 <= total <= sum(plan.orders):
        raise ValueError("installation exceeds approved purchases")
    repaired = min(total, sum(plan.replacement))
    return split(repaired, plan.replacement), split(total - repaired, plan.expansion)


def installations(actual_by_buyer, plans):
    """Assign funded and delivered lots within each buyer's approved categories."""
    installed = []
    for total, plan in zip(actual_by_buyer, plans, strict=True):
        replacement, expansion = _delivery(total, plan)
        installed.append(tuple(a + b for a, b in zip(replacement, expansion, strict=True)))
    return tuple(installed)


def _merge_cohorts(queues):
    merged = {}
    for queue in queues:
        for cohort in queue:
            key = cohort.created, cohort.band, cohort.edition, cohort.deadline
            merged[key] = merged.get(key, 0) + cohort.lots
    return tuple(ledger.Cohort(*key, merged[key]) for key in sorted(merged))


def _combine(decisions):
    pending = _merge_cohorts(d.pending for d in decisions)
    weights = tuple(d.proposed + d.released + d.backlog - d.deferred for d in decisions)

    def average(field):
        values = tuple(getattr(d, field) for d in decisions)
        return (sum(w * value for w, value in zip(weights, values, strict=True)) / sum(weights)
                if any(weights) else fmean(values))

    totals = {field: sum(getattr(d, field) for d in decisions) for field in
              ("proposed", "cancelled", "expired", "deferred", "released", "requested",
               "backlog", "cancellation_cost")}
    return ledger.Decision(pending, expected_return=average("expected_return"),
                           hurdle=average("hurdle"), **totals)


def _portfolio(categories, active):
    replacement = _combine(tuple(d.replacement for d in categories))
    expansion = _combine(tuple(d.expansion for d in categories))
    totals = {field: getattr(replacement, field) + getattr(expansion, field) for field in
              ("proposed", "cancelled", "expired", "deferred", "released", "requested",
               "backlog", "cancellation_cost")}
    return ledger.Portfolio(replacement, expansion, (replacement.pending, expansion.pending),
                            wear=sum(d.wear for d in categories), active=active, **totals)


def _opening_projects(prior, i, weights):
    """Apportion the inherited aggregate queue if crossing from the earlier engine."""
    pending = prior.decisions[i].pending if prior.decisions else ((), ())
    inherited = [[[] for _ in range(2)] for _ in ASSETS]
    for kind, queue in enumerate(pending):
        for cohort in queue:
            for k, lots in enumerate(split(cohort.lots, weights)):
                if lots:
                    inherited[k][kind].append(replace(cohort, lots=lots))
    pending_need = tuple(sum(c.lots for c in row[0]) for row in inherited)
    extra = split(prior.maintenance_gap[i] - sum(pending_need), weights)
    maintenance = tuple(a + b for a, b in zip(pending_need, extra, strict=True))
    return tuple((tuple(a), tuple(b)) for a, b in inherited), maintenance, split(prior.expansion_plan[i], weights)


def _previous_projects(prior, i, plan):
    replacement, _ = _delivery(prior.investment[i], plan)
    maintenance = tuple(gap + d.wear - paid if d.active else 0
                        for gap, d, paid in zip(plan.maintenance, plan.decisions, replacement, strict=True))
    if sum(maintenance) != prior.maintenance_gap[i]:
        raise ArithmeticError("category maintenance disagrees with physical ledger")
    return (tuple(d.pending for d in plan.decisions), maintenance,
            tuple(d.expansion.proposed for d in plan.decisions))


def plan(old, prior, initial, p, policy, oil, potential, normal, producer_gap, active, *,
         stocks, depreciation, intent, housing_factor, prior_plans=(), opening_stocks=None):
    """Screen existing and fresh categories, then cap affordable orders at the buyer boundary."""
    if not isfinite(housing_factor) or housing_factor <= 0:
        raise ValueError("positive dated housing demand required")
    if prior_plans and len(prior_plans) != len(I):
        raise ValueError("expected the prior category plans for all buyers")
    demand = getattr(policy, "demand_model", None)
    shares = demand.weights if demand is not None else policy.asset_weights
    weights = tuple(round(share * RATE_SCALE) for share in shares)
    if opening_stocks is None:
        opening_stocks = opening(initial.capital, shares)
    rates = policy.wear_rates if getattr(policy, "separate_assets", False) else NEUTRAL_RATES
    costs = user_costs(rates, producer_gap)
    housing_hurdle = costs[RESIDENTIAL] - HOUSING_RETURN_RESPONSE * log(housing_factor)
    exposures = buyer_exposure(initial) if getattr(policy, "exposed_expansion", False) else (0.,) * len(I)
    extraction_multiplier = oil.impulse * oil.collateral
    business_share = sum(shares[k] for k in BUSINESS)
    weight_total = sum(policy.weights)
    decisions, approved, limited, plans = [], [], [], []

    for i, stock, wear, operates in zip(I, stocks, depreciation, active, strict=True):
        w = policy.weights[i] / weight_total
        lagged = (_previous_projects(prior, i, prior_plans[i]) if prior_plans
                  else _opening_projects(prior, i, weights))
        pending, maintenance, inherited = lagged
        fresh_weights = intent.weights[i] if intent is not None else weights
        confidence = prior.confidence[i]
        sales_strength = exp(min(0., confidence))
        extraction = i in EXTRACTION
        business_multiplier = (extraction_multiplier if extraction else
                               1 + exposures[i] * business_share * (extraction_multiplier - 1))
        choices = []

        for k, opening_share in enumerate(shares):
            fresh = .25 * w * (normal - WEAR * CAPITAL_RATIO) * opening_share
            asset_demand = fresh_weights[k] / weights[k]
            if k == RESIDENTIAL:
                asset_demand *= housing_factor
            share = (.75 * inherited[k] / old.potential + fresh
                     + max(0., fresh) * (asset_demand - 1)
                     + .01 * (w * opening_share - (stock[k] + maintenance[k]) / (CAPITAL_RATIO * potential))
                     - .01 * w * opening_share * producer_gap)
            expansion_factor = business_multiplier if k in BUSINESS else 1.
            if k == EQUIPMENT:
                expansion_factor *= exp(-policy.equipment[i] * oil.equipment_change)
            expansion = max(0, round(potential * share * oil.demand * expansion_factor))
            offer = ledger.propose(old.period + 1, VINTAGES[i], pending[k], expansion, wear[k],
                                   maintenance_gap=maintenance[k], active=operates)
            if offer.replacement and getattr(policy, "defer_replacement", False):
                strength = sales_strength if k in BUSINESS else asset_demand
                if extraction and k == EQUIPMENT:
                    strength = min(strength, oil.collateral)
                eligibility = max(MIN_REPLACEMENT_SHARE, min(1., strength))
                offer = replace(offer, replacement=ceil(offer.replacement * eligibility))
            impulse = oil.impulse if extraction and k in BUSINESS else 1.
            hurdle = housing_hurdle if k == RESIDENTIAL else costs[k]
            choices.append(ledger.approve(offer, confidence, policy.sensitivity[i], impulse, hurdle,
                                          active=operates))

        portfolio = _portfolio(choices, operates)
        sales_base = w * prior.sales[i] * LOTS / initial.sales[i]
        # Preserve the opening scale of the administrative order limit while
        # allowing changes in pledgeable plant to affect it thereafter.
        opening_equipment = opening_stocks[i][EQUIPMENT]
        lien = stock[EQUIPMENT] / opening_equipment * w * LOTS if opening_equipment else 0.
        if extraction:
            lien *= oil.collateral
        limit = int(1.5 * p.opening_investment * min(sales_base, lien))
        allowance = min(limit, portfolio.requested)
        repairs = min(allowance, portfolio.replacement.requested)
        plans.append(BuyerPlan(tuple(choices), maintenance,
                               split(repairs, tuple(d.replacement.requested for d in choices)),
                               split(allowance - repairs, tuple(d.expansion.requested for d in choices))))
        decisions.append(portfolio)
        approved.append(allowance)
        limited.append(portfolio.requested - allowance)

    return tuple(decisions), tuple(approved), tuple(limited), tuple(plans)
