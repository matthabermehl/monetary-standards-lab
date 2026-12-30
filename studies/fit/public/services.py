"""Public labour, transfers and fixed capital in a closed quarterly appropriation."""

from dataclasses import dataclass, replace
from fractions import Fraction

BPS = 10_000
POPULATION_UNIT = 1_000_000_000


@dataclass(frozen=True, slots=True)
class SectorRule:
    name: str
    jobs_bps: int
    hours_bps: int
    compensation_bps: int
    procurement_bps: int
    capital_bps: int
    depreciation_bps: int
    life: int
    lead: int


@dataclass(frozen=True, slots=True)
class Rules:
    sectors: tuple[SectorRule, ...]
    employment_bps: int = 1873
    hours_bps: int = 1738
    compensation_bps: int = 1230
    wage_share_bps: int = 8308
    procurement_bps: int = 479
    investment_bps: int = 290
    depreciation_bps: int = 276
    ei_bps: int = 120
    pension_bps: int = 490
    child_bps: int = 59
    tax_rate_bps: int = 3200
    public_withholding_bps: int = 2000
    nonlabour_rate_bps: int = 2500


# The final three weights represent allocations of an aggregate opening anchor.
DEFAULT_RULES = Rules((
    SectorRule("federal", 1236, 1472, 1644, 1800, 1500, 1500, 100, 8),
    SectorRule("provincial", 4025, 3896, 3504, 4200, 3800, 3800, 140, 12),
    SectorRule("education", 3234, 3098, 3329, 2700, 3000, 3000, 160, 10),
    SectorRule("municipal", 1505, 1534, 1523, 1300, 1700, 1700, 140, 8),
))


@dataclass(frozen=True, slots=True)
class Transfers:
    ei_ticks: int
    pension_ticks: int
    child_ticks: int

    @property
    def total(self):
        return self.ei_ticks + self.pension_ticks + self.child_ticks

    def within(self, available):
        return Transfers(*_allocate(min(available, self.total), (
            self.ei_ticks, self.pension_ticks, self.child_ticks,
        )))


@dataclass(frozen=True, slots=True)
class SectorOpening:
    rule: SectorRule
    employment: int
    hours: int
    compensation_ticks: int
    procurement_lots: int
    capital_lots: int
    depreciation_lots: int
    capital_stock_lots: int


@dataclass(frozen=True, slots=True)
class Opening:
    rules: Rules
    wage: int
    price: int
    transfers: Transfers
    sectors: tuple[SectorOpening, ...]


@dataclass(frozen=True, slots=True)
class SectorPlan:
    name: str
    employment: int
    hours: int
    wage_ticks: int
    benefit_ticks: int
    payroll_tax_ticks: int
    procurement_lots: int
    capital_requested_lots: int
    capital_due_lots: int

    @property
    def payroll_cash_ticks(self):
        return self.wage_ticks + self.benefit_ticks - self.payroll_tax_ticks


@dataclass(frozen=True, slots=True)
class SectorResult:
    name: str
    employment: int
    hours: int
    wage_ticks: int
    benefit_ticks: int
    payroll_tax_ticks: int
    service_lots: int
    depreciation_lots: int
    procurement_lots: int
    capital_lots: int
    capital_stock_lots: int
    capital_requested_lots: int
    capital_due_lots: int
    deferred_capital_lots: int
    pipeline: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class State:
    period: int
    basis: Opening
    population: int
    price: int
    wage: int
    sectors: tuple[SectorResult, ...]
    transfers: Transfers
    unpaid_transfer_ticks: int = 0


@dataclass(frozen=True, slots=True)
class Plan:
    prior: State
    population: int
    price: int
    wage: int
    sectors: tuple[SectorPlan, ...]
    transfers: Transfers
    business_tax_ticks: int
    nonlabour_tax_ticks: int
    planned_goods_lots: int

    @property
    def tax_ticks(self):
        return self.business_tax_ticks + self.nonlabour_tax_ticks

    @property
    def spending_ticks(self):
        """Maximum requested external cash with the planning-stage lot cap."""
        return (sum(x.payroll_cash_ticks for x in self.sectors) + self.transfers.total
                + self.planned_goods_lots * self.price)


