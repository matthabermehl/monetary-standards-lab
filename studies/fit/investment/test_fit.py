from types import SimpleNamespace
from unittest import TestCase

from studies.fit.growing.model import Parameters
from studies.fit.labour.supply import path
from studies.fit.labour.test_supply import fixture
from .fit import select, fit, DRAWS


class TrainingTests(TestCase):
    def test_recheck_cannot_rank_and_failed_fit_is_retained(self):
        def candidate(loss, repeat, passes):
            return SimpleNamespace(search=SimpleNamespace(domain_equal=loss, admissible=passes),
                                   replay=SimpleNamespace(domain_equal=repeat, admissible=passes))
        a, b, c = candidate(.3, .25, True), candidate(.5, .1, True), candidate(.1, 3., False)
        self.assertIs(select([a, b, c]), a)
        self.assertIs(select([c]), c)
        c.search.domain_equal = None
        with self.assertRaises(ValueError):
            select([c])

    def test_training_input_boundaries(self):
        self.assertFalse(set(DRAWS.search) & set(DRAWS.replay))
        self.assertEqual((len(DRAWS.search), len(DRAWS.replay)), (32, 32))
        self.assertEqual(len(path(fixture(), Parameters(), horizon=70)), 71)
        with self.assertRaises(ValueError):
            fit(("uniform", 0, {}, (), {}))

    def test_replay_cannot_silently_refit_the_monetary_rule(self):
        from .fit import config
        selected = dict(drift=.002, demand_sd=.002, technology_sd=.003, cost_sd=.004)
        self.assertEqual(config(selected).demand_sd, .002)
        for changed in (dict(selected, expectation_anchor=0.), dict(selected, drift=.02),
                        dict(selected, demand_sd=.007), {"drift": .002}):
            with self.assertRaises(ValueError):
                config(changed)
