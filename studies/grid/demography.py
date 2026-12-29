"""Synthetic long-horizon demographic and contract-accounting screen."""

from dataclasses import dataclass
from functools import cache
from itertools import product
from math import sqrt


AXES = {
    "fertility": (0.8, 1.2, 1.6, 2.1, 2.5, 3.0),
    "migration": ("negative", "zero", "replacement", "positive"),
    "productivity": (0.0, 0.005, 0.01, 0.02, 0.04),
    "longevity": ("stable", "moderate", "substantial"),
    "pension": ("payg", "funded", "hybrid"),
    "housing": ("flexible", "constrained"),
    "mortgage": ("fixed_nominal", "indexed", "income_linked"),
    "money": ("fiat", "btc", "btc_backed"),
    "credit": ("market", "capped", "stabilization"),
    "years": (50, 100, 150),
}
PENSION_AXES = {
    "fertility": AXES["fertility"],
    "productivity": AXES["productivity"],
    "pension": AXES["pension"],
    "contribution_ceiling": (0.12, 0.20),
    "opening_fund": ("empty", "legacy"),
    "years": AXES["years"],
}
LAST_YEAR = max(AXES["years"])
ADULT_SURVIVAL = 20 / 21
WAGE_SHARE = 0.65
CREDIT_IN_SPENDING_STOCK = 0.50
START_CREDIT_PER_BASE = 0.75
MORTGAGE_YEARS = 30

# (Achieved CPI target, nominal base growth). None means there is no CPI target.
MONEY_PATHS = {
    "fiat": (0.02, None),
    "btc": (None, 0.0),
    "btc_backed": (None, 0.02),
}



def cases():
    """Yield one deterministic flat input row for each factorial cell."""
    for values in product(*AXES.values()):
        yield dict(zip(AXES, values, strict=True))


def pension_cases():
    """Yield matched contribution and inheritance sensitivities."""
    for values in product(*PENSION_AXES.values()):
        yield dict(zip(PENSION_AXES, values, strict=True))


@dataclass(frozen=True, slots=True)
class Population:
    children: float
    workers: float
    retirees: float

    @property
    def total(self):
        return self.children + self.workers + self.retirees

    @property
    def old_age_dependency(self):
        return self.retirees / self.workers

    @property
    def housing_demand(self):
        return 0.20 * self.children + 0.50 * self.workers + 0.60 * self.retirees


def _population(cohorts):
    return Population(sum(cohorts[:20]), sum(cohorts[20:65]), sum(cohorts[65:]))


@cache
def _population_path(fertility, migration, longevity):
    extension = {"stable": 0, "moderate": 5, "substantial": 10}[longevity]
    cohorts = [1.0] * 20 + [ADULT_SURVIVAL] * 65 + [0.0] * 10
    opening = _population(cohorts)
    path = [opening]
    for year in range(1, LAST_YEAR + 1):
        previous = path[-1]
        cohorts = [0.0, *cohorts[:-1]]
        cohorts[20] *= ADULT_SURVIVAL
        age_limit = 85 + extension * min(year / 50, 1)
        cutoff = int(age_limit)
        if cutoff < len(cohorts):
            # A fractional final age retains that fraction of its entering cohort.
            cohorts[cutoff] *= age_limit - cutoff
            cohorts[cutoff + 1:] = [0.0] * (len(cohorts) - cutoff - 1)

        if migration == "negative":
            eligible = sum(cohorts[20:40])
            retention = 1 - min(0.002 * previous.total / eligible, 1) if eligible else 1
            cohorts[20:40] = [n * retention for n in cohorts[20:40]]
        elif migration == "replacement":
            arrivals = max(0.0, opening.workers - sum(cohorts[20:65]))
            cohorts[20:40] = [n + arrivals / 20 for n in cohorts[20:40]]
        elif migration == "positive":
            arrivals = 0.005 * previous.total
            cohorts[20:40] = [n + arrivals / 20 for n in cohorts[20:40]]

        cohorts[0] = fertility * 0.5 * sum(cohorts[20:40]) / 20
        path.append(_population(cohorts))
    return tuple(path)


@cache
def _real_path(fertility, migration, longevity, productivity):
    population = _population_path(fertility, migration, longevity)
    worker_productivity = ((1 + productivity) ** year for year in range(len(population)))
    return tuple(
        (per_worker, cohorts.workers * per_worker)
        for cohorts, per_worker in zip(population, worker_productivity, strict=True)
    )


@dataclass(frozen=True, slots=True)
class Housing:
    shortfall: float
    price_to_wage_index: float


@cache
def _housing_path(fertility, migration, longevity, housing):
    population = _population_path(fertility, migration, longevity)
    supply = previous_demand = population[0].housing_demand
    path = []
    for cohorts in population:
        change = 0.5 * (previous_demand - supply)
        supply += min(change, 0.005 * supply) if housing == "constrained" else change
        demand = cohorts.housing_demand
        path.append(Housing(max(0.0, 1 - supply / demand), sqrt(demand / supply)))
        previous_demand = demand
    return tuple(path)


