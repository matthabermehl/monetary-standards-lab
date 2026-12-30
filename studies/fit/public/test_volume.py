"""Independent synthetic valuations for the public-study accounts."""
from dataclasses import replace
from fractions import Fraction
from math import sqrt
from types import SimpleNamespace
import unittest

from studies.fit.growing.model import Parameters, _open
from studies.fit.public.volume import measure


def row(period=0, **changes):
    return replace(_open(Parameters()), period=period, **changes)


def detail(quote, *, setup=0, trades=(0, 0, 0), import_price=10, imports=(0, 0),
           procurement=0, capital=0, service=(0, 1), depreciation=0, shelter=()):
    hours_lots, service_price = service
    return SimpleNamespace(
        setup=setup,
        trade=SimpleNamespace(exports=trades, imports=imports, import_quote=import_price,
                              import_cost=tuple(lots * import_price for lots in imports),
                              export_receipts=sum(trades) * quote),
        services=SimpleNamespace(procurement_lots=procurement, capital_lots=capital,
                                 service_volume=hours_lots, service_price=service_price,
                                 compensation_ticks=int(hours_lots * service_price),
                                 depreciation_lots=depreciation, depreciation_ticks=depreciation * quote),
        market=SimpleNamespace(regions=tuple(
            SimpleNamespace(name=name, rent=rent, occupied=occupied)
            for name, (rent, occupied) in enumerate(shelter))),
    )


