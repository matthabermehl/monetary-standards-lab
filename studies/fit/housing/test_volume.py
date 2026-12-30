"""Independent valuations of housing and traded final goods in model quarters."""
from dataclasses import replace
from math import sqrt
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.growing.model import Parameters, _open, innovations, simulate
from .volume import measure


def detail(setup=0, exports=0, imports=0, regions=()):
    return SimpleNamespace(setup=setup, exports=exports, imports=imports,
                           market=SimpleNamespace(regions=tuple(
                               SimpleNamespace(rent=rent, occupied=occupied)
                               for rent, occupied in regions)))


class VolumeTests(TestCase):
    def test_regional_shelter_trade_quality_and_signed_inventories(self):
        first = replace(_open(Parameters()), produced=12, quote=10, low=3, high=3,
                        investment=3, public=1, inventory=20)
        second = replace(first, period=1, produced=11, quote=12, conversion=2.,
                         high=5, inventory=18)
        third = replace(first, period=2, inventory=18)
        opening = detail(setup=2, exports=2, imports=1, regions=((20, 2), (40, 1)))
        following = detail(setup=1, exports=1, imports=3, regions=((40, 1), (20, 3)))
        start, change, restored = measure((first, second, third), (opening, following, opening))

        # C: prior basket (goods 5, shelter 2 + 1), current (20, 1 + 3).
        # GDP: prior (goods 6, other 4, shelter 2 + 1), current (16, 2, 1 + 3).
        # Effective goods prices are 10 and 6, while other lots cost 10 and 12.
        self.assertEqual((start.consumption, start.output, start.price, start.business),
                         (13., 18., 10., 10.))
        self.assertAlmostEqual(change.consumption / start.consumption,
                               sqrt(340 / 130 * 220 / 130))
        self.assertAlmostEqual(change.output / start.output, sqrt(320 / 180 * 220 / 184))
        self.assertAlmostEqual(change.price / start.price, sqrt(130 / 130 * 220 / 340))
        self.assertAlmostEqual(change.business / start.business, sqrt(180 / 100 * 120 / 84))
        self.assertAlmostEqual(change.price * change.consumption, 220)
        for name in ("consumption", "output", "price", "business"):
            self.assertAlmostEqual(getattr(restored, name), getattr(start, name))

    def test_trade_reclassifies_domestic_consumption_without_adding_to_gdp(self):
        first = replace(_open(Parameters()), produced=10, quote=10, low=2, high=4,
                        investment=3, public=1)
        second = replace(first, period=1)
        start, change = measure((first, second), (detail(), detail(exports=3, imports=1)))
        self.assertAlmostEqual(change.consumption / start.consumption, 4 / 6)
        self.assertEqual((change.output, change.price, change.business),
                         (start.output, start.price, start.business))

    def test_matches_normal_growth_history_when_housing_and_trade_are_absent(self):
        history = simulate("F", innovations(43801, 90))
        self.assertIsNone(history.failure)
        measured = measure(history.rows, [detail()] * len(history.rows))
        self.assertEqual(len(measured), 91)
        for row, volume in zip(history.rows, measured, strict=True):
            self.assertAlmostEqual(volume.consumption / row.consumption, 1.)
            self.assertAlmostEqual(volume.output / row.output, 1.)
            self.assertAlmostEqual(volume.price / row.price, 1.)
            self.assertEqual(volume.output, volume.business)

    def test_rejects_bad_final_use_and_export_delivery(self):
        first = _open(Parameters())
        second = replace(first, period=1, produced=first.produced + 1)
        with self.assertRaisesRegex(ValueError, "expenditure identity"):
            measure((first, second), (detail(), detail()))
        with self.assertRaisesRegex(ValueError, "exports"):
            measure((first,), (detail(exports=first.high + 1),))
