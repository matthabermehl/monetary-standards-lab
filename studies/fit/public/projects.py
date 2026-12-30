"""Private project preparation, admission and installation in physical lots."""

from dataclasses import dataclass, replace
from math import ceil, exp, isfinite, log

from studies.fit.adaptive.model import I
from studies.fit.formation.projects import EXTRACTION, MIN_REPLACEMENT_SHARE, buyer_exposure
from studies.fit.growing.model import CAPITAL_RATIO, LOTS, WEAR
from studies.fit.housing import production
from studies.fit.network.allocation import split
from studies.fit.renewal import projects as ledger
from studies.fit.renewal.model import VINTAGES
from studies.fit.transition.capital import NEUTRAL_RATES, RATE_SCALE, opening

RESIDENTIAL, EQUIPMENT, IP, GOVERNMENT, NONPROFIT = production.ASSETS
BUSINESS = production.BUSINESS
COMMERCIAL = (*BUSINESS, NONPROFIT)
PREPARATION_QUARTERS = 2
NEUTRAL_MORTGAGE_RATE = .055
NEUTRAL_RENT_YIELD = .04


def _bound(value, low, high):
    return min(high, max(low, value))


@dataclass(frozen=True, slots=True)
class HousingSignals:
    """Vacancy fractions and annual nominal yields, growth and borrowing cost."""

    vacancy: float = .04
    opening_vacancy: float = .04
    rent_yield: float = NEUTRAL_RENT_YIELD
    rent_growth: float = 0.
    price_growth: float = 0.
    mortgage_rate: float = NEUTRAL_MORTGAGE_RATE

    def __post_init__(self):
        if (not all(isfinite(v) for v in (
                self.vacancy, self.opening_vacancy, self.rent_yield,
                self.rent_growth, self.price_growth, self.mortgage_rate))
                or not 0 <= self.vacancy <= 1 or not 0 <= self.opening_vacancy <= 1
                or min(self.rent_yield, self.mortgage_rate) < 0):
            raise ValueError("invalid dated housing-market signals")


def housing_signals(market, opening_market, mortgage_rate, previous_market=None):
    """Derive developer signals from completed records; marks never supply funds."""

    def vacancy(homes):
        supply = homes.stock + homes.pending
        return (supply - homes.occupied) / supply if supply else 1.

    def trend(current, previous):
        return _bound(4 * log(current / previous), -.20, .20) if min(current, previous) > 0 else 0.

    return HousingSignals(
        vacancy(market), vacancy(opening_market), 4 * market.rent * market.occupied / max(1, market.value),
        trend(market.rent, previous_market.rent) if previous_market is not None else 0.,
        trend(market.price, previous_market.price) if previous_market is not None else 0.,
        mortgage_rate,
    )


@dataclass(frozen=True, slots=True)
class ResidentialPipeline:
    """Unpaid preparations awaiting admission to the project return screen."""

    preparing: tuple[int, ...]
    prepared: int
    submitted: int
    cancelled: int


@dataclass(frozen=True, slots=True)
class BuyerPlan(production.BuyerPlan):
    housing_pipeline: ResidentialPipeline
    residential_limit: int
    commercial_limit: int


def _private_weights(weights):
    return tuple(0 if k == GOVERNMENT else weight for k, weight in enumerate(weights))


def remove_public_projects(state, *, weights):
    """Strip the inherited public share of pooled project intentions at the split."""
    weights = tuple(round(weight * RATE_SCALE) for weight in weights)

    def private(lots):
        return lots - split(lots, weights)[GOVERNMENT]

    def decision(d, kind):
        pending = tuple(
            replace(c, lots=lots) for c in d.pending if (lots := private(c.lots)))
        cancelled = private(d.cancelled)
        return replace(
            d, pending=pending, backlog=sum(c.lots for c in pending), cancelled=cancelled,
            cancellation_cost=ledger.PREPARATION_COST[kind] * cancelled,
            **{name: private(getattr(d, name)) for name in (
                "proposed", "expired", "deferred", "released", "requested")})

    # At the prehistory boundary, the earlier engine has one pooled offer per
    # buyer. Split each cohort before subtracting the institutional allocation.
    portfolios, maintenance = [], []
    for i in I:
        original = state.decisions[i] if state.decisions else None
        covered = sum(c.lots for c in original.replacement.pending) if original else 0
        uncovered = private(state.maintenance_gap[i] - covered)
        if original is None:
            maintenance.append(uncovered)
            continue
        repair = decision(original.replacement, 0)
        expand = decision(original.expansion, 1)
        portfolios.append(ledger.Portfolio(
            repair, expand, (repair.pending, expand.pending),
            **{name: getattr(repair, name) + getattr(expand, name) for name in (
                "proposed", "cancelled", "expired", "deferred", "released", "requested", "backlog",
                "cancellation_cost")},
            wear=private(original.wear), active=original.active))
        maintenance.append(uncovered + repair.backlog)
    return replace(state, decisions=tuple(portfolios), maintenance_gap=tuple(maintenance),
                   expansion_plan=tuple(map(private, state.expansion_plan)))


