"""Known-parameter, weak-identification, and adverse-world calibration checks."""
from collections import Counter
from dataclasses import replace
from math import sqrt
import unittest

import numpy as np

from studies.fit.search import Draws, Moment, Parameter, SearchConfig, Structure, calibrate


PARAMETERS = (Parameter("wage_adjustment", 0, 2), Parameter("rate_response", 0, 4))
STRUCTURES = tuple(Structure(name, PARAMETERS) for name in ("flexible", "sticky", "credit_floor"))
DRAWS = Draws(tuple(range(110, 116)), tuple(range(210, 216)))
SHOCKS = {world: float(np.random.default_rng(world).uniform(-0.006, 0.006))
          for world in DRAWS.search + DRAWS.replay}
CONFIG = SearchConfig(
    search_steps=(0.25, 0.125, 0.0625, 0.03125),
    profile_steps=(0.25, 0.125, 0.0625, 0.03125),
    profile_grid=(0, 0.25, 0.375, 0.5, 0.625, 0.75, 1),
)
TRUTH = {"wage_adjustment": 0.75, "rate_response": 2.5}
# Invented survey releases start late, early credit reports suppress sparse cells,
# and the GDP series is available throughout. Values follow the equations at TRUTH.
MOMENTS = (
    Moment("wage_1997", "labour", "growth points", None, 0.15, 0.02, mandatory=False),
    Moment("wage_2000", "labour", "growth points", 2.25, 0.15, 0.02),
    Moment("wage_2003", "labour", "growth points", 4.5, 0.15, 0.02),
    Moment("gdp_1997", "activity", "growth points", 3.25, 0.15, 0.02),
    Moment("gdp_2000", "activity", "growth points", 6.5, 0.15, 0.02),
    Moment("gdp_2003", "activity", "growth points", 9.75, 0.15, 0.02),
    Moment("arrears_1997", "credit", "loans per thousand", None, 0.15, 0.02, mandatory=False),
    Moment("arrears_2000", "credit", "loans per thousand", None, 0.15, 0.02, mandatory=False),
    Moment("arrears_2003", "credit", "loans per thousand", 4.25, 0.15, 0.02),
)
ALTERNATE = {"labour": 1, "activity": 2, "credit": 3}


def simulated(structure, parameters, world):
    wage, rate = parameters["wage_adjustment"], parameters["rate_response"]
    # Fixed world-level shock shared across periods and candidates.
    noise = SHOCKS[world]
    return {
        "wage_1997": 10000 if structure == "flexible" else None,
        "wage_2000": 3 * wage + noise,
        "wage_2003": 6 * wage + noise,
        "gdp_1997": wage + rate + noise,
        "gdp_2000": 2 * (wage + rate) + noise,
        "gdp_2003": 3 * (wage + rate) + noise,
        "arrears_2003": 6 - rate + wage + noise + {"sticky": 1, "credit_floor": 2}.get(structure, 0),
    }


