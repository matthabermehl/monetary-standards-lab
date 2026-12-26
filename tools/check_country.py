"""Replay 216 paired synthetic country scenarios and audit the physical and cash flows."""
from dataclasses import replace
from itertools import product

from lab.country import Config, Shock, run


def check_pair(config, tape):
    baseline = run(config, tape)
    control = run(replace(config, regime="K"), tape)
    if replace(baseline, regime="K") != control:
        raise ValueError("the label changed the path")
    if len(baseline.quarters) != len(tape):
        raise ValueError("missing quarter")

    # The three households open with 100, 400 and 100. Each owns a wallet.
    scale = config.scale
    factory_cash = config.factory_cash * scale
    base = (600 + config.factory_cash + config.bank_cash + config.treasury_cash + config.buyer_cash) * scale
    units, building, debt = 1, 0, 0
    goods, materials = config.initial_goods, config.initial_materials
    for period, q in enumerate(baseline.quarters, 1):
        def require(condition, account):
            if not condition:
                raise ValueError(f"quarter {period} failed {account}")

        require(q.quarter == period, "chronology")
        require(q.hardship.person_quarters == 4 and len(q.households) == 3, "population")
        cash = dict(q.close_cash)
        require(sum(cash.values()) == base and min(cash.values()) >= 0, "cash")
        require(q.housing_delivered == building, "construction lag")
        units += building
        building = q.housing_started
        require(q.housing_stock == units and q.housing_goods == 2 * building, "structures")
        f = q.factory
        require((goods, materials) == (f.inventory_open, f.materials_open), "opening inventory")
        purchases = sum(h.delivered[1].quantity for h in q.households)
        goods += f.output - purchases - q.public_goods_delivered - q.housing_goods
        materials -= f.materials_used
        require(f.materials_used == f.output and min(materials, goods) >= 0, "physical production")
        require((goods, materials) == (f.inventory_close, f.materials_close), "closing inventory")
        loan = q.credit
        debt += loan.draw_ticks - loan.principal_paid_ticks
        require(debt == loan.outstanding_ticks, "principal")
        # Maturing loans are serviced before payroll. Sales occur later. The bank
        # advances multiples of 20 to cover wages, leaving at most 19 ticks extra.
        first = tape[0]
        if (period == 1 and not config.initial_materials and config.initial_goods >= 2
                and not config.factory_cash and config.bank_cash >= 120 and first.workers
                and first.credit_open):
            # No manufacturing can take place. The opening kit and one worker suffice.
            require(loan.draw_ticks == 120 * scale and building == 1, "assembly funding")
        if loan.draw_ticks:
            remaining = factory_cash - loan.service_ticks + loan.draw_ticks - q.payroll_ticks
            require(0 <= remaining < 20 * scale, "use of proceeds")
        factory_cash = cash["factory"]


def main():
    cases = product((0, 1, 3), (0, 3, 80), (0, 2, 5), (True, False), (0, 240), (0, 200))
    count = 0
    for workers, materials, goods, credit, cash, bid in cases:
        config = Config(initial_materials=materials, initial_goods=goods, factory_cash=cash)
        shock = Shock(workers=workers, bond_target=200, bond_bid=bid, credit_open=credit)
        tape = (shock, Shock(workers=0), Shock(productivity=2), Shock(), Shock(), Shock())
        try:
            check_pair(config, tape)
        except ValueError as exc:
            raise ValueError(f"{config} with {shock}: {exc}") from exc
        count += 1
    print(f"{count} paired six-quarter B/K paths reconciled.")


if __name__ == "__main__":
    main()