@dataclass(frozen=True, slots=True)
class Pension:
    unpaid: float
    worker_contributions: float
    assets_to_output: float
    capital_payer_share: float


@cache
def _pension_path(
    fertility, migration, longevity, productivity, pension,
    payg_ceiling=0.20, funded_rate=0.12, opening_assets_per_payroll=0.0,
):
    funded_share = {"payg": 0.0, "funded": 1.0, "hybrid": 0.5}[pension]
    population = _population_path(fertility, migration, longevity)
    output = _real_path(fertility, migration, longevity, productivity)
    opening_output = output[0][1]
    assets = funded_share * opening_assets_per_payroll * WAGE_SHARE * opening_output
    # Opening stocks precede any recurring contributions, benefits or returns.
    path = [Pension(0.0, 0.0, assets / opening_output, 0.0)]
    for cohorts, (output_per_worker, real_output) in zip(population[1:], output[1:], strict=True):
        payroll = WAGE_SHARE * real_output
        owed = 0.35 * WAGE_SHARE * output_per_worker * cohorts.retirees
        payg = min((1 - funded_share) * owed, (1 - funded_share) * payg_ceiling * payroll)
        saving = funded_share * funded_rate * payroll
        capital_budget = 0.70 * (real_output - payroll)
        net_return = min(0.02 * assets, capital_budget)
        principal = min(
            assets,
            max(0.0, funded_share * owed - saving - net_return),
            capital_budget - net_return,
        )
        funded_from_current = min(funded_share * owed, saving + net_return)
        funded = funded_from_current + principal
        # Surplus savings or returns buy new claims. Principal redemptions sell existing claims.
        assets = (assets - principal) + (saving + net_return - funded_from_current)
        path.append(Pension(
            max(0.0, 1 - (payg + funded) / owed) if owed else 0.0,
            (payg + saving) / payroll,
            assets / real_output,
            (net_return + principal) / (real_output - payroll),
        ))
    return tuple(path)


@dataclass(frozen=True, slots=True)
class Money:
    price: float
    credit_growth: float
    credit_to_nominal_output: float
    levy_share: float
    base_index: float


def _market_credit_ratio(output, opening_output):
    return min(2.50, START_CREDIT_PER_BASE * sqrt(output / opening_output))


def _fixed_base_credit(base, credit_ratio, previous_credit, credit_rule):
    market_credit = base * credit_ratio
    if credit_rule == "capped":
        return min(market_credit, 1.025 * previous_credit), 0.0
    if credit_rule == "stabilization":
        # Solve the nominal 1%-of-payroll fee ceiling at the resulting price.
        budget_factor = 0.01 * WAGE_SHARE
        fee_ceiling = budget_factor * (base + CREDIT_IN_SPENDING_STOCK * market_credit) / (
            1 - budget_factor * CREDIT_IN_SPENDING_STOCK
        )
        fee = min(max(0.0, previous_credit - market_credit), fee_ceiling)
        return market_credit + fee, fee
    return market_credit, 0.0


def _targeting_supply(nominal_output, credit_ratio, previous_credit, credit_rule):
    # At velocity one, base plus spendable credit must match target nominal output.
    market_loading = 1 + CREDIT_IN_SPENDING_STOCK * credit_ratio
    market_credit = credit_ratio * nominal_output / market_loading
    credit = market_credit
    fee = 0.0
    if credit_rule == "capped":
        credit = min(market_credit, 1.025 * previous_credit)
    elif credit_rule == "stabilization":
        nominal_fee_budget = 0.01 * WAGE_SHARE * nominal_output
        fee = min(max(0.0, previous_credit - market_credit) * market_loading, nominal_fee_budget)
        credit += fee / market_loading

    base = nominal_output - CREDIT_IN_SPENDING_STOCK * credit
    if base <= 0:
        raise ValueError("CPI target requires a nonpositive monetary base")
    return base, credit, fee


@cache
def _money_path(fertility, migration, longevity, productivity, money_parameters, credit_rule):
    cpi_target, base_growth = money_parameters
    output = _real_path(fertility, migration, longevity, productivity)
    opening_output = output[0][1]
    opening_base = opening_output / (1 + CREDIT_IN_SPENDING_STOCK * START_CREDIT_PER_BASE)
    private_credit = START_CREDIT_PER_BASE * opening_base
    path = [Money(1.0, 0.0, private_credit / opening_output, 0.0, 1.0)]
    for year, (_, real_output) in enumerate(output[1:], 1):
        credit_ratio = _market_credit_ratio(real_output, opening_output)
        if cpi_target is None:
            base = opening_base * (1 + base_growth) ** year
            next_credit, fee = _fixed_base_credit(base, credit_ratio, private_credit, credit_rule)
        else:
            target_nominal_output = (1 + cpi_target) ** year * real_output
            base, next_credit, fee = _targeting_supply(
                target_nominal_output, credit_ratio, private_credit, credit_rule,
            )
        nominal_output = base + CREDIT_IN_SPENDING_STOCK * next_credit
        path.append(Money(
            nominal_output / real_output,
            next_credit / private_credit - 1,
            next_credit / nominal_output,
            fee / (WAGE_SHARE * nominal_output),
            base / opening_base,
        ))
        private_credit = next_credit
    return tuple(path)


