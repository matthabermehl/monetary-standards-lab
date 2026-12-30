"""Exact settlement and sensitivity examples for secondary housing trades."""

import unittest

from studies.fit.housing.portfolio import attrition, opening, receive_rent, step


def trade(prior, **overrides):
    inputs = dict(
        prices=(100, 100, 100), rents=(4, 4, 4), stocks=(1000, 1000, 1000),
        available=3000, liquid=0, expected=0.02, foreign_expected=0.02,
        rate=0.02, mode="responsive",
    )
    inputs.update(overrides)
    return step(prior, **inputs)


class PortfolioTests(unittest.TestCase):
    def test_purchases_and_funded_sale(self):
        start = opening(10_000, 0)
        bought = trade(start, stocks=(10, 0, 0), available=1)
        self.assertEqual(bought.domestic_buys, 1)
        self.assertEqual(bought.domestic_flow, 100)
        self.assertEqual(bought.foreign_flow, 0)
        self.assertEqual(bought.bids, (0.1, 0.0, 0.0))
        self.assertEqual(bought.portfolio.domestic.cash, 9_900)
        self.assertEqual(bought.portfolio.owned, 1)
        blocked = trade(bought.portfolio, stocks=(10, 0, 0), liquid=99, mode="off")
        self.assertEqual(blocked.portfolio.domestic, bought.portfolio.domestic)
        sold = trade(blocked.portfolio, stocks=(10, 0, 0), liquid=100, mode="off")
        self.assertEqual(sold.domestic_buys, -1)
        self.assertEqual(sold.domestic_flow, -100)
        self.assertEqual(sold.bids, (-0.1, 0.0, 0.0))
        self.assertEqual(sold.portfolio.cash, start.cash)
        self.assertEqual(sold.portfolio.owned, 0)

    def test_unchanged_foreign_preference_holds_with_different_signals(self):
        start = opening(100_000, 100_000)
        low_rate = trade(start, mode="unchanged", rate=0.0, foreign_expected=0.10)
        high_rate = trade(start, mode="unchanged", rate=0.14, foreign_expected=-0.03)
        self.assertEqual(low_rate.portfolio.foreign.titles, (147, 150, 52))
        self.assertEqual(low_rate.portfolio.foreign, high_rate.portfolio.foreign)
        self.assertGreater(low_rate.domestic_buys, high_rate.domestic_buys)

    def test_partial_and_zero_keep_foreign_funds_in_money(self):
        start = opening(100_000, 100_000)
        full = trade(start, mode="responsive")
        partial = trade(start, mode="partial")
        zero = trade(start, mode="zero")
        off = trade(start, mode="off")
        self.assertGreater(full.foreign_buys, partial.foreign_buys)
        self.assertGreater(partial.foreign_buys, zero.foreign_buys)
        self.assertEqual(zero.foreign_buys, 0)
        self.assertEqual(zero.portfolio.foreign.cash, start.foreign.cash)
        self.assertGreater(zero.domestic_buys, 0)
        self.assertEqual(off.portfolio.owned, 0)
        self.assertEqual(off.portfolio.cash, start.cash)

    def test_appreciation_and_expected_cash_erosion_are_separate_inputs(self):
        start = opening(100_000, 100_000)
        cheaper = trade(start, prices=(95, 95, 95), available=0).portfolio
        dearer = trade(start, prices=(105, 105, 105), available=0).portfolio
        rising = trade(cheaper)
        falling = trade(dearer)
        self.assertGreater(rising.foreign_buys, falling.foreign_buys)
        self.assertGreater(rising.domestic_buys, falling.domestic_buys)

        cash_erosion = trade(start, foreign_expected=0.10, expected=-0.03)
        cash_appreciation = trade(start, foreign_expected=-0.03, expected=0.10)
        self.assertGreater(cash_erosion.foreign_buys, cash_appreciation.foreign_buys)
        self.assertLess(cash_erosion.domestic_buys, cash_appreciation.domestic_buys)

    def test_foreign_haven_preference_can_operate_without_financial_return(self):
        start = opening(0, 100_000)
        result = trade(start, rents=(0, 0, 0), foreign_expected=0.0, rate=0.0)
        self.assertGreater(result.foreign_buys, 0)
        self.assertGreater(result.portfolio.foreign.cash, 0)

    def test_competition_and_per_region_limits_use_finite_cash_and_titles(self):
        start = opening(50_000, 50_000)
        result = trade(start, prices=(113, 127, 149), stocks=(1, 3, 4), available=7)
        self.assertEqual(result.portfolio.owned, 7)
        self.assertGreater(result.domestic_buys, 0)
        self.assertGreater(result.foreign_buys, 0)
        for account, flow in (
            (result.portfolio.domestic, result.domestic_flow),
            (result.portfolio.foreign, result.foreign_flow),
        ):
            cost = sum(p * n for p, n in zip((113, 127, 149), account.titles))
            self.assertEqual(flow, cost)
            self.assertEqual(account.cash, 50_000 - cost)
        self.assertLessEqual(result.portfolio.domestic.titles[0] + result.portfolio.foreign.titles[0], 1)

    def test_unfunded_bid_does_not_displace_funded_bid_for_last_title(self):
        start = opening(100_000, 10_000_000)
        first = trade(start, stocks=(0, 0, 100_000), prices=(100, 100, 1), available=100_000, mode="zero")
        self.assertGreater(first.portfolio.domestic.owned, 0)
        result = trade(first.portfolio, stocks=(1, 0, 100_000), prices=(100_000, 100_000, 1_000_000),
                       available=1, liquid=0)
        self.assertEqual(result.domestic_lots[0], 0)
        self.assertEqual(result.foreign_lots[0], 1)

    def test_attrition_is_idempotent_and_never_pays_for_destroyed_titles(self):
        start = opening(100_000, 100_000)
        bought = trade(start, stocks=(20, 20, 20)).portfolio
        self.assertEqual(bought.owned, 60)
        after = attrition(bought, (10, 0, 20))
        self.assertEqual(after.owned, 30)
        for region, limit in enumerate((10, 0, 20)):
            self.assertEqual(after.domestic.titles[region] + after.foreign.titles[region], limit)
        self.assertEqual(after.cash, bought.cash)
        self.assertEqual(attrition(after, (10, 0, 20)), after)
        sold = trade(after, stocks=(10, 0, 20), liquid=6000, mode="off")
        self.assertEqual(sold.domestic_flow + sold.foreign_flow, -3000)

    def test_rent_is_collected_cash_weighted_by_titles_and_regional_rent(self):
        start = opening(100_000, 100_000)
        bought = trade(start, stocks=(20, 20, 20)).portfolio
        rents = (1, 2, 0)
        after = receive_rent(bought, rents, 59)
        self.assertEqual(after.cash, bought.cash + 59)
        self.assertEqual(after.owned, bought.owned)
        domestic_weight = bought.domestic.titles[0] + 2 * bought.domestic.titles[1]
        self.assertLess(abs((after.domestic.cash - bought.domestic.cash) * 60
                            - 59 * domestic_weight), 60)
        with self.assertRaises(ValueError):
            receive_rent(start, rents, 1)
        with self.assertRaises(ValueError):
            receive_rent(bought, rents, 61)

    def test_invalid_cash_stock_and_mode_fail_before_settlement(self):
        with self.assertRaises(ValueError):
            opening(-1, 1)
        for overrides in ({"stocks": (4, -1, 0)}, {"prices": (100, 0, 100)}, {"mode": "unknown"},
                          {"liquid": -1}, {"rate": float("nan")}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                trade(opening(100, 100), **overrides)