class VolumeTest(unittest.TestCase):
    def setUp(self):
        self.first = row(0, produced=27, quote=10, conversion=2, low=7, high=8,
                         investment=5, public=5, inventory=4)
        self.second = row(1, produced=26, quote=12, conversion=3, low=4, high=10,
                          investment=4, public=7, inventory=3)
        self.opening = detail(10, setup=1, trades=(1, 1, 1), import_price=16, imports=(1, 1),
                              procurement=4, capital=1, service=(5, 7), depreciation=3,
                              shelter=((5, 4), (8, 2)))
        self.following = detail(12, setup=2, trades=(2, 2, 1), import_price=20, imports=(1, 3),
                                procurement=5, capital=2, service=(4, 8), depreciation=2,
                                shelter=((7, 5), (6, 1)))

    def test_nominal_identity_and_fisher_relatives(self):
        start, last = measure((self.first, self.second), (self.opening, self.following))
        c_growth = sqrt((232 / 188) * (229 / 176))
        y_growth = sqrt((366 / 361) * (385 / 380))
        b_growth = sqrt((285 / 260) * (288 / 264))
        self.assertEqual(start.nominal.inventory, 10)
        self.assertEqual(
            (start.nominal.consumption, start.nominal.government, start.nominal.investment,
             start.nominal.exports, start.nominal.imports, start.nominal.output, start.nominal.business),
            (188, 105, 60, 30, -32, 361, 260),
        )
        self.assertEqual(
            (last.nominal.domestic_goods, last.nominal.imported_goods, last.nominal.shelter,
             last.nominal.government_procurement, last.nominal.public_value_added,
             last.nominal.private_investment, last.nominal.government_investment,
             last.nominal.exports, last.nominal.imports, last.nominal.inventory,
             last.nominal.output, last.nominal.business),
            (108, 80, 41, 60, 56, 48, 24, 60, -80, -12, 385, 288),
        )
        self.assertAlmostEqual(last.consumption / start.consumption, c_growth)
        self.assertAlmostEqual(last.price / start.price, (229 / 188) / c_growth)
        self.assertAlmostEqual(last.output / start.output, y_growth)
        self.assertAlmostEqual(last.business / start.business, b_growth)
        self.assertAlmostEqual(last.contribution.output, y_growth - 1)
        self.assertEqual(last.contribution.imported_goods, -last.contribution.imports)
        # Canadian CPC weights applied to export changes of 20 and 24 ticks
        # and labour changes of -7 and -8 ticks at the two quarters' prices.
        self.assertAlmostEqual(last.contribution.exports, .05928044086626889, places=12)
        self.assertAlmostEqual(last.contribution.government_labour, -.020221748606681682, places=12)
        self.assertLess(last.contribution.private_investment, 0)
        self.assertGreater(last.contribution.government_investment, 0)

    def test_reversing_prices_and_quantities_restores_the_chained_levels(self):
        # The next quarter restocks one lot, restoring the opening inventory flow.
        restored = replace(self.first, period=2)
        start, _, last = measure((self.first, self.second, restored),
                                 (self.opening, self.following, self.opening))
        self.assertEqual(start.nominal, last.nominal)
        for name in ("consumption", "output", "price", "business"):
            self.assertAlmostEqual(getattr(start, name), getattr(last, name))

    def test_conversion_does_not_change_export_or_import_quantity(self):
        first = row(produced=10, quote=10, conversion=1, low=3, high=7,
                    investment=0, public=0, inventory=2)
        trade = detail(10, import_price=20, imports=(2, 0), trades=(2, 1, 1))
        start, last = measure((first, replace(first, period=1, conversion=2)), (trade, trade))
        self.assertEqual(start.nominal, last.nominal)
        self.assertEqual(last.contribution.exports, 0)
        self.assertEqual(last.contribution.imported_goods, 0)
        # GDP includes six domestic goods lots at changed quality and four unconverted exports.
        self.assertAlmostEqual(last.output / start.output, sqrt((160 / 100) * (100 / 70)))
        self.assertAlmostEqual(last.contribution.domestic_goods, last.output / start.output - 1)

    def test_import_price_by_itself_changes_consumer_price_and_leaves_gdp_unchanged(self):
        first = row(produced=10, quote=10, conversion=1, low=6, high=4,
                    investment=0, public=0, inventory=2)
        start = detail(10, import_price=10, imports=(2, 0))
        closing = detail(10, import_price=20, imports=(2, 0))
        initial, current = measure((first, replace(first, period=1)), (start, closing))
        self.assertEqual(current.consumption, initial.consumption)
        self.assertEqual(current.output, initial.output)
        self.assertEqual(current.business, initial.business)
        self.assertEqual(current.nominal.consumption, 140)
        self.assertAlmostEqual(current.price / initial.price, 140 / 120)

    def test_funded_hours_change_is_only_source_of_real_output_change(self):
        first = row(produced=10, quote=10, conversion=1, low=6, high=4,
                    investment=0, public=0, inventory=2)
        rows = (first, replace(first, period=1), replace(first, period=2))
        details = (detail(10, service=(0, 5)), detail(10, service=(4, 5)),
                   detail(10, service=(4, 8)))
        initial, after_hiring, after_raise = measure(rows, details)
        self.assertAlmostEqual(after_hiring.output / initial.output, 1.2)
        self.assertAlmostEqual(after_hiring.contribution.government_labour, .2)
        self.assertEqual(after_raise.output, after_hiring.output)
        self.assertEqual(after_raise.business, initial.business)
        self.assertEqual(after_raise.nominal.government_labour, 32)
        self.assertEqual(after_raise.contribution.output, 0)

    def test_fractional_funded_public_output_enters_fisher(self):
        first = row(produced=10, quote=10, conversion=1, low=6, high=4,
                    investment=0, public=0, inventory=2)
        before = detail(10, service=(0, 40))
        after = detail(10, service=(Fraction(1, 4), 40))
        initial, current = measure((first, replace(first, period=1)), (before, after))
        self.assertEqual(current.nominal.government_labour, 10)
        self.assertAlmostEqual(current.output / initial.output, 1.1)
        self.assertAlmostEqual(current.contribution.government_labour, .1)

    def test_rejects_contradictions_in_settled_inputs(self):
        self.following.trade.export_receipts -= 1
        with self.assertRaisesRegex(ValueError, "export receipts"):
            measure((self.first, self.second), (self.opening, self.following))
        self.following.trade.export_receipts += 1
        with self.assertRaisesRegex(ValueError, "investment identity"):
            measure((self.first, replace(self.second, public=8)), (self.opening, self.following))
        with self.assertRaisesRegex(ValueError, "expenditure identity"):
            measure((self.first, replace(self.second, inventory=2)), (self.opening, self.following))
        self.following.services.compensation_ticks += 1
        with self.assertRaisesRegex(ValueError, "government labour"):
            measure((self.first, self.second), (self.opening, self.following))
