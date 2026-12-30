import unittest

from studies.fit.housing import distribution as d


class DistributionTest(unittest.TestCase):
    def test_equity_and_deposits_exclude_other_wealth_and_subtract_mortgages(self):
        rows = {
            'all': dict(real_estate=600, mortgage_debt=150, deposits=83, net_worth=834),
            'q1': dict(real_estate=40, mortgage_debt=9, deposits=6, net_worth=48),
            'q2': dict(real_estate=65, mortgage_debt=15, deposits=11, net_worth=60),
            'q3': dict(real_estate=90, mortgage_debt=31, deposits=12, net_worth=103),
            'q4': dict(real_estate=140, mortgage_debt=36, deposits=18, net_worth=186),
            'q5': dict(real_estate=265, mortgage_debt=59, deposits=36, net_worth=437),
        }
        result = d._wealth(rows)
        low = result['bottom_three_share_pct']
        self.assertAlmostEqual(low['real_estate_equity'], 100 * 140 / 450)
        self.assertAlmostEqual(low['equity_plus_deposits'], 100 * 169 / 533)
        self.assertAlmostEqual(low['net_worth'], 100 * 211 / 834)
        self.assertAlmostEqual(result['top_two_share_pct']['net_worth'], 100 * 623 / 834)
        rows['q5']['mortgage_debt'] += 60
        with self.assertRaisesRegex(ValueError, 'reconcile'):
            d._wealth(rows)

    def test_mortgage_principal_and_interest_are_bounded_without_imputation(self):
        row = d._after_payments(gross=100, tax=20, rent=10, mortgage=30)
        self.assertEqual(row['after_tax_and_full_payments'], 40)
        self.assertEqual(row['after_tax_and_rent'], 70)
        self.assertAlmostEqual(row['full_payments_to_after_tax_pct'], 50)

    def test_cutoff_rejects_even_an_unavailable_post_window_observation(self):
        spec = d.SERIES['dhea']['net_worth']['all']
        point = {'refPer': '2019-10-01'}
        with self.assertRaisesRegex(ValueError, 'reference period'):
            d._points(spec, [point], d.REQUEST_DATES['dhea'])


if __name__ == '__main__':
    unittest.main()
