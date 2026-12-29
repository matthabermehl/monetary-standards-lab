"""Synthetic two-generation real household budgets with addressed family draws."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from itertools import product
from random import Random
from statistics import mean


@dataclass(frozen=True)
class Conditions:
    price_change_bp: int
    job_loss_risk_bp: int
    job_loss_income: int
    recession: bool


PRICE_CHANGE_BP = {"fiat": 200, "btc": -200, "btc_backed": 0}
JOB_LOSS_RISK_BP = {
    "low": {"normal": 500, "recession": 1_800},
    "medium": {"normal": 650, "recession": 2_050},
    "high": {"normal": 800, "recession": 2_500},
}
JOB_LOSS_INCOME = {"low": 95, "medium": 115, "high": 140}
CITY_RENTS = {"flexible": 132, "constrained": 235}
CYCLES = ("normal", "recession")
BEHAVIORS = ("fixed", "responsive")
SEEDS = (11, 29, 47)
MOVE_COST = 36
ADULT_NEEDS = 165
CHILD_NEEDS = 42


@dataclass(frozen=True)
class Person:
    skill: int
    job_draw: int
    move_draw: int


@dataclass(frozen=True)
class Founder:
    opening_wealth: int
    city: bool
    person: Person
    birth_draws: tuple[int, int]
    children: tuple[Person, Person, Person]


@dataclass(frozen=True)
class Stage:
    moved: bool
    city: bool
    unemployed: bool
    housing_due: int
    housing_paid: int
    resources: int


@dataclass(frozen=True)
class ChildOutcome:
    inherited: int
    education: int
    wealth: int
    moved: bool


@dataclass(frozen=True)
class FamilyOutcome:
    stage: Stage
    essential_service: int
    bequest: int
    children: tuple[ChildOutcome, ...]


def cases():
    for regime, housing, cycle, fertility, migration, protection, risk, seed in product(
        PRICE_CHANGE_BP, CITY_RENTS, CYCLES, BEHAVIORS, BEHAVIORS,
        JOB_LOSS_INCOME, JOB_LOSS_RISK_BP, SEEDS,
    ):
        yield {
            "regime": regime,
            "housing_supply": housing,
            "cycle": cycle,
            "fertility": fertility,
            "migration": migration,
            "income_protection": protection,
            "job_loss_risk": risk,
            "seed": seed,
        }


def _founder(seed, family_id):
    # Reserve every potential child draw even if that child is absent.
    rng = Random(f"mobility-v1:{seed}:{family_id}")

    def person():
        return Person(rng.randrange(100), rng.randrange(10_000), rng.randrange(10_000))

    opening_wealth = 10 + 1_900 * rng.randrange(10_000) ** 4 // 10_000 ** 4
    return Founder(
        opening_wealth, rng.randrange(100) < 60, person(),
        (rng.randrange(10_000), rng.randrange(10_000)),
        (person(), person(), person()),
    )


def _spend(resources, costs):
    paid = []
    for cost in costs:
        payment = min(resources, cost)
        paid.append(payment)
        resources -= payment
    return tuple(paid), resources


def _divide(resources, count):
    portion, remainder = divmod(resources, count)
    return tuple(portion + (index < remainder) for index in range(count))


def _rent(city, city_rent):
    return city_rent if city else 94


def _job_risk(city, conditions):
    return conditions.job_loss_risk_bp - (300 if city else 0)


def _employed_income(skill, city, recession):
    return 245 + 3 * skill + (90 if city else 0) - (40 if recession else 0)


def _expected_surplus_bp(skill, city, city_rent, conditions):
    risk = _job_risk(city, conditions)
    pay = _employed_income(skill, city, conditions.recession)
    return (10_000 - risk) * pay + risk * conditions.job_loss_income - 10_000 * _rent(city, city_rent)


def _real_carry(cash, price_change_bp):
    return cash * 10_000 // (10_000 + price_change_bp)


def _stage(person, cash, city, city_rent, conditions, migration):
    carry = _real_carry(cash, conditions.price_change_bp)
    if migration == "responsive":
        origin = _expected_surplus_bp(person.skill, city, city_rent, conditions)
        destination = _expected_surplus_bp(person.skill, not city, city_rent, conditions)
        threshold = MOVE_COST + person.move_draw // 200
        wants_move = destination - origin >= 10_000 * threshold
    else:
        wants_move = person.move_draw < 1_400

    moved = wants_move and carry >= MOVE_COST
    if moved:
        carry -= MOVE_COST
        city = not city
    unemployed = person.job_draw < _job_risk(city, conditions)
    wage = _employed_income(person.skill, city, conditions.recession)
    income = conditions.job_loss_income if unemployed else wage
    rent = _rent(city, city_rent)
    (housing_paid,), remaining = _spend(carry + income, (rent,))
    return Stage(moved, city, unemployed, rent, housing_paid, remaining)


def _births(founder, stage, fertility):
    births = 1
    for preference, base_threshold in zip(founder.birth_draws, (5_700, 3_550), strict=True):
        threshold = base_threshold
        if fertility == "responsive":
            # The payment after the extra birth and a reserve enter a bounded propensity.
            margin = stage.resources - ADULT_NEEDS - CHILD_NEEDS * (births + 1) - 90
            threshold += 18 * margin - (1_800 if stage.unemployed else 0)
        if preference >= max(0, min(10_000, threshold)):
            break
        births += 1
    return births


def _family(founder, city_rent, conditions, fertility, migration):
    stage = _stage(founder.person, founder.opening_wealth, founder.city,
                   city_rent, conditions, migration)
    births = _births(founder, stage, fertility)
    (_, children_paid), after_needs = _spend(stage.resources, (ADULT_NEEDS, CHILD_NEEDS * births))
    # Each education unit consumes one unit of parental resources.
    education_pool = min(85 * births, max(0, after_needs - 90) // 4)
    bequest = after_needs - education_pool
    inheritances = _divide(bequest, births)
    education = _divide(education_pool, births)
    children = []
    for potential, inheritance, service in zip(founder.children[:births], inheritances, education, strict=True):
        skill = (founder.person.skill + 2 * potential.skill) // 3 + service // 9
        person = Person(skill, potential.job_draw, potential.move_draw)
        adult_stage = _stage(person, inheritance, stage.city, city_rent, conditions, migration)
        _, wealth = _spend(adult_stage.resources, (ADULT_NEEDS,))
        children.append(ChildOutcome(inheritance, service, wealth, adult_stage.moved))
    return FamilyOutcome(stage, children_paid, bequest, tuple(children))


def _ranks(values, reference):
    ordered = sorted(reference)
    return [(bisect_left(ordered, value) + bisect_right(ordered, value)) / (2 * len(ordered))
            for value in values]


def _top10_share(values):
    ordered = sorted(values, reverse=True)
    whole, part = divmod(len(ordered), 10)
    top = sum(ordered[:whole]) + part * ordered[whole] / 10
    total = sum(ordered)
    return top / total if total else 0.0


def run(*, regime, housing_supply, cycle, fertility, migration, income_protection, job_loss_risk, seed):
    if cycle not in CYCLES or fertility not in BEHAVIORS or migration not in BEHAVIORS:
        raise ValueError("unsupported mobility cycle or behavioral rule")

    founders = [_founder(seed, index) for index in range(160)]
    conditions = Conditions(
        PRICE_CHANGE_BP[regime], JOB_LOSS_RISK_BP[job_loss_risk][cycle],
        JOB_LOSS_INCOME[income_protection], cycle == "recession",
    )
    city_rent = CITY_RENTS[housing_supply]
    families = [
        _family(founder, city_rent, conditions, fertility, migration)
        for founder in founders
    ]
    opening = [founder.opening_wealth for founder in founders]
    oldest = [family.children[0].wealth for family in families]
    children = [child for family in families for child in family.children]
    child_wealth = [child.wealth for child in children]
    starting_ranks = _ranks(opening, opening)
    oldest_ranks = _ranks(oldest, oldest)
    pooled_oldest_ranks = _ranks(oldest, child_wealth)
    bottom = [index for index, rank in enumerate(starting_ranks) if rank < 0.25]
    housing_cost = sum(family.stage.housing_due for family in families)

    return {
        "founders": len(founders),
        "children": len(children),
        "bottom_origin_founders": len(bottom),
        "births_per_founder": len(children) / len(founders),
        "parent_job_loss_rate": mean(family.stage.unemployed for family in families),
        "parent_move_rate": mean(family.stage.moved for family in families),
        "parent_city_share": mean(family.stage.city for family in families),
        "child_move_rate": mean(child.moved for child in children),
        "parent_rent_due_mean": housing_cost / len(families),
        "parent_housing_payment_share": sum(family.stage.housing_paid for family in families) / housing_cost,
        "parent_rent_shortfall_rate": mean(family.stage.housing_paid < family.stage.housing_due for family in families),
        "child_essential_service_share": sum(family.essential_service for family in families) / (CHILD_NEEDS * len(children)),
        "education_per_child": mean(child.education for child in children),
        "bequest_per_founder": mean(family.bequest for family in families),
        "inheritance_per_child": mean(child.inherited for child in children),
        "child_wealth_mean": mean(child_wealth),
        "opening_top10_wealth_share": _top10_share(opening),
        "oldest_top10_wealth_share": _top10_share(oldest),
        "all_children_top10_wealth_share": _top10_share(child_wealth),
        "oldest_mean_absolute_rank_move": mean(abs(end - start) for start, end in zip(starting_ranks, oldest_ranks, strict=True)),
        "oldest_bottom_to_top_half_share": mean(oldest_ranks[index] >= 0.5 for index in bottom),
        "oldest_bottom_to_top_half_share_pooled": mean(pooled_oldest_ranks[index] >= 0.5 for index in bottom),
        "oldest_mean_pooled_rank_shift": mean(pooled_ranks - matched for matched, pooled_ranks in zip(oldest_ranks, pooled_oldest_ranks, strict=True)),
    }