@cache
def _mortgage_path(fertility, migration, longevity, productivity, housing, mortgage, money_parameters, credit):
    output = _real_path(fertility, migration, longevity, productivity)
    dwellings = _housing_path(fertility, migration, longevity, housing)
    if mortgage == "fixed_nominal":
        prices = _money_path(fertility, migration, longevity, productivity, money_parameters, credit)
        scales = (per_worker * point.price for (per_worker, _), point in zip(output, prices, strict=True))
    elif mortgage == "indexed":
        scales = (per_worker for per_worker, _ in output)
    else:
        scales = (1.0,) * len(output)
    quotes = [1.0] * (MORTGAGE_YEARS - 1)
    rolling_quotes = sum(quotes)
    burdens = []
    for year, (dwelling, scale) in enumerate(zip(dwellings, scales, strict=True)):
        # Contract quote divided by its scale today measures service as a share of gross wages.
        quote = dwelling.price_to_wage_index * scale
        quotes.append(quote)
        rolling_quotes += quote
        if year:
            rolling_quotes -= quotes[year - 1]
        burdens.append(0.20 * rolling_quotes / (MORTGAGE_YEARS * scale))
    return tuple(burdens)


def run(*, fertility, migration, productivity, longevity, pension, housing, mortgage, money, credit, years):
    """Return synthetic horizon levels and annual peaks for one factorial cell."""
    demography = (fertility, migration, longevity)
    real_inputs = (*demography, productivity)
    money_parameters = MONEY_PATHS[money]
    cohort = _population_path(*demography)
    real = _real_path(*real_inputs)
    dwellings = _housing_path(*demography, housing)
    pensions = _pension_path(*real_inputs, pension)
    prices = _money_path(*real_inputs, money_parameters, credit)
    mortgage_price_inputs = (money_parameters, credit) if mortgage == "fixed_nominal" else (None, None)
    mortgages = _mortgage_path(*real_inputs, housing, mortgage, *mortgage_price_inputs)
    current = cohort[years]
    opening = cohort[0]
    output_index = real[years][1] / real[0][1]
    end = years + 1
    pension_end = pensions[years]
    money_end = prices[years]

    return {
        "population": current.total,
        "children": current.children,
        "workers": current.workers,
        "retirees": current.retirees,
        "old_age_dependency": current.old_age_dependency,
        "peak_old_age_dependency": max(point.old_age_dependency for point in cohort[1:end]),
        "real_output_index": output_index,
        "real_output_per_capita_index": output_index * opening.total / current.total,
        "housing_shortfall_share": dwellings[years].shortfall,
        "peak_housing_shortfall_share": max(point.shortfall for point in dwellings[1:end]),
        "pension_unpaid_share": pension_end.unpaid,
        "peak_pension_unpaid_share": max(point.unpaid for point in pensions[1:end]),
        "worker_pension_share": pension_end.worker_contributions,
        "pension_assets_to_output": pension_end.assets_to_output,
        "pension_capital_payer_share": pension_end.capital_payer_share,
        "cpi_index": money_end.price,
        "money_velocity_index": 1.0,
        "monetary_base_index": money_end.base_index,
        "peak_credit_growth": max(point.credit_growth for point in prices[1:end]),
        "credit_to_nominal_output": money_end.credit_to_nominal_output,
        "stabilization_levy_share": money_end.levy_share,
        "peak_stabilization_levy_share": max(point.levy_share for point in prices[1:end]),
        "mortgage_service_share": mortgages[years],
        "peak_mortgage_service_share": max(mortgages[1:end]),
        "peak_worker_commitments_share": max(
            mortgage_share + benefits.worker_contributions + price.levy_share
            for mortgage_share, benefits, price in zip(
                mortgages[1:end], pensions[1:end], prices[1:end], strict=True,
            )
        ),
    }


def pension_run(*, fertility, productivity, pension, contribution_ceiling, opening_fund, years):
    """Compare pension systems at common contribution rates and two opening asset conditions."""
    inherited_assets_per_payroll = {"empty": 0.0, "legacy": 2.0}[opening_fund]
    pensions = _pension_path(
        fertility, "zero", "stable", productivity, pension,
        contribution_ceiling, contribution_ceiling, inherited_assets_per_payroll,
    )
    population = _population_path(fertility, "zero", "stable")
    output = _real_path(fertility, "zero", "stable", productivity)
    final = pensions[years]
    annual = pensions[1:years + 1]
    return {
        "opening_legacy_transfer_to_output": pensions[0].assets_to_output,
        "pension_unpaid_share": final.unpaid,
        "peak_pension_unpaid_share": max(point.unpaid for point in annual),
        "worker_pension_share": final.worker_contributions,
        "peak_worker_pension_share": max(point.worker_contributions for point in annual),
        "pension_assets_to_output": final.assets_to_output,
        "pension_capital_payer_share": final.capital_payer_share,
        "peak_pension_capital_payer_share": max(point.capital_payer_share for point in annual),
        "old_age_dependency": population[years].old_age_dependency,
        "real_output_index": output[years][1] / output[0][1],
    }