def _pipeline(previous, new, active):
    waiting = previous.preparing if previous else (0,) * PREPARATION_QUARTERS
    if not active:
        return ResidentialPipeline((0,) * PREPARATION_QUARTERS, 0, 0, sum(waiting))
    return ResidentialPipeline(waiting[1:] + (new,), new, waiting[0], 0)


def _approve(offer, expected, hurdle, active):
    decision = ledger.approve(offer, 10 * (expected - .08), 1., 1., hurdle - .06, active=active)
    ledger.validate(offer, decision)
    return decision


def _utilization(opening_sales, stock, base, sales, potential_ratio):
    services = stock[EQUIPMENT] + production.IP_SERVICE_WEIGHT * stock[IP]
    baseline = base[EQUIPMENT] + production.IP_SERVICE_WEIGHT * base[IP]
    if baseline <= 0:
        raise ValueError("positive opening business capital services required")
    relative_capacity = (services / baseline) ** .25
    # One-lot resolution keeps the ratio finite when inventory or sales reach zero.
    return _bound(log((sales + 1) / (opening_sales * potential_ratio * relative_capacity + 1)), -1., 1.)


def _orders(choices, residential_limit, commercial_limit):
    repairs = tuple(d.replacement.requested for d in choices)
    housing_repaired = min(residential_limit, repairs[RESIDENTIAL])
    commercial_repairs = tuple(amount if k in COMMERCIAL else 0 for k, amount in enumerate(repairs))
    commercial_repaired = min(commercial_limit, sum(commercial_repairs))
    replacement = split(commercial_repaired, commercial_repairs)
    replacement = (housing_repaired, *replacement[1:])

    # The corporate ledger executes accepted purchases as repairs first. Any
    # expansion approval must therefore advance only after all requested repairs.
    if sum(replacement) < sum(repairs):
        return replacement, (0,) * len(choices)
    expansions = tuple(d.expansion.requested for d in choices)
    housing_expansion = min(residential_limit - housing_repaired, expansions[RESIDENTIAL])
    merchant_expansions = tuple(amount if k in COMMERCIAL else 0 for k, amount in enumerate(expansions))
    merchant_allowed = min(commercial_limit - commercial_repaired, sum(merchant_expansions))
    expansion = split(merchant_allowed, merchant_expansions)
    return replacement, (housing_expansion, *expansion[1:])


def installations(actual_by_buyer, plans):
    """Allocate only the contractor lots funded and cleared by the common market."""
    if any(plan.orders[GOVERNMENT] for plan in plans):
        raise ValueError("private plans cannot install public capital")
    return production.installations(actual_by_buyer, plans)