@dataclass(frozen=True, slots=True)
class Result:
    state: State

    @property
    def sectors(self):
        return self.state.sectors

    @property
    def price(self):
        return self.state.price

    @property
    def hours(self):
        return sum(x.hours for x in self.sectors)

    @property
    def employment(self):
        return sum(x.employment for x in self.sectors)

    @property
    def wage_ticks(self):
        return sum(x.wage_ticks for x in self.sectors)

    @property
    def benefit_ticks(self):
        return sum(x.benefit_ticks for x in self.sectors)

    @property
    def compensation_ticks(self):
        return self.wage_ticks + self.benefit_ticks

    @property
    def payroll_tax_ticks(self):
        return sum(x.payroll_tax_ticks for x in self.sectors)

    @property
    def cash_wage_ticks(self):
        return self.wage_ticks - self.payroll_tax_ticks

    @property
    def transfer_ticks(self):
        return self.state.transfers.total

    @property
    def unpaid_transfer_ticks(self):
        return self.state.unpaid_transfer_ticks

    @property
    def service_lots(self):
        return sum(x.service_lots for x in self.sectors)

    @property
    def service_volume(self):
        """Exact opening-weighted hours for cross-period volume calculations."""
        return sum(Fraction(base.compensation_ticks * flow.hours, base.hours * self.state.basis.price)
                   for base, flow in zip(self.state.basis.sectors, self.sectors, strict=True)
                   if base.hours)

    @property
    def service_price(self):
        volume = self.service_volume
        if volume:
            return float(self.compensation_ticks / volume)
        return self.state.basis.price * self.state.wage / self.state.basis.wage

    @property
    def depreciation_lots(self):
        return sum(x.depreciation_lots for x in self.sectors)

    @property
    def depreciation_ticks(self):
        return self.depreciation_lots * self.price

    @property
    def value_added_lots(self):
        return self.service_lots + self.depreciation_lots

    @property
    def value_added_ticks(self):
        return self.compensation_ticks + self.depreciation_ticks

    @property
    def procurement_lots(self):
        return sum(x.procurement_lots for x in self.sectors)

    @property
    def consumption_lots(self):
        return self.value_added_lots + self.procurement_lots

    @property
    def consumption_ticks(self):
        return self.value_added_ticks + self.procurement_lots * self.price

    @property
    def capital_lots(self):
        return sum(x.capital_lots for x in self.sectors)

    @property
    def capital_stock_lots(self):
        return sum(x.capital_stock_lots for x in self.sectors)

    @property
    def gross_spending_ticks(self):
        return (self.compensation_ticks + self.transfer_ticks
                + (self.procurement_lots + self.capital_lots) * self.price)

    @property
    def spending_ticks(self):
        return self.gross_spending_ticks - self.payroll_tax_ticks


