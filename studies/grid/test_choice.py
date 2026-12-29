import unittest
from . import choice


class Competition(unittest.TestCase):
    def test_drought_and_common_opportunity_cost(self):
        dry = choice.run('both', 0, 'drought', 'grid')
        for row in (dry, choice.run('both', 0, 'normal', 'grid')):
            self.assertEqual(row['funded_fiat'] + row['funded_btc'], row['funded'])
            self.assertEqual(row['funded'] + row['self_funded'] + row['denied'], 8)
            self.assertGreaterEqual(row['expected_excess'], 0)
        self.assertLessEqual(dry['cost_with_principal'], 24500)

    def test_quotes_do_not_see_future_losses(self):
        a = choice.run('both', 50, 'temporary', 'grid')
        b = choice.run('both', 50, 'permanent', 'grid')
        self.assertEqual(a['assignments'], b['assignments'])
        self.assertNotEqual(a['need_gap'], b['need_gap'])

    def test_single_currency_control(self):
        self.assertEqual(choice.run('fiat', 0, 'normal', 'posted')['funded_btc'], 0)
        self.assertEqual(choice.run('btc', 0, 'normal', 'posted')['funded_fiat'], 0)

    def test_cross_currency_downside_is_repriced(self):
        c = choice.c
        b = c.BORROWERS[1]
        own, = c.offers(b, 'fiat', 'bank', 'fixed', 'posted')
        alternative = c.prices('btc')[-1]
        both, = c.offers(b, 'fiat', 'bank', 'fixed', 'posted', alternative)
        cash_difference = (c.PRINCIPAL + own.cost) * (choice.holding('btc') - choice.holding('fiat'))
        self.assertLess(both.margin, own.margin - cash_difference)