class SearchTest(unittest.TestCase):
    def calibrate(self, runner=simulated, moments=MOMENTS, structures=STRUCTURES, config=CONFIG):
        return calibrate(structures, moments, runner, DRAWS,
                         alternate_domain_weights=ALTERNATE, config=config)

    def test_recovers_known_values_and_rejects_wrong_structures(self):
        report = self.calibrate()
        self.assertEqual(report.status, "identified_in_search")
        self.assertEqual({row.structure for row in report.retained}, {"flexible"})
        truth = next(row for row in report.retained if row.parameters == TRUTH)
        self.assertTrue(truth.search.admissible)
        self.assertEqual(truth.replay.by_moment["wage_1997"].status, "unobserved")
        self.assertIsNone(truth.replay.by_moment["wage_1997"].residual)
        search_mean = sum(SHOCKS[world] for world in DRAWS.search) / 6
        replay_mean = sum(SHOCKS[world] for world in DRAWS.replay) / 6
        self.assertNotAlmostEqual(search_mean, replay_mean)
        expected_mcse = sqrt(sum((SHOCKS[world] - replay_mean) ** 2 for world in DRAWS.replay) / 5 / 6)
        for key in ("wage_2000", "arrears_2003"):
            self.assertAlmostEqual(truth.search.by_moment[key].residual, search_mean)
            self.assertAlmostEqual(truth.replay.by_moment[key].residual, replay_mean)
            self.assertAlmostEqual(truth.replay.by_moment[key].mcse, expected_mcse)
        for fit in report.retained:
            self.assertLessEqual(abs(fit.parameters["wage_adjustment"] - TRUTH["wage_adjustment"]), 0.03)
            self.assertLessEqual(abs(fit.parameters["rate_response"] - TRUTH["rate_response"]), 0.08)
        self.assertEqual(report, self.calibrate())

    def test_scores_weight_domains_and_archive_entire_search_before_replay(self):
        calls = []

        def spy(structure, parameters, world):
            calls.append((structure, tuple(parameters.items()), world))
            return simulated(structure, parameters, world)

        report = self.calibrate(spy)
        self.assertTrue(all(row.replay is not None for row in report.candidates))
        wrong = next(row for row in report.candidates
                     if row.structure == "sticky" and row.parameters == TRUTH)
        mean = sum(SHOCKS[world] for world in DRAWS.search) / 6
        regular, shifted = (mean / 0.15) ** 2, ((1 + mean) / 0.15) ** 2
        self.assertAlmostEqual(wrong.search.domain_equal, (2 * regular + shifted) / 3)
        self.assertAlmostEqual(wrong.search.alternate, (3 * regular + 3 * shifted) / 6)
        first_replay = next(i for i, (_, _, world) in enumerate(calls) if world in DRAWS.replay)
        seen_search = {(name, params) for name, params, world in calls[:first_replay]}
        self.assertTrue(all((row.structure, tuple(row.parameters.items())) in seen_search
                            for row in report.candidates))
        self.assertEqual({(name, params) for name, params, world in calls if world in DRAWS.replay},
                         {(row.structure, tuple(row.parameters.items())) for row in report.candidates})
        for structure in STRUCTURES:
            counts = Counter((origin.weighting, origin.start)
                             for row in report.candidates if row.structure == structure.name
                             for origin in row.origins if origin.phase == "search" and origin.is_start)
            self.assertEqual(set(counts), {("domain_equal", i) for i in range(CONFIG.starts)} |
                             {("alternate", i) for i in range(CONFIG.starts)})
            self.assertEqual(set(counts.values()), {1})
        self.assertEqual(len({budget.search_slots for budget in report.budgets}), 1)

    def test_scaled_jacobian_and_nuisance_refit(self):
        report = self.calibrate()
        diagnostics = next(item for item in report.diagnostics
                           if item.structure == "flexible" and item.weighting == "domain_equal")
        matrix = np.array(((6, 0), (12, 0), (2, 4), (4, 8), (6, 12), (2, -4))) / 0.15
        expected = np.linalg.svd(matrix, compute_uv=False)
        self.assertEqual(tuple(row.step for row in diagnostics.jacobian), CONFIG.jacobian_steps)
        for row in diagnostics.jacobian:
            np.testing.assert_allclose(row.singular_values, expected)
            self.assertEqual(row.rank, 2)
        rate = next(profile for profile in diagnostics.profiles if profile.parameter == "rate_response")
        fixed = next(point for point in rate.points if point.value == 2.0)
        self.assertEqual(fixed.parameters["rate_response"], 2)
        self.assertGreater(fixed.parameters["wage_adjustment"], TRUTH["wage_adjustment"])
        frozen_loss = score_at_fixed_rate(0.75, 2.0)
        self.assertLess(fixed.search_loss, frozen_loss)

    def test_profile_uses_frozen_archive_for_minimum_and_replay_permissibility(self):
        structures = (Structure("coupled", (Parameter("x", 0, 1), Parameter("y", 0, 1))),)
        moments = (Moment("sum", "one", "units", 0.75, 0.01, 0),
                   Moment("second", "one", "units", 0.75, 1, 0))

        def coupled_fit(structure, parameters, world):
            return {"sum": parameters["x"] + parameters["y"], "second": parameters["y"]}

        report = calibrate(structures, moments, coupled_fit, Draws((1, 2), (3, 4)),
                           alternate_domain_weights={"one": 1})
        retained = next(row for row in report.retained if row.parameters == {"x": 0.75, "y": 0})
        for diagnostics in report.diagnostics:
            profile = next(row for row in diagnostics.profiles if row.parameter == "y")
            point = next(row for row in profile.points if row.value == 0)
            self.assertEqual(point.parameters, retained.parameters)
            self.assertAlmostEqual(point.search_loss, 0.28125)
            self.assertAlmostEqual(point.replay_loss, 0.28125)
            self.assertTrue(point.permissible)

        def replay_rejects_minimum(structure, parameters, world):
            result = coupled_fit(structure, parameters, world)
            if world in (3, 4) and parameters == retained.parameters:
                result["second"] = 2
            return result

        looser_moments = (replace(moments[0], tolerance=0.05), moments[1])
        updated = calibrate(structures, looser_moments, replay_rejects_minimum, Draws((1, 2), (3, 4)),
                            alternate_domain_weights={"one": 1})
        self.assertTrue(any(row.parameters["y"] == 0 for row in updated.retained))
        self.assertNotIn(retained.parameters, [row.parameters for row in updated.retained])
        for diagnostics in updated.diagnostics:
            profile = next(row for row in diagnostics.profiles if row.parameter == "y")
            point = next(row for row in profile.points if row.value == 0)
            self.assertEqual(point.parameters, retained.parameters)
            self.assertAlmostEqual(point.search_loss, 0.28125)
            self.assertAlmostEqual(point.replay_loss, 0.78125)
            self.assertTrue(point.permissible)

    def test_weak_identification_retains_distinct_nuisance_values(self):
        # Remove wage and credit information, retaining missing rows to expose the gaps.
        moments = tuple(replace(row, observed=None, mandatory=False) if row.domain != "activity" else row
                        for row in MOMENTS)
        report = self.calibrate(moments=moments, structures=STRUCTURES[:1])
        self.assertEqual(report.status, "underidentified")
        self.assertEqual(set(report.unobserved_domains), {"labour", "credit"})
        self.assertGreater(max(row.parameters["wage_adjustment"] for row in report.retained)
                           - min(row.parameters["wage_adjustment"] for row in report.retained), 1)
        self.assertTrue(all(row.rank == 1 for group in report.diagnostics for row in group.jacobian))
        self.assertTrue(any(point.permissible for group in report.diagnostics
                            for profile in group.profiles for point in profile.points))

    def test_flat_profiles_block_identification_with_narrow_replay_and_full_rank(self):
        structures = (Structure("bounded", (Parameter("x", 0, 1),)),)
        moments = (Moment("left", "one", "units", 0, 1, 0),
                   Moment("right", "one", "units", 0, 1, 0))

        def flat_fit(structure, parameters, world):
            x = parameters["x"]
            return {"left": sqrt(2 * x), "right": sqrt(2 * (1 - x))}

        report = calibrate(structures, moments, flat_fit, Draws((1, 2), (3, 4)),
                           alternate_domain_weights={"one": 1})
        self.assertEqual([row.parameters["x"] for row in report.retained], [0.5])
        for diagnostics in report.diagnostics:
            for jacobian in diagnostics.jacobian:
                self.assertEqual(jacobian.rank, 1)
            profile, = diagnostics.profiles
            self.assertTrue({0, 0.25, 0.5, 0.75, 1}.issubset(point.value for point in profile.points))
            for point in profile.points:
                self.assertAlmostEqual(point.search_loss, 1)
                self.assertAlmostEqual(point.replay_loss, 1)
        self.assertEqual(report.status, "underidentified")
        self.assertTrue(any("flat x profile" in reason for reason in report.identification_limits))

    def test_fresh_missing_world_or_excess_mc_error_cannot_pass(self):
        def disturbed(structure, parameters, world):
            values = simulated(structure, parameters, world)
            if world == DRAWS.replay[0]:
                values["arrears_2003"] = None
            if world in DRAWS.replay:
                values["wage_2000"] = 3 * parameters["wage_adjustment"] + (world - DRAWS.replay[0] - 2.5) * 0.12
            return values

        report = self.calibrate(disturbed, structures=STRUCTURES[:1])
        self.assertEqual(report.status, "no_admissible_fit")
        self.assertFalse(report.retained)
        truth = next(row for row in report.candidates if row.parameters == TRUTH)
        self.assertTrue(truth.search.admissible)
        self.assertEqual(truth.replay.by_moment["arrears_2003"].missing_worlds, (DRAWS.replay[0],))
        self.assertIsNone(truth.replay.domain_equal)
        wage = truth.replay.by_moment["wage_2000"]
        self.assertAlmostEqual(wage.residual, 0)
        self.assertGreater(wage.mcse, MOMENTS[1].max_mcse)
        self.assertFalse(wage.passes)
        self.assertTrue(all(row.jacobian_anchor_kind == "search_loss" for row in report.diagnostics))
        self.assertTrue(all(tuple(check.rank for check in row.jacobian) == (2, 2, 2)
                            for row in report.diagnostics))

    def test_mc_threshold_without_missing_world(self):
        def disturbed(structure, parameters, world):
            values = simulated(structure, parameters, world)
            if world in DRAWS.replay:
                values["wage_2000"] = 3 * parameters["wage_adjustment"] + (world - DRAWS.replay[0] - 2.5) * 0.12
            return values

        report = self.calibrate(disturbed, structures=STRUCTURES[:1])
        truth = next(row for row in report.candidates if row.parameters == TRUTH)
        self.assertAlmostEqual(truth.replay.by_moment["wage_2000"].residual, 0)
        self.assertIsNotNone(truth.replay.domain_equal)
        self.assertFalse(truth.replay.admissible)
        self.assertEqual(report.status, "no_admissible_fit")

    def test_missing_mandatory_target_blocks_complete_simulation(self):
        moments = (replace(MOMENTS[0], mandatory=True), *MOMENTS[1:])
        report = self.calibrate(moments=moments, structures=STRUCTURES[:1])
        truth = next(row for row in report.candidates if row.parameters == TRUTH)
        self.assertIsNotNone(truth.replay.domain_equal)
        self.assertFalse(truth.replay.by_moment["wage_1997"].passes)
        self.assertEqual(report.status, "no_admissible_fit")

    def test_intersecting_draws_and_bad_tolerance_are_rejected_before_running(self):
        def unused(*_):
            self.fail("invalid design reached the runner")

        with self.assertRaisesRegex(ValueError, "disjoint"):
            calibrate(STRUCTURES, MOMENTS, unused, Draws((1, 2), (2, 3)),
                      alternate_domain_weights=ALTERNATE, config=CONFIG)
        with self.assertRaisesRegex(ValueError, "tolerances"):
            self.calibrate(unused, (replace(MOMENTS[0], tolerance=0), *MOMENTS[1:]))


def score_at_fixed_rate(wage, rate):
    z = 0.15
    return (
        ((3 * wage - 2.25) ** 2 + (6 * wage - 4.5) ** 2) / (2 * z**2)
        + sum((n * (wage + rate - 3.25)) ** 2 for n in range(1, 4)) / (3 * z**2)
        + (6 - rate + wage - 4.25) ** 2 / z**2
    ) / 3
