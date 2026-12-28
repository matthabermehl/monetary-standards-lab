"""A bounded product, trade and payment footprint with explicit service denominators."""

from collections import Counter
from dataclasses import dataclass, fields, replace
from fractions import Fraction

from lab.products import example as product_example, run as run_products

from .accounts import Activity, FinalUse, Grid, IO, IOAccount, Impact, Sector, input_output
from .infrastructure import Hardware, Infrastructure, Mining, Window
from .physical import Materials, Stock, balance
from .product import ProductAccount, Recipe, product_account


@dataclass(frozen=True, slots=True)
class Account:
    product: ProductAccount
    physical: Materials
    other_consumption: IOAccount
    payments: Infrastructure
    grid_factors: tuple[Grid, ...]
    factor: str
    product_impact: Impact
    payment_impact: Impact
    common_payment_impact: Impact
    activities: tuple[Activity, ...]
    by_stage: tuple[tuple[str, Impact], ...]
    by_region: tuple[tuple[str, Impact], ...]

    @property
    def nonfinancial(self):
        return self.product_impact + self.other_consumption.footprint

    @property
    def whole(self):
        return self.nonfinancial + self.payment_impact

    @property
    def per_delivered_kg(self):
        if self.product.delivered_kg:
            return self.whole * Fraction(1, self.product.delivered_kg)

    @property
    def incremental_payment(self):
        return self.payment_impact - self.common_payment_impact


def _stocks(rows):
    totals = Counter()
    for row in rows:
        totals[row.key] += row.grams
    return tuple(Stock(*key, grams) for key, grams in sorted(totals.items()))


def account(product: ProductAccount, infrastructure: Infrastructure, tables: IO,
            uses: tuple[FinalUse, ...], grid: tuple[Grid, ...], *, factor='average') -> Account:
    """Close physical mass before calculating the mutually exclusive footprints."""
    grids = {row.region: row for row in grid}
    if not grids or len(grids) != len(grid):
        raise ValueError('missing or duplicate grid factors')
    bounds = infrastructure.window.start_period, infrastructure.window.end_period
    if (product.periods != bounds or any(not bounds[0] <= row.period <= bounds[1]
                                         for row in (*product.service, *product.moves))):
        raise ValueError('product and infrastructure windows do not match')
    if len({row.household for row in product.service}) != infrastructure.window.population:
        raise ValueError('product and infrastructure household populations do not match')
    opening, moves, closing = list(product.opening), list(product.moves), list(product.expected_inventory)
    for hardware in infrastructure.hardware:
        equipment_open, equipment_moves, equipment_close = hardware.physical(infrastructure.window)
        opening.extend(equipment_open)
        moves.extend(equipment_moves)
        closing.append(equipment_close)
    physical = balance(tuple(grids), _stocks(opening), tuple(sorted(moves, key=lambda row: row.period)),
                       expected=_stocks(closing))
    monetary = infrastructure.activities()
    activities = product.activities + monetary
    io_account = input_output(tables, uses, activities, grids, factor)

    stage, region = {}, {}
    for row in activities:
        value = row.footprint(grids, factor)
        stage[row.stage] = stage.get(row.stage, Impact()) + value
        region[row.region] = region.get(row.region, Impact()) + value
    for key, value in io_account.by_origin:
        region[key] = region.get(key, Impact()) + value
    stage['other consumption'] = io_account.footprint
    product_impact = sum((row.footprint(grids, factor) for row in product.activities), Impact())
    payment_impact = sum((row.footprint(grids, factor) for row in monetary), Impact())
    common = sum((row.footprint(grids, factor) for row in infrastructure.common), Impact())
    ordered_grid = tuple(sorted(grid, key=lambda row: row.region))
    result = Account(product, physical, io_account, infrastructure, ordered_grid, factor, product_impact,
                     payment_impact, common, activities, tuple(sorted(stage.items())), tuple(sorted(region.items())))
    if (sum(stage.values(), Impact()) != result.whole or sum(region.values(), Impact()) != result.whole
            or result.product_impact.discarded_grams + result.payment_impact.discarded_grams
            != physical.waste_generated_grams):
        raise ValueError('stage, region or product and equipment waste accounts disagree')
    return result


