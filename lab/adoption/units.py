"""Pure redenomination with proportional settlement lot sizes."""
from dataclasses import replace

from .model import Scenario, require, whole


def redenominate(scenario: Scenario, factor: int) -> Scenario:
    require(whole(factor, 1), "redenomination needs a positive integer factor")
    policy = replace(scenario.policy, reserve_floor=scenario.policy.reserve_floor * factor,
                     switch_cost=scenario.policy.switch_cost * factor)
    data = []
    for row in scenario.quarters:
        data.append(replace(
            row, legacy_price=row.legacy_price * factor, adopted_price=row.adopted_price * factor,
            orders=tuple(replace(intent, order=replace(intent.order, base_ticks=intent.order.base_ticks * factor))
                         for intent in row.orders),
            redemptions=tuple(replace(intent, adopted_ticks=intent.adopted_ticks * factor)
                              for intent in row.redemptions),
            transfers=tuple(replace(intent, ticks=intent.ticks * factor) for intent in row.transfers),
        ))
    return replace(
        scenario, legacy=replace(scenario.legacy, ticks_per_unit=scenario.legacy.ticks_per_unit * factor),
        adopted=replace(scenario.adopted, ticks_per_unit=scenario.adopted.ticks_per_unit * factor),
        wallets=tuple(replace(wallet, legacy=wallet.legacy * factor, adopted=wallet.adopted * factor)
                      for wallet in scenario.wallets), policy=policy, quarters=tuple(data),
        debts=tuple(replace(row, face=row.face * factor) if row.kind != "indexed" else row for row in scenario.debts),
        iou=replace(scenario.iou, credit_limit=scenario.iou.credit_limit * factor) if scenario.iou else None,
        tick_multiple=scenario.tick_multiple * factor,
    )
