"""Public synthetic scenario for exact replay and adverse clock cases."""
from lab.state import Account, Actor, Amount, Asset, Observation, Period, Stamp, Unit

from . import Phase, Purchase, RunPlan, ScheduledQuarter, Wage


def example():
    currency = Unit("base", "currency", 1)
    equipment = Unit("equipment", "good", 1)
    index = Unit("index", "price_index", 1)
    zero = Period(0)
    one = Period(1)
    actors = (
        Actor(1, "household", zero, "east"),
        Actor(2, "household", zero, "west"),
        Actor(3, "bank", zero, "east"),
        Actor(4, "bank", zero, "west"),
        Actor(5, "firm", zero, "west"),
    )
    accounts = (
        Account("buyer", 1, Amount(0, currency)),
        Account("seller", 2, Amount(0, currency)),
        Account("payroll", 5, Amount(0, currency)),
    )
    quantity = Amount(1, equipment)
    assets = (Asset("machine", 2, "west", quantity), Asset("spare", 2, "west", quantity))
    observations = (
        Observation("initial-index", "synthetic", zero, Stamp(zero, Phase.OPEN.value, 0), Amount(100, index)),
        Observation("lagged-index", "synthetic", zero, Stamp(one, Phase.PAYROLL.value, 0), Amount(103, index)),
    )
    return RunPlan(
        study=2, world=17, branch="reference", units=(currency, equipment, index), actors=actors,
        accounts=accounts, assets=assets, opening=(("buyer", 15), ("payroll", 5)), observations=observations,
        quarters=(
            ScheduledQuarter(
                wages=(Wage("initial-wage", "payroll", "buyer", Amount(8, currency), 0),),
                purchases=(
                    Purchase("purchase-machine", "buyer", "seller", Amount(5, currency), quantity, "machine",
                             Stamp(one, Phase.OPEN.value, 0), 0),
                    Purchase("purchase-spare", "buyer", "seller", Amount(4, currency), quantity, "spare",
                             Stamp(one, Phase.OPEN.value, 0), 1, delivery="pending"),
                ),
            ),
            ScheduledQuarter(
                purchases=(
                    Purchase("retry-spare", "buyer", "seller", Amount(4, currency), quantity, "spare",
                             Stamp(one, Phase.CLOSE.value, 0), 0, delivery="failed"),
                ),
            ),
        ),
    )
