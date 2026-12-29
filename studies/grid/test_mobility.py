import math
import unittest
from unittest.mock import patch

from studies.grid import mobility


class MobilityTests(unittest.TestCase):
    def test_budget_prioritizes_needs_and_records_unmet_cost(self):
        self.assertEqual(mobility._spend(95, (60, 50, 10)), ((60, 35, 0), 0))
        self.assertEqual(mobility._spend(130, (60, 50, 10)), ((60, 50, 10), 10))
        self.assertEqual(mobility._divide(11, 3), (4, 4, 3))

    def test_rank_references_have_distinct_denominators_and_preserve_ties(self):
        self.assertEqual(mobility._ranks((10, 20), (10, 20)), [0.25, 0.75])
        self.assertEqual(mobility._ranks((10, 20), (0, 10, 20, 20)), [0.375, 0.75])

    def test_matched_draws_and_responsive_path(self):
        baseline = dict(regime="fiat", housing_supply="constrained", cycle="recession",
                        fertility="fixed", migration="fixed", income_protection="medium",
                        job_loss_risk="medium", seed=11)
        fixed = mobility.run(**baseline)
        responsive = mobility.run(**(baseline | {"fertility": "responsive", "migration": "responsive"}))
        for metric in ("founders", "bottom_origin_founders", "opening_top10_wealth_share"):
            self.assertEqual(fixed[metric], responsive[metric])
        self.assertNotEqual(responsive["children"], fixed["children"])
        self.assertNotEqual(responsive["parent_move_rate"], fixed["parent_move_rate"])
        self.assertEqual(fixed, mobility.run(**baseline))
        self.assertEqual(set(fixed), set(responsive))
        self.assertFalse(set(baseline).intersection(fixed))
        self.assertNotIn("id", fixed)
        self.assertTrue(all(math.isfinite(value) for value in fixed.values()))

    def test_parent_budget_closes_and_children_receive_whole_bequest(self):
        founder = mobility.Founder(
            213, False, mobility.Person(40, 9_000, 9_000), (0, 9_000),
            (mobility.Person(40, 9_000, 9_000),) * 3,
        )
        family = mobility._family(founder, 132, mobility.Conditions(0, 650, 115, False), "fixed", "fixed")
        self.assertEqual(len(family.children), 2)
        self.assertEqual(family.essential_service, 84)
        self.assertEqual([child.education for child in family.children], [18, 18])
        self.assertEqual([child.inherited for child in family.children], [100, 99])
        self.assertEqual(family.bequest, 199)
        self.assertEqual(213 + 365, 94 + 165 + 84 + 36 + 199)

    def test_insecurity_and_housing_pressure_can_prevent_a_birth(self):
        founder = mobility.Founder(
            0, True, mobility.Person(40, 9_000, 9_000), (6_000, 9_000),
            (mobility.Person(40, 9_000, 9_000),) * 3,
        )
        secure = mobility.Stage(False, True, False, 132, 132, 400)
        insecure = mobility.Stage(False, True, True, 132, 132, 400)
        expensive = mobility.Stage(False, True, False, 235, 235, 297)
        self.assertEqual(mobility._births(founder, secure, "responsive"), 2)
        self.assertEqual(mobility._births(founder, insecure, "responsive"), 1)
        self.assertEqual(mobility._births(founder, expensive, "responsive"), 1)
        self.assertEqual(mobility._births(founder, secure, "fixed"), 1)

    def test_migration_changes_direction_with_rent_and_requires_opening_cash(self):
        person = mobility.Person(40, 9_000, 0)
        conditions = mobility.Conditions(0, 650, 115, False)
        to_city = mobility._stage(person, 100, False, 132, conditions, "responsive")
        from_city = mobility._stage(person, 100, True, 235, conditions, "responsive")
        cash_constrained = mobility._stage(person, 35, False, 132, conditions, "responsive")
        self.assertTrue(to_city.moved)
        self.assertTrue(to_city.city)
        self.assertTrue(from_city.moved)
        self.assertFalse(from_city.city)
        self.assertFalse(cash_constrained.moved)
        self.assertEqual(to_city.resources, 100 - 36 + 455 - 132)

    def test_prices_change_purchasing_power_of_the_same_claim(self):
        expected = {"fiat": 98, "btc": 102, "btc_backed": 100}
        self.assertEqual(
            {name: mobility._real_carry(100, change) for name, change in mobility.PRICE_CHANGE_BP.items()},
            expected,
        )
        self.assertEqual(mobility._real_carry(1, 200), 0)
        self.assertEqual(mobility._real_carry(1, -200), 1)

    def test_equal_prices_make_regime_names_inert(self):
        baseline = dict(housing_supply="constrained", cycle="recession", fertility="responsive",
                        migration="responsive", income_protection="high", job_loss_risk="low", seed=29)
        with patch.dict(mobility.PRICE_CHANGE_BP, fiat=0, btc=0, btc_backed=0):
            fiat = mobility.run(regime="fiat", **baseline)
            self.assertEqual(fiat, mobility.run(regime="btc", **baseline))
            self.assertEqual(fiat, mobility.run(regime="btc_backed", **baseline))

    def test_grid_axes_are_crossed_with_common_seeds(self):
        cases = list(mobility.cases())
        self.assertEqual(len(cases), 48 * 9 * len({case["seed"] for case in cases}))
        self.assertEqual(len(cases), len({tuple(sorted(case.items())) for case in cases}))
