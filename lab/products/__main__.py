"""Print the finite bearing, price and warranty replay."""

from dataclasses import replace
from fractions import Fraction

from . import example, run


def main():
    fixture = example()
    scenarios = (
        ('covered_6_percent', example(failure=Fraction(6, 100))),
        ('covered_10_percent', fixture),
        ('consolidated', example(consolidated=True)),
        ('no_parts', replace(fixture, resources=replace(fixture.resources, parts=0))),
    )
    print('scenario,design,prices,parent_hhi,repair_result,promised,unsettled,delivered_kg,cash_gap')
    for name, case in scenarios:
        result = run(case)
        claim, = result.claims
        designs = '+'.join(sorted({row.offer.design.name for row in result.market.listings}))
        prices = '+'.join(str(row.price_ticks) for row in result.sales)
        print(','.join(map(str, (name, designs, prices, result.parent_hhi, claim.warranty_result,
                                 claim.promised_ticks, claim.unsettled_promise_ticks, claim.delivered_kg,
                                 result.cash_gap))))


if __name__ == '__main__':
    main()
