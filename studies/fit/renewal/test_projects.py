import unittest
from dataclasses import replace

from studies.fit.firms import projects as legacy
from studies.fit.renewal import projects


class RenewalProjectsTest(unittest.TestCase):
    def test_same_hurdle_leaves_some_projects_at_each_firm(self):
        for firm in range(10):
            offer = projects.propose(1, projects.opening_vintages(firm), ((), ()), 80, 80)
            decision = projects.approve(offer, 0, 1, 1, .065)
            control = legacy.portfolio(1, ((), ()), 160, 80, 0, 1, 1, .065, True)
            self.assertEqual(control.replacement.requested, 0)
            self.assertGreater(decision.replacement.requested, 0)
            self.assertLess(decision.replacement.requested, 80)
            self.assertEqual(decision.requested + decision.backlog + decision.cancelled, 160)

    def test_maintenance_survives_no_execution_and_default_cancels_queue(self):
        profile = projects.opening_vintages(0)
        offer = projects.propose(1, profile, ((), ()), 12, 80)
        decision = projects.approve(offer, 0, 1, 1, .04)
        result = projects.execute(decision, 0)
        self.assertEqual(result.maintenance_gap, 80)
        next_offer = projects.propose(2, profile, decision.pending, 0, 79,
                                      maintenance_gap=result.maintenance_gap)
        self.assertGreaterEqual(next_offer.replacement, 79)
        failed = projects.approve(next_offer, 0, 1, 1, 0, active=False)
        self.assertEqual(failed.cancelled, decision.backlog + next_offer.replacement)
        self.assertGreater(failed.cancellation_cost, 0)
        self.assertEqual(projects.execute(failed, 0).maintenance_gap, 0)

    def test_reject_malformed_queue_and_overexecution(self):
        offer = projects.propose(1, projects.opening_vintages(0), ((), ()), 12, 12)
        decision = projects.approve(offer, 0, 1, 1, 0)
        with self.assertRaises(ValueError):
            projects.execute(decision, decision.requested + 1)
        with self.assertRaises(ValueError):
            projects.propose(1, offer.vintages, ((projects.Cohort(1, 0, 0, 4, 1),), ()), 0, 1)
        with self.assertRaises(ArithmeticError):
            projects.validate(offer, replace(decision, requested=decision.requested + 1))

    def test_deadlines_are_specific_to_vintage_and_inclusive(self):
        profile = projects.opening_vintages(0)
        first = projects.portfolio(1, ((), ()), 100, 0, 0, 1, 1, .06, True, vintages=profile)
        second = projects.portfolio(2, ((), ()), 100, 0, 0, 1, 1, .06, True, vintages=profile)
        self.assertEqual(tuple(c.deadline - c.created for c in first.expansion.pending), (8, 3))
        self.assertEqual(tuple(c.deadline - c.created for c in second.expansion.pending), (3, 5))
        cohort = projects.Cohort(1, 3, 1, 4, 3)
        pending = ((), (cohort,))
        deadline = projects.portfolio(4, pending, 0, 0, 0, 1, 1, .05, True)
        expired = projects.portfolio(5, pending, 0, 0, 0, 1, 1, .05, True)
        self.assertEqual((deadline.released, deadline.expired), (3, 0))
        self.assertEqual((expired.released, expired.expired), (0, 3))

    def test_urgency_recovers_waiting_replacement_more_than_expansion(self):
        cohort = projects.Cohort(1, 2, 1, 9, 3)
        pending = ((cohort,), (cohort,))
        early = projects.portfolio(2, pending, 0, 0, 0, 1, 1, .06, True, maintenance_gap=3)
        late = projects.portfolio(6, pending, 0, 0, 0, 1, 1, .06, True, maintenance_gap=3)
        self.assertEqual((early.replacement.released, late.replacement.released,
                          late.expansion.released), (0, 3, 0))
        result = projects.execute(late, 2, maintenance_gap=3)
        self.assertEqual((result.replacement, result.expansion, result.maintenance_gap), (2, 0, 1))

    def test_cancellation_pays_no_cash_and_has_option_value_threshold(self):
        initial = projects.propose(1, projects.opening_vintages(0), ((), ()), 100, 0)
        at_boundary = projects.approve(initial, 0, 1, 1, .0735)
        across_boundary = projects.approve(initial, 0, 1, 1, .07350001)
        self.assertIn(2, tuple(c.band for c in at_boundary.expansion.pending))
        self.assertNotIn(2, tuple(c.band for c in across_boundary.expansion.pending))
        self.assertEqual(across_boundary.cancelled - at_boundary.cancelled, 20)
        self.assertAlmostEqual(across_boundary.cancellation_cost - at_boundary.cancellation_cost, .16)
        projects.validate(initial, across_boundary)

    def test_zero_current_wear_reoffers_uncovered_need_once(self):
        offer = projects.propose(2, projects.opening_vintages(0), ((projects.Cohort(1, 0, 0, 4, 2),), ()),
                                 0, 0, maintenance_gap=2)
        self.assertEqual(offer.replacement, 0)
        next_offer = projects.propose(2, offer.vintages, offer.pending, 0, 0, maintenance_gap=3)
        self.assertEqual(next_offer.replacement, 1)
        with self.assertRaises(ValueError):
            projects.propose(2, offer.vintages, offer.pending, 0, 0, maintenance_gap=1)

    def test_several_turns_conserve_plans_and_physical_wear(self):
        for firm in range(10):
            profile = projects.opening_vintages(firm)
            pending, maintenance_gap = ((), ()), 0
            cumulative_wear = cumulative_renewal = 0
            for period in range(1, 68):
                offer = projects.propose(period, profile, pending, 150 - period, 127,
                                         maintenance_gap=maintenance_gap)
                gap = (.02, .05, .09, .18, .15)[period % 5]
                decision = projects.approve(offer, -.04, 1.25, .95, gap)
                projects.validate(offer, decision)
                installed = decision.requested // 2
                executed = projects.execute(decision, installed, maintenance_gap=maintenance_gap)
                cumulative_wear += offer.wear
                cumulative_renewal += executed.replacement
                self.assertEqual(executed.maintenance_gap, cumulative_wear - cumulative_renewal)
                self.assertEqual(executed.replacement + executed.expansion, installed)
                pending, maintenance_gap = decision.pending, executed.maintenance_gap

    def test_reported_returns_use_screened_lot_weights_and_rotate(self):
        means = []
        for firm in range(10):
            profile = projects.opening_vintages(firm)
            returns = []
            for period in range(1, 21):
                offer = projects.propose(period, profile, ((), ()), 100, 100)
                decision = projects.approve(offer, 0, 1, 1, .10)
                returns.append(decision.expansion.expected_return)
            means.append(sum(returns) / len(returns))
        self.assertTrue(all(abs(mean - means[0]) < 1e-12 for mean in means))
        offer = projects.propose(1, projects.opening_vintages(0), ((), ()), 100, 100)
        decision = projects.approve(offer, 0, 1, 1, .10)
        self.assertAlmostEqual(decision.expansion.expected_return, .0708)
        self.assertAlmostEqual(decision.replacement.expected_return, .0908)
