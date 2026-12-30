from unittest import TestCase
from studies.fit.canada.panel import periods, quarter
from .fit import pre_event, DRAWS
from .model import estimate
from .allocation import KEYS


class CutoffTests(TestCase):
    def test_later_outcomes_cannot_affect_fit(self):
        growth = {"C": list(range(70)), "Y": list(range(1,71))}
        prices = {quarter(k): 100+i for i,k in enumerate(periods(count=71))}
        outcome = pre_event(growth, prices)
        self.assertEqual(outcome["C_mean"], 33.)
        growth["C"][67:] = [1e6]*3
        del prices[quarter(periods(count=71)[68])]
        self.assertEqual(pre_event(growth, prices), outcome)
        self.assertFalse(set(DRAWS.search) & set(DRAWS.replay))
        with self.assertRaises(ValueError):
            pre_event({k: v[:66] for k,v in growth.items()}, prices)

    def test_accounting_weights_only_use_1997_to_2013(self):
        levels = {k: {str(y): (j+1)*(y-1990)**2 for y in range(1997,2014)}
                  for j,k in enumerate(KEYS)}
        purchases = {k: dict.fromkeys(KEYS, 1) for k in KEYS}
        baseline = estimate(levels, purchases, .55)
        self.assertAlmostEqual(baseline.weights[1]/sum(baseline.weights), 2/15)
        self.assertAlmostEqual(baseline.sensitivity[2], 1.)
        levels["extraction"]["2014"] = 10000
        self.assertEqual(baseline, estimate(levels, purchases, .55))
