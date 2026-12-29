"""Cross technology, infrastructure, rebound and the ability to repair."""
from itertools import product

from lab.footprint import compare, replay


def cases():
    for rail, design, grid, rebound, constraint in product(
        ('fiat', 'btc'), ('sealed', 'modular'), ('average', 'marginal'),
        (0, 60, 120), ('clear', 'shortage', 'unprocessed')
    ):
        yield dict(rail=rail, design=design, grid=grid, rebound=rebound, constraint=constraint)


def run(rail, design, grid, rebound, constraint):
    reference = replay(modular=False, bitcoin=False, factor=grid)
    engineering = replay(modular=True, bitcoin=False, factor=grid)
    outcome = replay(modular=design == 'modular', bitcoin=rail == 'btc', factor=grid,
                     other_units=5 + rebound, parts=0 if constraint == 'shortage' else 2,
                     recover_waste=constraint != 'unprocessed')
    audit = compare(reference, engineering, outcome)
    return dict(requested_kg=outcome.product.requested_kg, delivered_kg=outcome.product.delivered_kg,
                kwh=float(outcome.whole.electricity_kwh), water_litres=float(outcome.whole.water_litres),
                virgin_kg=float(outcome.whole.virgin_equivalent_grams / 1000),
                waste_kg=float(outcome.whole.discarded_grams / 1000),
                co2e_kg=float(outcome.whole.co2e_kg), co2e_change_kg=float(-audit.net_saving.co2e_kg),
                paired_rail_delta_kg=float(audit.extra_infrastructure.co2e_kg),
                comparison='withhold' if audit.limits else 'comparable',
                reasons='|'.join(audit.limits) or 'none')
