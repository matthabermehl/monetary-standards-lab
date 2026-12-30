import unittest

from studies.fit.housing import market


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.start = market.opening(10_000, 10_000, vacancy=(.02, .03, .05), land_ratio=.5)

    def close(self, prior=None, *, installed=0, worn=0, quote=10_000, rate=.04,
              households=(1., 1., 1.), bids=(0., 0., 0.)):
        return market.step(self.start if prior is None else prior, installed=installed,
                           worn=worn, quote=quote, rate=rate, households=households, bids=bids)

    def test_opening_balances_and_quotations(self):
        result = self.start
        self.assertEqual(tuple(r.name for r in result.regions),
                         ("Vancouver", "Toronto", "Rest of Canada"))
        self.assertEqual(tuple(r.stock for r in result.regions), (700, 1700, 7600))
        self.assertEqual(tuple(r.vacant for r in result.regions), (14, 51, 380))
        self.assertEqual(result.occupied, 9_555)
        self.assertEqual(result.pending, 0)
        self.assertEqual(result.price, 10_000)
        self.assertEqual(result.factor, 1.)
        self.assertGreater(result.regions[0].land_price, result.regions[2].land_price)
        self.assertEqual(len({r.structure_price for r in result.regions}), 1)
        self.assertEqual(len({r.rent for r in result.regions}), 3)
        self.assertEqual(result, self.close())
        self.assertEqual(result.value, sum(r.structure_price * r.stock + r.land_value
                                           for r in result.regions))

    def test_starts_have_to_complete_and_wear_reduces_physical_stock(self):
        first = self.close(installed=100, worn=25, households=(2., 2., 2.))
        self.assertEqual((first.stock, first.pending, first.occupied), (9_975, 100, 9_975))
        self.assertEqual(sum(r.shortage for r in first.regions), 19_110 - 9_975)
        second = self.close(first, installed=21, worn=7, households=(2., 2., 2.))
        self.assertEqual((second.stock, second.pending, second.occupied), (10_068, 21, 10_068))
        for old, new in zip(first.regions, second.regions, strict=True):
            self.assertLessEqual(new.stock, old.stock + old.pending)
            self.assertEqual(new.land_units, old.land_units)

        empty = self.close(installed=100, worn=10_000)
        self.assertEqual((empty.stock, empty.pending, empty.occupied), (0, 100, 0))
        recovered = self.close(empty, worn=1)
        self.assertEqual((recovered.stock, recovered.pending), (99, 0))
        with self.assertRaisesRegex(ValueError, "wear"):
            self.close(empty, worn=101)

    def test_local_household_formation_uses_vacancy_then_creates_shortage(self):
        baseline = self.close()
        result = self.close(households=(1.10, 1., 1.))
        west, east, rest = result.regions
        self.assertEqual((west.households, west.occupied, west.vacant, west.shortage),
                         (755, 700, 0, 55))
        self.assertGreater(west.rent, baseline.regions[0].rent)
        self.assertGreater(west.price, baseline.regions[0].price)
        self.assertEqual((east, rest), baseline.regions[1:])
        self.assertGreater(result.factor, baseline.factor)
        self.assertGreater(self.close(result, installed=1000).regions[0].pending,
                           self.close(baseline, installed=1000).regions[0].pending)
        reduced = self.close(households=(.90, 1., 1.)).regions[0]
        self.assertEqual((reduced.households, reduced.vacant, reduced.shortage), (617, 83, 0))
        self.assertLess(reduced.rent, baseline.regions[0].rent)

    def test_signed_financed_investor_signal_is_lagged_and_local(self):
        buy = self.close(bids=(.01, 0., 0.))
        sell = self.close(bids=(-.01, 0., 0.))
        self.assertEqual((buy.price, buy.rent, buy.factor), (sell.price, sell.rent, sell.factor))
        later_buy, later_sell = self.close(buy), self.close(sell)
        self.assertGreater(later_buy.regions[0].price, self.start.regions[0].price)
        self.assertGreater(self.start.regions[0].price, later_sell.regions[0].price)
        self.assertGreater(later_buy.factor, later_sell.factor)
        self.assertEqual(later_buy.rent, later_sell.rent)
        self.assertEqual(later_buy.occupied, later_sell.occupied)
        self.assertEqual(later_buy.regions[1:], later_sell.regions[1:])
        nearly_recovered = later_buy
        for _ in range(30):
            nearly_recovered = self.close(nearly_recovered)
        self.assertEqual(nearly_recovered.price, self.start.price)

    def test_interest_rates_move_real_land_and_construction_but_not_shelter_demand(self):
        cheaper = self.close(rate=.01)
        dearer = self.close(rate=.08)
        self.assertGreater(cheaper.price, dearer.price)
        self.assertGreater(cheaper.factor, dearer.factor)
        self.assertEqual(cheaper.rent, dearer.rent)
        self.assertEqual(cheaper.occupied, dearer.occupied)
        self.assertEqual(cheaper.regions[0].structure_price, dearer.regions[0].structure_price)

    def test_persistent_imbalances_preserve_stocks_and_bound_real_quotes(self):
        result = self.start
        for _ in range(120):
            result = self.close(result, installed=23, worn=23, rate=-.05,
                                households=(3., 1.3, 1.), bids=(.5, .5, .5))
            self.assertEqual(result.stock + result.pending, 10_000)
            self.assertEqual(sum(r.stock for r in result.regions), result.stock)
            self.assertTrue(.4 <= result.factor <= 2.)
            self.assertTrue(all(0 <= r.occupied <= r.stock for r in result.regions))
            self.assertLess(result.price, 16_000)
            self.assertLess(result.rent, 200)

    def test_invalid_market_inputs(self):
        with self.assertRaises(ValueError):
            market.opening(100, 10_000, vacancy=(.01, .02), land_ratio=.5)
        with self.assertRaises(ValueError):
            market.opening(100, 10_000, vacancy=(.01, .02, .03), land_ratio=-.5)
        with self.assertRaises(ValueError):
            self.close(installed=1.5)
        with self.assertRaises(ValueError):
            self.close(households=(1., -1., 1.))
        with self.assertRaises(ValueError):
            self.close(bids=(0., float("nan"), 0.))
