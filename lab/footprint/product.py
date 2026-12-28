"""Translate booked durable output, usage and repair into material movements."""

from collections import Counter
from dataclasses import dataclass

from lab.products import Result

from .accounts import Activity, Impact
from .physical import Move, Stock, natural


@dataclass(frozen=True, slots=True)
class Recipe:
    model: str
    mass: tuple[tuple[str, int], ...]
    manufacturing_wh: int
    water_litres: int

    def __post_init__(self):
        if (not self.model or not self.mass or len(dict(self.mass)) != len(self.mass)
                or any(not key or not natural(value, positive=True) for key, value in self.mass)
                or not natural(self.manufacturing_wh) or not natural(self.water_litres)):
            raise ValueError('invalid washer manufacturing recipe')


@dataclass(frozen=True, slots=True, order=True)
class Service:
    period: int
    household: int
    requested_kg: int
    delivered_kg: int

    def __post_init__(self):
        if (not natural(self.period, positive=True) or not natural(self.household, positive=True)
                or not natural(self.requested_kg) or not natural(self.delivered_kg)
                or self.delivered_kg > self.requested_kg):
            raise ValueError('invalid service denominator row')

    @property
    def unmet_kg(self):
        return self.requested_kg - self.delivered_kg


@dataclass(frozen=True, slots=True)
class ProductAccount:
    periods: tuple[int, int]
    service: tuple[Service, ...]
    opening: tuple[Stock, ...]
    moves: tuple[Move, ...]
    expected_inventory: tuple[Stock, ...]
    activities: tuple[Activity, ...]

    def __post_init__(self):
        if (len(self.periods) != 2 or self.periods[1] != self.periods[0] + 1
                or len({(row.period, row.household) for row in self.service}) != len(self.service)
                or any(row.period not in self.periods for row in self.service)):
            raise ValueError('invalid product service windows or duplicate household rows')
        first, second = [{row.household for row in self.service if row.period == when} for when in self.periods]
        if first != second:
            raise ValueError('product service windows have different household cohorts')

    @property
    def requested_kg(self):
        return sum(row.requested_kg for row in self.service)

    @property
    def delivered_kg(self):
        return sum(row.delivered_kg for row in self.service)

    @property
    def unmet_kg(self):
        return self.requested_kg - self.delivered_kg