@dataclass(frozen=True, slots=True)
class Comparison:
    engineering_saving: Impact | None
    realized_nonfinancial_saving: Impact
    extra_infrastructure: Impact
    net_saving: Impact
    nonfinancial_rebound: tuple[tuple[str, Fraction], ...]
    whole_system_rebound: tuple[tuple[str, Fraction], ...]
    break_even_grams_co2e: Fraction | None
    limits: tuple[str, ...]

    @property
    def rebound(self):
        """CO2e rebound before the incremental payment footprint."""
        return dict(self.nonfinancial_rebound).get('co2e_grams')

    @property
    def net_grams_co2e(self):
        return self.net_saving.co2e_grams

    @property
    def net_saving_claimable(self):
        return (not self.limits and self.rebound is not None and self.net_grams_co2e > 0)


def _services(left, right, *, equal_delivery):
    a = {(row.household, row.period): (row.requested_kg, row.delivered_kg) for row in left.product.service}
    b = {(row.household, row.period): (row.requested_kg, row.delivered_kg) for row in right.product.service}
    if not a or a.keys() != b.keys() or not left.product.delivered_kg or not right.product.delivered_kg:
        return False
    for key, (requested, delivered) in a.items():
        target, actual = b[key]
        if requested != target or (delivered != actual if equal_delivery else delivered > actual):
            return False
    return True


def compare(baseline: Account, engineering: Account, realized: Account) -> Comparison:
    """Return absolute deltas even when a comparable-saving claim is unavailable."""
    limits = []
    equal = _services(baseline, engineering, equal_delivery=True)
    comparable = _services(baseline, realized, equal_delivery=False)
    if not equal:
        limits.append('unequal_engineering_service')
    if not comparable:
        limits.append('realized_service_loss_or_changed_cohort')
    worlds = (baseline, engineering, realized)
    if any(row.payments.window != baseline.payments.window for row in worlds[1:]):
        limits.append('unmatched_monetary_service')
    common = {row.key: row for row in baseline.payments.common}
    if any({row.key: row for row in account.payments.common} != common for account in worlds[1:]):
        limits.append('unmatched_common_banking')
    if any((row.factor, row.grid_factors) != (baseline.factor, baseline.grid_factors) for row in worlds[1:]):
        limits.append('unmatched_grid_basis')
    if any(row.physical.pending_waste_grams for row in worlds):
        limits.append('unprocessed_waste')
    if any(getattr(engineering.other_consumption, attr) != getattr(baseline.other_consumption, attr)
           for attr in ('footprint', 'final_demand', 'imported_final_use', 'imported_intermediates')):
        limits.append('engineering_other_consumption_changed')
    g = (baseline.nonfinancial - engineering.nonfinancial if equal and
         'engineering_other_consumption_changed' not in limits else None)
    realized_delta = baseline.nonfinancial - realized.nonfinancial
    monetary_delta = realized.payment_impact - baseline.payment_impact
    net = realized_delta - monetary_delta
    engineering_fields = tuple((field.name, getattr(g, field.name)) for field in fields(Impact)
                               if not limits and g is not None and getattr(g, field.name) > 0)
    nonfinancial = tuple((key, 1 - Fraction(getattr(realized_delta, key), saved))
                         for key, saved in engineering_fields)
    whole = tuple((key, 1 - Fraction(getattr(net, key), saved)) for key, saved in engineering_fields)
    break_even = None
    if not limits and g is not None and g.co2e_grams > 0 and realized_delta.co2e_grams > 0:
        break_even = realized_delta.co2e_grams
    return Comparison(g, realized_delta, monetary_delta, net, nonfinancial, whole, break_even, tuple(limits))


