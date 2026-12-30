"""Plan firm production from completed sales and stocks, before funding."""
from studies.fit.growing.model import LOTS


def equipment_sales(state) -> tuple[int, ...]:
    """Supplier lots embodied in installed equipment, including own supply."""
    return tuple(total - final for total, final in zip(state.sales, state.final, strict=True))


def plan(capacities: tuple[float, ...], factor: float, prior, opening_sales: tuple[int, ...],
         short_orders: int, *, smooth_sales: bool = False, phase_inventory: bool = False,
         equipment_history: tuple[tuple[int, ...], ...] = ()) -> tuple[int, ...]:
    """Return integer lot targets with the two changes independently switchable.

    History holds up to two equipment sales vectors preceding ``prior``,
    oldest first. At opening, repeat the earliest observed quarter to fill
    the trailing window. The plan uses only completed quarters.
    """
    sales = prior.sales
    if smooth_sales:
        if len(equipment_history) > 2:
            raise ValueError("expected at most two quarters before the prior close")
        quarters = (*equipment_history, equipment_sales(prior))
        window = (quarters[0],) * (3 - len(quarters)) + quarters
        sales = tuple(final + sorted(lots)[1]
                      for final, *lots in zip(prior.final, *window, strict=True))
    adjustment = .15 if phase_inventory else .30
    planned = []
    for cap, sold, inventory, opening in zip(capacities, sales, prior.inventory, opening_sales,
                                             strict=True):
        forecast = sold + short_orders * opening / LOTS
        wanted = .75 * cap + .25 * factor * forecast - adjustment * (inventory - .2 * cap)
        planned.append(max(0, min(round(wanted), int(1.15 * cap))))
    return tuple(planned)
