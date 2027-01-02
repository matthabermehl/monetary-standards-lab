import unittest

from . import national as n


class National(unittest.TestCase):
    def test_published_only(self):
        rows = n.readings()
        self.assertEqual(n.latest(rows, '2017Q2'), ('2017-06-30', 1))
        self.assertEqual(n.latest(rows, '2017Q3'), ('2017-06-30', 1))
        self.assertEqual(n.latest(rows, '2019Q1'), ('2018-12-21', 1))
        self.assertEqual(n.latest(rows, '2025Q1'), ('2025-01-20', 0))
        with self.assertRaises(ValueError):
            n.latest(rows, '2027Q1')

    def test_one_sided(self):
        prior = [dict(released='2017-11-30', actual=1, core=2, momentum=0, code=1)]*8
        x = dict(cutoff='2017-12-31', core=4, code=0, momentum=0)
        self.assertEqual(n.pair(prior[:7], x), None)
        self.assertEqual(n.pair(prior, x), (8,3,3))
        leak = dict(prior[0], released='2018-01-01', actual=900)
        self.assertEqual(n.pair(prior+[leak], x), (8,3,3))
        self.assertNotEqual(n.pair(prior+[dict(leak,released=x['cutoff'])], x), (8,3,3))

    def test_ridge(self):
        prior = [dict(released='2017-11-30', actual=2*v, core=0, momentum=0, code=v)
                 for v in (-1,1)]*4
        self.assertEqual(n.pair(prior, dict(cutoff='2018-03-31',core=2,code=1,momentum=0)), (8,2,3))

    def test_gate(self):
        rows = [dict(issue=str(y)+'Q'+str(q), target=str(y+1)+'Q'+str(q),
                     survey_date=f'{y}-01-01', core=2, financial=1, survey=0.8, actual=0,
                     repeated=False) for y in (2018,2023) for q in range(1,5)]
        self.assertTrue(n.evaluate(rows)['eligible'])
        for r in rows[:4]:
            r['survey']=1.04
        self.assertFalse(n.evaluate(rows)['eligible'])