def _divide(numerator, denominator):
    """Round nonnegative integer amounts to nearest, with ties rounded up."""
    return (numerator + denominator // 2) // denominator


def _allocate(quantity, weights):
    """Allocate integer amounts proportionally, with a fixed remainder order."""
    total = sum(weights)
    if not total:
        return (0,) * len(weights)
    base, remainders = map(list, zip(*(divmod(quantity * w, total) for w in weights)))
    order = sorted(range(len(weights)), key=remainders.__getitem__, reverse=True)
    for i in order[:quantity - sum(base)]:
        base[i] += 1
    return tuple(base)


def _check_units(*values):
    if any(type(x) is not int for x in values):
        raise ValueError("public service units must be integers")


def _payroll(compensation, rules):
    wages = _divide(compensation * rules.wage_share_bps, BPS)
    return wages, compensation - wages, wages * rules.public_withholding_bps // BPS


def opening(*, gdp_lots, labour_hours, price, wage, labour_jobs=None, capital_stock_lots=None,
            rules=DEFAULT_RULES):
    """Build the operating baseline and already commissioned construction pipeline."""
    labour_jobs = labour_hours if labour_jobs is None else labour_jobs
    _check_units(gdp_lots, labour_hours, labour_jobs, price, wage)
    if min(gdp_lots, labour_hours, labour_jobs, price, wage) <= 0:
        raise ValueError("public opening needs positive GDP, labour, price and wage")
    stock_override = None
    if capital_stock_lots is not None:
        _check_units(capital_stock_lots)
        if capital_stock_lots < 0:
            raise ValueError("negative opening public stock")
        stock_override = _allocate(capital_stock_lots, tuple(
            x.depreciation_bps * x.life for x in rules.sectors
        ))
    shares = (
        (labour_jobs, rules.employment_bps, "jobs_bps"),
        (labour_hours, rules.hours_bps, "hours_bps"),
        (gdp_lots * price, rules.compensation_bps, "compensation_bps"),
        (gdp_lots, rules.procurement_bps, "procurement_bps"),
        (gdp_lots, rules.investment_bps, "capital_bps"),
        (gdp_lots, rules.depreciation_bps, "depreciation_bps"),
    )
    allocations = tuple(_allocate(_divide(level * share, BPS),
                                   tuple(getattr(x, field) for x in rules.sectors))
                        for level, share, field in shares)
    openings = []
    sectors = []
    for i, (rule, (jobs, hours, pay, purchases, investment, depreciation)) in enumerate(zip(
            rules.sectors, zip(*allocations, strict=True), strict=True)):
        stock = depreciation * rule.life if stock_override is None else stock_override[i]
        depreciation = _divide(stock, rule.life)
        openings.append(SectorOpening(
            rule, jobs, hours, pay, purchases, investment, depreciation, stock,
        ))
        wages, benefits, withheld = _payroll(pay, rules)
        sectors.append(SectorResult(
            rule.name, jobs, hours, wages, benefits, withheld, _divide(pay, price),
            depreciation, purchases, investment, stock, investment, investment, 0,
            (investment,) * rule.lead,
        ))
    transfers = Transfers(*(_divide(gdp_lots * price * bps, BPS) for bps in
                            (rules.ei_bps, rules.pension_bps, rules.child_bps)))
    basis = Opening(rules, wage, price, transfers, tuple(openings))
    return State(0, basis, POPULATION_UNIT, price, wage, tuple(sectors), transfers)


def snapshot(state):
    """Return observed public accounts, including the opening stock and flow."""
    return Result(state)


def _planned_payroll(base, hours, wage, basis):
    if hours == 0:
        return 0, 0, 0
    numerator = base.compensation_ticks * hours * wage
    denominator = base.hours * basis.wage
    # Round a positive pay line up to prevent uncovered labour at small scales.
    return _payroll((numerator + denominator - 1) // denominator, basis.rules)


def plan(prior, *, total_labour_hours, market_labour_hours, population_bps, activity_bps,
         price, wage, business_payroll, available_goods_lots, nonlabour_income_ticks=0,
         total_labour_jobs=None, market_labour_jobs=None):
    """Use the dated labour supply, population, wage, realized payroll and tax bases."""
    _check_units(total_labour_hours, market_labour_hours, population_bps, activity_bps,
                 price, wage, business_payroll, available_goods_lots, nonlabour_income_ticks)
    if (min(total_labour_hours, market_labour_hours, business_payroll,
            available_goods_lots, nonlabour_income_ticks) < 0 or min(price, wage) <= 0
            or population_bps <= -BPS or activity_bps < -BPS):
        raise ValueError("invalid public planning inputs")
    if (total_labour_jobs is None) != (market_labour_jobs is None):
        raise ValueError("provide both total and market jobs or neither")
    if total_labour_jobs is not None:
        _check_units(total_labour_jobs, market_labour_jobs)
        if min(total_labour_jobs, market_labour_jobs) < 0:
            raise ValueError("negative job counts")

    basis = prior.basis
    rules = basis.rules
    population = max(1, _divide(prior.population * (BPS + population_bps), BPS))
    desired_jobs = tuple(_divide(x.employment * population, POPULATION_UNIT) for x in basis.sectors)
    desired_hours = tuple(_divide(x.hours * population, POPULATION_UNIT) for x in basis.sectors)
    jobs = desired_jobs
    if total_labour_jobs is not None:
        jobs = _allocate(min(sum(jobs), max(0, total_labour_jobs - market_labour_jobs)), jobs)
        desired_hours = tuple(_divide(h * actual, wanted) if wanted else 0
                              for h, actual, wanted in zip(desired_hours, jobs, desired_jobs, strict=True))
    hours = _allocate(min(sum(desired_hours), max(0, total_labour_hours - market_labour_hours)),
                      desired_hours)

    sectors = []
    for base, old, worker_cap, hour_cap, funded_hours in zip(
            basis.sectors, prior.sectors, jobs, desired_hours, hours, strict=True):
        employed = _divide(worker_cap * funded_hours, hour_cap) if hour_cap else 0
        operating_lots = _divide(base.procurement_lots * funded_hours, base.hours) if base.hours else 0
        # Replacing wear and adding physical capacity follow population. The catch-up
        # term adds one-quarter of the newly implied population-related stock need.
        investment = _divide(base.capital_lots * population, POPULATION_UNIT)
        investment += base.capital_stock_lots * max(0, population_bps) // (4 * BPS)
        due = old.pipeline[0] + old.deferred_capital_lots
        sectors.append(SectorPlan(
            base.rule.name, employed, funded_hours, *_planned_payroll(base, funded_hours, wage, basis),
            operating_lots, investment, due,
        ))
    # Benefits respond to lagged activity. Pensions and child benefits follow the
    # general price quote; EI follows insured wages.
    ei_multiplier = max(5000, min(30_000, BPS - 5 * activity_bps))
    transfers = Transfers(
        _divide(basis.transfers.ei_ticks * population * wage * ei_multiplier,
                POPULATION_UNIT * basis.wage * BPS),
        _divide(basis.transfers.pension_ticks * population * price, POPULATION_UNIT * basis.price),
        _divide(basis.transfers.child_ticks * population * price, POPULATION_UNIT * basis.price),
    )
    tax_rate = max(3000, min(3600, rules.tax_rate_bps + activity_bps // 4))
    planned_lots = min(available_goods_lots, sum(x.procurement_lots + x.capital_due_lots for x in sectors))
    return Plan(
        prior, population, price, wage, tuple(sectors), transfers, business_payroll * tax_rate // BPS,
        nonlabour_income_ticks * rules.nonlabour_rate_bps // BPS, planned_lots,
    )


def _hire(base, proposal, allowance, wage, basis):
    if proposal.payroll_cash_ticks <= allowance:
        return proposal
    lower, upper = 0, proposal.hours
    while lower < upper:
        mid = (lower + upper + 1) // 2
        wages, benefit, withheld = _planned_payroll(base, mid, wage, basis)
        if wages + benefit - withheld <= allowance:
            lower = mid
        else:
            upper = mid - 1
    wages, benefit, withheld = _planned_payroll(base, lower, wage, basis)
    return replace(
        proposal, hours=lower, employment=_divide(proposal.employment * lower, proposal.hours),
        wage_ticks=wages, benefit_ticks=benefit, payroll_tax_ticks=withheld,
        procurement_lots=_divide(base.procurement_lots * lower, base.hours),
    )


def close(prior, planned, *, authorized_budget, available_goods_lots, joint_appropriation=False):
    """Settle within the authorized external cash and allocated domestic goods."""
    _check_units(authorized_budget, available_goods_lots)
    if min(authorized_budget, available_goods_lots) < 0 or prior != planned.prior:
        raise ValueError("invalid public appropriation or stale plan")
    budget = min(authorized_budget, planned.spending_ticks)
    payroll_targets = tuple(x.payroll_cash_ticks for x in planned.sectors)
    payroll_limits = _allocate(min(budget, sum(payroll_targets)), payroll_targets)
    hires = tuple(_hire(base, proposed, limit, planned.wage, prior.basis)
                  for base, proposed, limit in zip(prior.basis.sectors, planned.sectors,
                                                    payroll_limits, strict=True))
    budget -= sum(x.payroll_cash_ticks for x in hires)
    transfers = planned.transfers.within(budget)
    budget -= transfers.total
    lots = min(available_goods_lots, planned.planned_goods_lots, budget // planned.price)
    requested = tuple(x.procurement_lots for x in hires)
    due = tuple(x.capital_due_lots for x in hires)
    operating = min(lots, sum(requested))
    if joint_appropriation:
        # Reserve a proportional claim for projects scheduled this quarter.
        # Rolled arrears cannot displace the next quarter's operating inputs.
        scheduled = sum(x.pipeline[0] for x in prior.sectors)
        if lots < sum(requested)+scheduled:
            operating, _ = _allocate(lots, (sum(requested), scheduled))
    procurement = _allocate(operating, requested)
    capital = _allocate(min(lots - sum(procurement), sum(due)), due)
    sectors = []
    for base, old, hire, purchases, delivery in zip(
            prior.basis.sectors, prior.sectors, hires, procurement, capital, strict=True):
        wear = _divide(old.capital_stock_lots, base.rule.life)
        service = (_divide(base.compensation_ticks * hire.hours, base.hours * prior.basis.price)
                   if base.hours else 0)
        sectors.append(SectorResult(
            hire.name, hire.employment, hire.hours, hire.wage_ticks, hire.benefit_ticks,
            hire.payroll_tax_ticks, service, wear, purchases, delivery,
            old.capital_stock_lots - wear + delivery, hire.capital_requested_lots,
            hire.capital_due_lots, hire.capital_due_lots - delivery,
            old.pipeline[1:] + (hire.capital_requested_lots,),
        ))
    return snapshot(State(
        prior.period + 1, prior.basis, planned.population, planned.price, planned.wage,
        tuple(sectors), transfers, planned.transfers.total - transfers.total,
    ))
