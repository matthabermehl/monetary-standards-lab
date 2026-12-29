import unittest

from . import resources, transition, venture


class Links(unittest.TestCase):
    def test_service_loss_kept(self):
        full = resources.run('btc', 'modular', 'average', 60, 'clear')
        cut = resources.run('btc', 'modular', 'average', 60, 'shortage')
        self.assertEqual((full['delivered_kg'], full['co2e_change_kg']), (40, 0))
        self.assertEqual(full['paired_rail_delta_kg'], 40)
        self.assertEqual(cut['delivered_kg'], 30)
        self.assertEqual(cut['comparison'], 'withhold')

    def test_venture_funding_and_denial(self):
        liquid = venture.run('common', 'available', 'success', 150)
        dry = venture.run('common', 'dry', 'success', 150)
        self.assertEqual((liquid['funded'], dry['funded']), (1, 0))
        self.assertEqual(liquid['delivered_units'], 10)
        self.assertEqual(dry['delivered_units'], 0)

    def test_stress_repeats_with_and_without_exit(self):
        vote = transition.run('vote', 'enabled', 'thin', 'indexed')
        stay = transition.run('continue', 'enabled', 'thin', 'indexed')
        self.assertEqual(vote['exit_quarter'], 1)
        self.assertEqual(stay['exit_quarter'], 'none')
        self.assertEqual(vote['requested'], stay['requested'])

    def test_failure_is_liquidated_only_with_an_estate(self):
        funded = venture.run('loan', 'available', 'failure', 150)
        dry = venture.run('loan', 'dry', 'failure', 150)
        self.assertEqual(funded['creditor_loss_ticks'], 13)
        self.assertEqual(funded['remaining_claims_ticks'], 0)
        self.assertEqual(dry['creditor_loss_ticks'], 0)
        self.assertEqual(dry['chosen'], 'none')
