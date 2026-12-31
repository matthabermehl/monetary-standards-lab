"""Controlled project admission and allocation; all settlement funds stay upstream."""

from dataclasses import dataclass, fields, replace

from studies.fit.housing import production
from studies.fit.network.allocation import split
from studies.fit.public import projects as baseline
from studies.fit.renewal import projects as ledger

RESIDENTIAL = baseline.RESIDENTIAL
EQUIPMENT = baseline.EQUIPMENT
IP = baseline.IP
GOVERNMENT = baseline.GOVERNMENT
NONPROFIT = baseline.NONPROFIT
BUSINESS = baseline.BUSINESS
COMMERCIAL = baseline.COMMERCIAL
HousingSignals = baseline.HousingSignals
ResidentialPipeline = baseline.ResidentialPipeline
housing_signals = baseline.housing_signals
remove_public_projects = baseline.remove_public_projects


@dataclass(frozen=True, slots=True)
class BuyerPlan(baseline.BuyerPlan):
    independent_admission: bool = False
    protect_residential: bool = False


@dataclass(frozen=True, slots=True)
class ProjectTrace:
    """Five asset classes, physical lots; approval precedes firm financing."""

    requested: tuple[int, ...]
    approved: tuple[int, ...]
    achieved: tuple[int, ...]
    admission_denied: tuple[int, ...]
    settlement_shortfall: tuple[int, ...]


def _independent_orders(plan):
    """Each class admits its own repairs before its own expansion."""
    requested = tuple(d.replacement.requested for d in plan.decisions)
    commercial = tuple(n if k in COMMERCIAL else 0 for k, n in enumerate(requested))
    repairs = split(min(plan.commercial_limit, sum(commercial)), commercial)
    repairs = (min(plan.residential_limit, requested[RESIDENTIAL]), *repairs[1:])
    requested = tuple(d.expansion.requested for d in plan.decisions)
    commercial = tuple(n if k in COMMERCIAL else 0 for k, n in enumerate(requested))
    expansions = split(min(plan.commercial_limit - sum(repairs[1:]), sum(commercial)), commercial)
    expansions = (min(plan.residential_limit - repairs[RESIDENTIAL], requested[RESIDENTIAL]),
                  *expansions[1:])
    return repairs, expansions


def _delivery(total, plan):
    if type(total) is not int or not 0 <= total <= sum(plan.orders):
        raise ValueError("installation exceeds approved purchases")
    if not getattr(plan, "protect_residential", False):
        return production._delivery(total, plan)
    # Contract priority reallocates a fixed receipt. It cannot add funding,
    # bypass the supplier network, reopen a firm or promise an unfilled lot.
    repairs, expansions = [0] * 5, [0] * 5
    repairs[RESIDENTIAL] = min(total, plan.replacement[RESIDENTIAL])
    total -= repairs[RESIDENTIAL]
    expansions[RESIDENTIAL] = min(total, plan.expansion[RESIDENTIAL])
    total -= expansions[RESIDENTIAL]
    weights = (0, *plan.replacement[1:])
    count = min(total, sum(weights))
    repairs = tuple(a + b for a, b in zip(repairs, split(count, weights), strict=True))
    total -= count
    expansions = tuple(a + b for a, b in zip(
        expansions, split(total, (0, *plan.expansion[1:])), strict=True))
    return repairs, expansions


def installations(actual_by_buyer, plans):
    """Allocate only paid physical receipts, with optional residential priority."""
    if any(plan.orders[GOVERNMENT] for plan in plans):
        raise ValueError("private plans cannot install public capital")
    result = []
    for actual, plan in zip(actual_by_buyer, plans, strict=True):
        repairs, expansions = _delivery(actual, plan)
        result.append(tuple(a + b for a, b in zip(repairs, expansions, strict=True)))
    return tuple(result)


def executions(actual_by_buyer, plans):
    """Physical maintenance ledger for the operations.execute_projects hook."""
    result = []
    for actual, plan in zip(actual_by_buyer, plans, strict=True):
        repairs, expansions = _delivery(actual, plan)
        gaps = tuple(g + d.wear - paid if d.active else 0 for g, d, paid in
                     zip(plan.maintenance, plan.decisions, repairs, strict=True))
        if any(g < d.replacement.backlog for g, d in zip(gaps, plan.decisions, strict=True)):
            raise ArithmeticError("executed replacement exceeds category unmet wear")
        result.append(ledger.Execution(sum(repairs), sum(expansions), sum(gaps)))
    return tuple(result)


def trace(actual_by_buyer, plans):
    """Trace admission and combined credit/capacity shortfalls by asset class."""
    achieved = installations(actual_by_buyer, plans)
    return tuple(ProjectTrace(
        tuple(d.requested for d in p.decisions), p.orders, paid,
        tuple(d.requested - n for d, n in zip(p.decisions, p.orders, strict=True)),
        tuple(n - done for n, done in zip(p.orders, paid, strict=True)))
        for p, paid in zip(plans, achieved, strict=True))


def plan(old, prior, initial, p, policy, oil, potential, normal, producer_gap, active, *,
         stocks, depreciation, intent, housing_factor, prior_plans=(), opening_stocks=None,
         housing=HousingSignals(), residential_market=True, oil_sensitive=True,
         direct_oil=None, independent_admission=False, protect_residential=False):
    """Baseline-compatible dated screening with independently switchable controls.

    direct_oil=False neutralizes the impulse and collateral only. None preserves
    the historical oil_sensitive switch and unrelated demand and equipment inputs.
    Supplier financing and capacity controls belong to upstream settlement.
    """
    if (direct_oil is not None and type(direct_oil) is not bool
            or type(independent_admission) is not bool or type(protect_residential) is not bool):
        raise ValueError("project controls must be boolean")
    if prior_plans and len(prior_plans) != len(baseline.I):
        raise ValueError("expected the prior category plans for all buyers")
    if direct_oil is not None:
        oil_sensitive = direct_oil
    # The inherited planner reconstructs category wear from previous receipts
    # through its repairs-first allocator. Give it the actual category delivery
    # weights, so changed priority cannot silently shift wear between assets.
    previous = []
    for i, item in enumerate(prior_plans):
        if getattr(item, "protect_residential", False) or getattr(item, "independent_admission", False):
            repairs, expansions = _delivery(prior.investment[i], item)
            item = replace(item, replacement=repairs, expansion=expansions)
        previous.append(item)
    decisions, orders, cuts, plans = baseline.plan(
        old, prior, initial, p, policy, oil, potential, normal, producer_gap, active,
        stocks=stocks, depreciation=depreciation, intent=intent, housing_factor=housing_factor,
        prior_plans=tuple(previous), opening_stocks=opening_stocks, housing=housing,
        residential_market=residential_market, oil_sensitive=oil_sensitive)
    if not (independent_admission or protect_residential):
        return decisions, orders, cuts, plans
    governed = []
    for item in plans:
        values = {f.name: getattr(item, f.name) for f in fields(baseline.BuyerPlan)}
        if independent_admission:
            values["replacement"], values["expansion"] = _independent_orders(item)
        governed.append(BuyerPlan(**values, independent_admission=independent_admission,
                                 protect_residential=protect_residential))
    plans = tuple(governed)
    orders = tuple(sum(item.orders) for item in plans)
    cuts = tuple(d.requested - n for d, n in zip(decisions, orders, strict=True))
    return decisions, orders, cuts, plans
