import unittest

from studies.fit.direction import credit


class Credit(unittest.TestCase):
    def test_balance_signs_and_majority(self):
        self.assertFalse(any(credit.signals(dict(slos=0, bos_credit=0, bos_sales=0)).values()))
        self.assertTrue(credit.signals(dict(slos=1, bos_credit=-4, bos_sales=-1))['warning'])
        self.assertFalse(credit.signals(dict(slos=-1, bos_credit=4, bos_sales=1))['warning'])

    def test_cutoff_and_outcome(self):
        row = dict(target='2020Q1', cutoff='2020-02-28', release='2020-05-29',
                   stage=0, estimate=0, outcome='contraction', probabilities={'contraction':.2})
        actual = dict(release=row['release'], growth=-1)
        s = dict(released=row['cutoff'], slos_period='2019Q3', slos_date_proxy=False,
                 slos=1, bos_credit=1, bos_sales=1)
        later = dict(s, released='2020-03-31', slos=-1)
        result = credit.match(row, [later, s], actual)
        self.assertTrue(result['warning'])
        self.assertTrue(result['proxy'])
        self.assertFalse(result['negative'])
        with self.assertRaises(ValueError):
            credit.match(row, [s], dict(actual, growth=0))
        with self.assertRaises(ValueError):
            credit.match(dict(row, cutoff=row['release']), [s], actual)

    def test_odds_and_increment(self):
        r = dict(target='2018Q1', decline=True, negative=False, p=.25, warning=True)
        stats = credit.score([r, dict(r, decline=False, negative=True),
                              dict(r, decline=False, warning=False)], 'warning')
        self.assertAlmostEqual(stats['adjusted'], (.6**2 + .4**2 + .25**2)/3)
        self.assertEqual(stats['extra_hits'], ['2018Q1'])
        self.assertEqual(stats['extra_false'], 0)