def product_account(result: Result, recipes: tuple[Recipe, ...], *, producer: str, households: str,
                    recover_waste: bool = True) -> ProductAccount:
    """Follow I02 purchases and paid repairs with independent mass recipes."""
    if result.market.status != 'converged' or result.sales_service is None:
        raise ValueError('unresolved product market has no footprint')
    if producer == households or len({row.model for row in recipes}) != len(recipes):
        raise ValueError('product replay needs two regions and distinct recipes')
    designs = {row.model: row for row in recipes}
    period = result.sales_service.period
    machines = {row.serial: row for row in result.closing_machines}
    commissioned = {row.serial: row for row in result.sales_service.machines}
    if (len(machines) != len(result.closing_machines) or len(commissioned) != len(result.sales_service.machines)
            or {sale.serial for sale in result.sales} != machines.keys() or machines.keys() != commissioned.keys()
            or any(machines[sale.serial].owner != sale.buyer
                   or commissioned[sale.serial].owner != sale.buyer
                   or machines[sale.serial].model != commissioned[sale.serial].model for sale in result.sales)):
        raise ValueError('I02 title and machine stock differ')
    cohort = {row.buyer for row in result.market.choices}
    windows = ((period, result.sales_service.outcomes, result.sales_service.machines),
               (period + 1, result.outcomes, result.closing_machines))
    service = []
    for when, outcomes, stock in windows:
        if len(outcomes) != len(cohort) or {row.actor for row in outcomes} != cohort:
            raise ValueError('missing or duplicate I02 service denominator')
        by_serial = {row.serial: row for row in stock}
        for row in outcomes:
            if (not 0 <= row.delivered_kg <= row.requested_kg or row.kilograms_per_cycle != 5):
                raise ValueError('invalid I02 delivered service quantity')
            if row.delivered_cycles:
                machine = by_serial.get(row.serial)
                if (machine is None or machine.user != row.actor or row.service_source != 'installed'
                        or row.delivered_cycles > machine.capacity_cycles or machine.failed_part
                        or row.energy_wh != machine.energy_wh_per_cycle * row.delivered_cycles):
                    raise ValueError('I02 use energy or service does not match the installed machine')
            elif row.energy_wh:
                raise ValueError('I02 electricity without delivered service')
            service.append(Service(when, row.actor, row.requested_kg, row.delivered_kg))
    opening = Counter()
    closing = Counter()
    moves = []
    direct = []
    for sale in result.sales:
        machine = machines[sale.serial]
        if machine.model not in designs:
            raise ValueError(f'no material recipe for {machine.model}')
        recipe = designs[machine.model]
        for material, grams in recipe.mass:
            opening[producer, 'raw', material] += grams
            closing[households, 'installed', material] += grams
            key = f'washer:{sale.serial}:{material}'
            moves.extend((
                Move(f'{key}:make', period, producer, producer, 'raw', 'new', material, grams),
                Move(f'{key}:import', period, producer, households, 'new', 'new', material, grams),
                Move(f'{key}:install', period, households, households, 'new', 'installed', material, grams),
            ))
        direct.append(Activity(f'washer:{sale.serial}', producer, 'manufacture', recipe.manufacturing_wh,
                               Impact(virgin_equivalent_grams=sum(grams for _, grams in recipe.mass),
                                      water_litres=recipe.water_litres)))
    for when, outcomes in ((period, result.sales_service.outcomes), (period + 1, result.outcomes)):
        for row in outcomes:
            direct.append(Activity(f'wash:{when}:{row.actor}', households, 'use', row.energy_wh,
                                   Impact(water_litres=row.delivered_cycles * 10)))

    repairs = tuple(row for row in result.claims if row.delivery.action_result == 'repaired')
    repaired_serials = {(row.buyer, row.serial) for row in repairs}
    observed_repairs = {(row.actor, row.serial) for row in result.outcomes if row.action_result == 'repaired'}
    if len(repairs) != result.used_resources.parts or len(repaired_serials) != len(repairs) or repaired_serials != observed_repairs:
        raise ValueError('I02 repair delivery differs from physical part usage')
    for claim in repairs:
        if dict(designs[machines[claim.serial].model].mass).get('steel', 0) < 500:
            raise ValueError('bearing replacement exceeds installed steel')
        key = f'bearing:{claim.serial}'
        opening[producer, 'raw', 'steel'] += 500
        moves.extend((
            Move(f'{key}:make', period + 1, producer, producer, 'raw', 'parts', 'steel', 500),
            Move(f'{key}:import', period + 1, producer, households, 'parts', 'parts', 'steel', 500),
            Move(f'{key}:remove', period + 1, households, households, 'installed', 'discarded', 'steel', 500),
            Move(f'{key}:fit', period + 1, households, households, 'parts', 'installed', 'steel', 500),
        ))
        direct.append(Activity(key, producer, 'repair', 1000,
                               Impact(virgin_equivalent_grams=500, water_litres=2, discarded_grams=500)))

    # One separate traceable 4 kg legacy unit reaches end of life in both arms.
    opening[households, 'installed', 'steel'] += 4000
    moves.append(Move('legacy:retire', period + 1, households, households,
                      'installed', 'discarded', 'steel', 4000))
    direct.append(Activity('legacy:retire', households, 'retirement', nonpower=Impact(discarded_grams=4000)))
    discarded = 4000 + 500 * len(repairs)
    moves.append(Move('waste:export', period + 1, households, producer,
                      'discarded', 'discarded', 'steel', discarded))
    direct.append(Activity('freight', producer, 'transport', 1000))
    if recover_waste:
        moves.extend((
            Move('waste:recover', period + 1, producer, producer, 'discarded', 'secondary', 'steel', discarded-1000),
            Move('waste:dispose', period + 1, producer, producer, 'discarded', 'landfill', 'steel', 1000),
        ))
        direct.append(Activity('waste:treatment', producer, 'treatment', 1000))
    for material in {key[2] for key in opening if key[1] == 'installed'}:
        closing.setdefault((households, 'installed', material), 0)
    opening_stocks = tuple(Stock(*key, value) for key, value in sorted(opening.items()))
    closing_stocks = tuple(Stock(*key, value) for key, value in sorted(closing.items()))
    return ProductAccount((period, period + 1), tuple(sorted(service)), opening_stocks, tuple(moves),
                          closing_stocks, tuple(direct))