HOME, FACTORY = 'home', 'factory'
GRID = (Grid(HOME, 0, 50), Grid(FACTORY, 1000, 1500))
RECIPES = (Recipe('sealed', (('steel', 30_000), ('copper', 1000)), 60_000, 80),
           Recipe('modular', (('steel', 30_000), ('copper', 1000)), 10_000, 80))
TABLE = IO((Sector('home services', Activity('io:home', HOME, 'other consumption', 250,
                                            Impact(water_litres=1))),
            Sector('factory goods', Activity('io:factory', FACTORY, 'other consumption', 875,
                                             Impact(virgin_equivalent_grams=20, water_litres=2)))),
           ((0, Fraction(1, 4)), (Fraction(1, 2), 0)))


def payment_example(bitcoin: bool):
    window = Window(2, 1, 2, 20, 20, Fraction(1), 'final retail settlement')
    common = (Activity('common-banking', FACTORY, 'common banking', 10_000),)
    hardware = (Hardware('payment-hardware', FACTORY, HOME, 1, 1, 1, 1, 2000, 2000),)
    if bitcoin:
        kinds = (('nodes', 2000), ('custody', 2000), ('layer-two', 2000))
        mining = Mining(FACTORY, 30, 10, Fraction(1, 2), Fraction(1, 2), 1, 1000, 40)
    else:
        kinds = (('settlement', 2000), ('cash', 1000), ('terminals', 1000), ('processing', 1000), ('custody', 1000))
        mining = None
    operations = tuple(Activity(f'payment:{key}', FACTORY, key, wh) for key, wh in kinds)
    return Infrastructure('bitcoin' if bitcoin else 'fiat', window, common, operations, hardware, mining)


def replay(*, modular: bool, bitcoin: bool, other_units: int = 5, parts: int = 2,
           recover_waste: bool = True, factor='average'):
    fixture = product_example()
    design = 'modular' if modular else 'sealed'
    brands = tuple(replace(brand, offers=tuple(offer for offer in brand.offers if offer.design.name == design))
                   for brand in fixture.brands)
    fixture = replace(fixture, brands=brands, resources=replace(fixture.resources, parts=parts))
    product = product_account(run_products(fixture), RECIPES, producer=FACTORY, households=HOME,
                              recover_waste=recover_waste)
    washer_uses = tuple(FinalUse(row.key, HOME, 'factory goods', 1, bottom_up_key=row.key)
                        for row in product.activities if row.stage == 'manufacture')
    uses = (FinalUse('other imports', HOME, 'factory goods', other_units),
            FinalUse('infrastructure equipment', HOME, 'factory goods', 1, bottom_up_key='payment-hardware'),
            *washer_uses)
    return account(product, payment_example(bitcoin), TABLE, uses, GRID, factor=factor)


@dataclass(frozen=True, slots=True)
class Example:
    baseline: Account
    engineering: Account
    realized_60: Account
    realized_120: Account
    rebound_60: Comparison
    rebound_120: Comparison
    supply_shortfall: Comparison
    waste_shortfall: Comparison

    @property
    def engineering_grams_co2e(self):
        return self.rebound_60.engineering_saving.co2e_grams


def example():
    baseline = replay(modular=False, bitcoin=False)
    engineering = replay(modular=True, bitcoin=False)
    realized_60 = replay(modular=True, bitcoin=True, other_units=65)
    realized_120 = replay(modular=True, bitcoin=True, other_units=125)
    shortage = replay(modular=True, bitcoin=True, parts=0)
    pending = replay(modular=True, bitcoin=True, recover_waste=False)
    return Example(baseline, engineering, realized_60, realized_120,
                   compare(baseline, engineering, realized_60),
                   compare(baseline, engineering, realized_120), compare(baseline, engineering, shortage),
                   compare(baseline, engineering, pending))