def plan(old, prior, initial, p, policy, oil, potential, normal, producer_gap, active, *,
         stocks, depreciation, intent, housing_factor, prior_plans=(), opening_stocks=None,
         housing=HousingSignals(), residential_market=True, oil_sensitive=True):
    """Prepare dated residential proposals and screen separate private order limits."""
    if not isfinite(housing_factor) or housing_factor <= 0:
        raise ValueError("positive dated housing demand required")
    if prior_plans and len(prior_plans) != len(I):
        raise ValueError("expected the prior category plans for all buyers")
    demand = getattr(policy, "demand_model", None)
    shares = demand.weights if demand is not None else policy.asset_weights
    weights = tuple(round(share * RATE_SCALE) for share in shares)
    private_weights = _private_weights(weights)
    if opening_stocks is None:
        opening_stocks = opening(initial.capital, shares)
        opening_stocks = tuple(tuple(0 if k == GOVERNMENT else value for k, value in enumerate(row))
                               for row in opening_stocks)
    if any(row[GOVERNMENT] for matrix in (stocks, opening_stocks, depreciation) for row in matrix):
        raise ValueError("public stock and wear must be removed before planning private investment")

    rates = policy.wear_rates if getattr(policy, "separate_assets", False) else NEUTRAL_RATES
    costs = production.user_costs(rates, producer_gap)
    neutral_costs = production.user_costs(rates, 0.)
    exposures = buyer_exposure(initial) if getattr(policy, "exposed_expansion", False) else (0.,) * len(I)
    impulse, collateral = (oil.impulse, oil.collateral) if oil_sensitive else (1., 1.)
    extraction_multiplier = impulse * collateral
    weight_total = sum(policy.weights)
    commercial_share = sum(shares[k] for k in COMMERCIAL)
    vacancy_pressure = housing.opening_vacancy - housing.vacancy
    housing_return = (housing.rent_yield + .20 * housing.rent_growth
                      + .35 * housing.price_growth + .30 * vacancy_pressure)
    housing_cost = housing.mortgage_rate + neutral_costs[RESIDENTIAL]
    housing_strength = housing_factor * exp(_bound(
        2 * vacancy_pressure + 2 * ((housing_return - housing_cost)
                                    - (NEUTRAL_RENT_YIELD - NEUTRAL_MORTGAGE_RATE)), -1., 1.))
    rent_coverage = (housing.rent_yield + NEUTRAL_MORTGAGE_RATE) / (
        housing.mortgage_rate + NEUTRAL_RENT_YIELD)
    residential_finance = min(1.5, housing_strength, rent_coverage) if residential_market else 1.

    decisions, approved, limited, plans = [], [], [], []
    for i, stock, wear, operates, base in zip(I, stocks, depreciation, active, opening_stocks, strict=True):
        w = policy.weights[i] / weight_total
        previous = prior_plans[i] if prior_plans else None
        pending, maintenance, inherited = (
            production._previous_projects(prior, i, previous) if previous else
            production._opening_projects(prior, i, private_weights))
        if any((any(pending[GOVERNMENT]), maintenance[GOVERNMENT], inherited[GOVERNMENT])):
            raise ValueError("public project intentions must be removed before planning")
        fresh_weights = intent.weights[i] if intent is not None else weights
        confidence = prior.confidence[i]
        extraction = i in EXTRACTION
        merchant_oil = (extraction_multiplier if extraction else
                        1 + exposures[i] * commercial_share * (extraction_multiplier - 1))
        utilization = _utilization(initial.sales[i], stock, base, prior.sales[i], old.potential / LOTS)
        business_return = (.08 + .10 * policy.sensitivity[i] * confidence + .035 * utilization
                           + .10 * log(merchant_oil))
        choices = []

        for k, opening_share in enumerate(shares):
            if k == GOVERNMENT:
                offer = ledger.propose(old.period + 1, VINTAGES[i], ((), ()), 0, 0, active=False)
                choices.append(_approve(offer, 0., 0., False))
                continue

            fresh = .25 * w * (normal - WEAR * CAPITAL_RATIO) * opening_share
            intended_demand = fresh_weights[k] / weights[k] if weights[k] else 1.
            remembered = inherited[k]
            if k == RESIDENTIAL:
                if previous:
                    remembered = previous.housing_pipeline.prepared
                expected = housing_return if residential_market else .08 + .10 * policy.sensitivity[i] * confidence
                hurdle = (housing_cost if residential_market else
                          .06 + costs[k] - production.HOUSING_RETURN_RESPONSE * log(housing_factor))
                strength = housing_strength if residential_market else housing_factor
                intended_demand *= strength
                expansion_factor = strength
            elif k in BUSINESS:
                expected = business_return + .035 * log(intended_demand)
                hurdle = .06 + costs[k]
                strength = min(1., merchant_oil, exp(min(0., confidence + utilization)))
                expansion_factor = oil.demand * merchant_oil * exp(.20 * utilization)
                if k == EQUIPMENT:
                    expansion_factor *= exp(-policy.equipment[i] * oil.equipment_change)
            else:
                expected, hurdle = .08 + .10 * policy.sensitivity[i] * confidence, .06 + costs[k]
                strength, expansion_factor = intended_demand, 1.

            share = (.75 * remembered / old.potential + fresh
                     + max(0., fresh) * (intended_demand - 1)
                     + .01 * (w * opening_share - (stock[k] + maintenance[k]) / (CAPITAL_RATIO * potential))
                     - .01 * w * opening_share * (hurdle - (.06 + neutral_costs[k])))
            expansion = max(0, round(potential * share * expansion_factor))
            if k == RESIDENTIAL:
                pipeline = _pipeline(previous.housing_pipeline if previous else None, expansion, operates)
                expansion = pipeline.submitted
            offer = ledger.propose(old.period + 1, VINTAGES[i], pending[k], expansion, wear[k],
                                   maintenance_gap=maintenance[k], active=operates)
            if offer.replacement and getattr(policy, "defer_replacement", False):
                eligibility = _bound(strength, MIN_REPLACEMENT_SHARE, 1.)
                offer = replace(offer, replacement=ceil(offer.replacement * eligibility))
            choices.append(_approve(offer, expected, hurdle, operates))

        portfolio = production._portfolio(tuple(choices[k] for k in (RESIDENTIAL, *COMMERCIAL)), operates)
        ceiling = 1.5 * p.opening_investment * w * LOTS
        residential_limit = int(ceiling * shares[RESIDENTIAL] * residential_finance)
        sales_backing = prior.sales[i] / initial.sales[i]
        lien_backing = stock[EQUIPMENT] / base[EQUIPMENT] if base[EQUIPMENT] else 0.
        if extraction:
            lien_backing *= collateral
        commercial_limit = int(ceiling * commercial_share * min(sales_backing, lien_backing))
        repairs, expansions = _orders(choices, residential_limit, commercial_limit)
        buyer = BuyerPlan(tuple(choices), maintenance, repairs, expansions,
                          pipeline, residential_limit, commercial_limit)
        allowance = sum(buyer.orders)
        decisions.append(portfolio)
        approved.append(allowance)
        limited.append(portfolio.requested - allowance)
        plans.append(buyer)
    return tuple(decisions), tuple(approved), tuple(limited), tuple(plans)
