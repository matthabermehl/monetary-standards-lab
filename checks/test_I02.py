"""Synthetic bearing, market power and warranty acceptance checks."""

from dataclasses import replace
from fractions import Fraction
import unittest
from unittest.mock import patch

from lab.country import Shock, run as run_country
from lab.durables import clear_quarter
from lab.products import Brand, Design, Offer, Resources, Rules, bearing_saving, example, expected_margin, run


def single(offers, *, cash=1300, outside=900, informed_at=1):
    fixture = example()
    buyer = replace(fixture.buyers[0], cash_ticks=cash, outside_ticks=outside, informed_at=informed_at, preference_ticks=0)
    return replace(fixture, brands=(replace(fixture.brands[0], offers=offers),),
                   buyers=(buyer,), parent_cash=((10, 2000),))


class ProductChecks(unittest.TestCase):
    def test_exact_bearing_threshold_and_producer_choice(self):
        for probability, score, design in (
            (Fraction(59, 1000), Fraction(-1, 5), 'sealed'),
            (Fraction(6, 100), 0, 'sealed'),
            (Fraction(10, 100), 8, 'modular'),
        ):
            with self.subTest(probability=probability):
                fixture = example(failure=probability)
                sealed, modular, *_ = fixture.brands[0].offers
                self.assertEqual(bearing_saving(probability), score)
                self.assertEqual(expected_margin(modular, fixture.rules) - expected_margin(sealed, fixture.rules),
                                 score)
                self.assertEqual({row.offer.design.name for row in run(fixture).market.listings}, {design})
        fixture = example()
        sealed, modular, *_ = (replace(row, warranty=False) for row in fixture.brands[0].offers)
        self.assertEqual(bearing_saving(Fraction(1, 10), maker_pays=False), -12)
        choice = run(single((sealed, modular), informed_at=None))
        self.assertEqual(choice.market.listings[0].offer.design.name, 'sealed')

    def test_information_changes_quality_modularity_and_open_network_choices(self):
        sealed, modular, *_ = example().brands[0].offers
        offers = (replace(sealed, warranty=False), replace(modular, warranty=False, price_ticks=712))
        informed = run(single(offers, outside=723))
        hidden = run(single(offers, outside=723, informed_at=None))
        future = run(single(offers, outside=723, informed_at=2))
        self.assertEqual(informed.market.listings[0].offer.design.name, 'modular')
        self.assertEqual(hidden.market, future.market)
        self.assertEqual(hidden.market.listings[0].offer.design.name, 'sealed')

        quality = Design('reinforced', 642, Fraction(1, 100), 180, 1, 3, 450, tooling_ticks=5)
        improved = run(single((offers[0], Offer(quality, 708, warranty=False)), outside=711))
        self.assertEqual(improved.market.listings[0].offer.design.name, 'reinforced')
        self.assertEqual(improved.used_resources.goods, 3)
        self.assertEqual(improved.sales_service.outcomes[0].energy_wh, 900)

        network = (replace(modular, independent_access=False), modular)
        access = single(network, outside=703)
        access = replace(access, rules=replace(access.rules, disclosure_cost_ticks=2))
        informed = run(access)
        hidden = run(replace(access, buyers=(replace(access.buyers[0], informed_at=None),)))
        self.assertEqual(informed.claims[0].repair_shop, 'independent repair')
        self.assertEqual(hidden.claims[0].repair_shop, 'authorized repair')
        self.assertEqual(sum(row.ticks for row in informed.journal if row.purpose == 'open network support'), 2)

    def test_joint_parent_and_competitive_entry(self):
        independent = example()
        joined = example(consolidated=True)
        self.assertEqual(sum(dict(independent.parent_cash).values()), sum(dict(joined.parent_cash).values()))
        separate = run(independent)
        combined = run(joined)
        self.assertEqual(([row.price_ticks for row in separate.sales], separate.parent_hhi), ([700, 700], Fraction(1, 2)))
        self.assertEqual(([row.price_ticks for row in combined.sales], combined.parent_hhi), ([760, 760], 1))
        self.assertEqual(len(combined.market.listings), 1)
        entrant = Offer(Design('entrant', 480, Fraction(1, 10), 40, 1, 2, 500), 670)
        contestable = replace(independent, brands=independent.brands + (Brand(3, 30, (entrant,), 2, 75),),
                              parent_cash=independent.parent_cash + ((30, 2000),))
        entry = run(contestable)
        self.assertEqual([row.brand for row in entry.sales], [3, 3])
        self.assertEqual(sum(row.ticks for row in entry.journal if row.purpose == 'entry and tooling'), 75)
        prohibit = replace(contestable, brands=independent.brands + (replace(contestable.brands[-1], entry_ticks=500),))
        self.assertEqual([row.brand for row in run(prohibit).sales], [1, 2])

    def test_stockout_and_repair_labour_keep_contract_and_need(self):
        fixture = example()
        live = run(fixture)
        no_parts = run(replace(fixture, resources=replace(fixture.resources, parts=0)))
        no_shop = run(replace(fixture, resources=replace(fixture.resources, independent_hours=0, authorized_hours=0)))
        for result, expected in ((no_parts, 'no_parts'), (no_shop, 'no_technician')):
            self.assertEqual(result.market, live.market)  # Realized service capacity is dated after sale.
            claim, = result.claims
            self.assertEqual((claim.warranty_result, claim.unsettled_promise_ticks, claim.delivered_kg), (expected, 40, 0))
            self.assertEqual(claim.delivery.unmet_kg, 10)
            failed = next(machine for machine in result.closing_machines if machine.serial == claim.serial)
            self.assertEqual((failed.warranty.payer, failed.repair_since), (claim.parent, 2))
            self.assertEqual(sum(money for name, money in result.closing_cash
                                 if dict(result.accounts)[name].startswith('escrow')), 60)
        self.assertEqual(live.claims[0].delivered_kg, 10)
        self.assertEqual(live.used_resources.parts, 1)
        self.assertEqual(live.used_resources.independent_hours, 1)
        shared = run(replace(fixture, faults=(1, 2), resources=replace(fixture.resources, parts=1)))
        self.assertEqual([(row.warranty_result, row.delivered_kg) for row in shared.claims],
                         [('covered', 10), ('no_parts', 0)])

    def test_segregated_escrow_solvent_and_insolvent_guarantor(self):
        modular = example().brands[0].offers[1]
        fixture = single((modular,), cash=700)
        fixture = replace(fixture, failed_parents=(10,), guarantor_cash_ticks=25,
                          rules=replace(fixture.rules, escrow_ticks=15))
        covered, = run(fixture).claims
        self.assertEqual((covered.escrow_paid_ticks, covered.manufacturer_paid_ticks,
                          covered.guarantor_paid_ticks, covered.household_paid_ticks,
                          covered.unsettled_promise_ticks, covered.delivered_kg), (15, 0, 25, 0, 0, 10))
        insolvent = replace(fixture, rules=replace(fixture.rules, guarantor_insolvent=True))
        default = run(insolvent)
        failed, = default.claims
        self.assertEqual((failed.warranty_result, failed.unsettled_promise_ticks, failed.delivered_kg),
                         ('insolvent_guarantor', 40, 0))
        self.assertEqual(dict(default.closing_cash)[failed.guarantor], 25)
        self.assertEqual(dict(default.closing_cash)[next(k for k, v in default.accounts if v.startswith('escrow'))], 15)
        fallback = run(replace(insolvent, buyers=(replace(insolvent.buyers[0], cash_ticks=900),)))
        self.assertEqual((fallback.claims[0].household_paid_ticks, fallback.claims[0].delivered_kg,
                          fallback.claims[0].unsettled_promise_ticks), (40, 10, 40))
        short = run(replace(fixture, guarantor_cash_ticks=24))
        self.assertEqual(short.claims[0].warranty_result, 'unfunded_promise')
        self.assertEqual(short.claims[0].guarantor_paid_ticks, 0)

    def test_strategic_denial_and_enforcement_use_cash(self):
        modular = example().brands[0].offers[1]
        fixture = single((modular, replace(modular, evade=True)))
        weak = run(replace(fixture, rules=replace(fixture.rules, enforce=False)))
        strong = run(fixture)
        denied, = weak.claims
        self.assertTrue(weak.market.listings[0].offer.evade)
        self.assertEqual((denied.warranty_result, denied.household_paid_ticks, denied.unsettled_promise_ticks),
                         ('strategic_denial', 40, 40))
        self.assertFalse(strong.market.listings[0].offer.evade)
        self.assertEqual(strong.claims[0].escrow_paid_ticks, 40)

        forced = run(single((replace(modular, evade=True),)))
        remedy, = forced.claims
        self.assertEqual((remedy.warranty_result, remedy.penalty_due_ticks, remedy.penalty_paid_ticks),
                         ('covered_after_enforcement', 80, 80))
        self.assertEqual(sum(row.ticks for row in forced.journal if row.purpose == 'enforcement award'), 80)
        self.assertEqual((strong.cash_gap, weak.cash_gap, forced.cash_gap), (0, 0, 0))

    def test_parts_markup_has_an_actual_payer_and_no_phantom_sales(self):
        modular = example().brands[0].offers[1]
        offer = replace(modular, warranty=False, parts_margin_ticks=20)
        fixture = single((offer,))
        live = run(fixture)
        self.assertEqual((live.claims[0].household_paid_ticks, live.claims[0].delivered_kg), (60, 10))
        self.assertEqual(sum(row.ticks for row in live.journal if row.purpose == 'parts markup'), 20)
        no_parts = run(replace(fixture, resources=replace(fixture.resources, parts=0)))
        self.assertFalse(any(row.purpose == 'parts markup' for row in no_parts.journal))
        unprofitable = replace(offer, price_ticks=601, parts_margin_ticks=400)
        known_stockout = single((unprofitable,))
        known_stockout = replace(known_stockout, rules=replace(known_stockout.rules, expected_repair_availability=0))
        self.assertFalse(run(known_stockout).sales)

    def test_dated_country_capacity_caps_actual_use(self):
        opening, second, *_ = run_country().quarters
        fixture = example()
        exhausted = Resources.from_country(opening, parts=2, available_workers=3)
        self.assertEqual(exhausted.production_slots, 0)
        no_sale = run(replace(fixture, resources=exhausted, sale_period=2))
        self.assertEqual(no_sale.sales, ())
        available = Resources.from_country(second, parts=2, available_workers=3)
        rationed = run(replace(fixture, resources=available, sale_period=3))
        self.assertEqual((len(rationed.sales), rationed.used_resources.production_slots), (1, 1))
        self.assertEqual(rationed.sales[0].price_baskets, Fraction(rationed.sales[0].price_ticks, 360))
        idle, = run_country(shocks=(Shock(workers=0),)).quarters
        self.assertEqual(Resources.from_country(idle, parts=2, available_workers=0).production_slots, 0)
        with self.assertRaisesRegex(ValueError, 'prior quarter'):
            replace(fixture, resources=available, sale_period=2)

    def test_invalid_settlement_and_unresolved_search_do_not_publish_sales(self):
        unfinished = run(example(), max_sweeps=1)
        self.assertEqual(unfinished.market.status, 'sweep_limit')
        self.assertEqual((unfinished.sales, unfinished.journal), ((), ()))

        def corrupted(*args, **kwargs):
            quarter = clear_quarter(*args, **kwargs)
            (actor, value), *others = quarter.balances
            return replace(quarter, balances=((actor, value+1), *others))

        with patch('lab.products.clear_quarter', side_effect=corrupted):
            with self.assertRaisesRegex(ValueError, 'I01 payments did not close'):
                run(example())


if __name__ == '__main__':
    unittest.main()
