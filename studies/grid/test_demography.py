"""Independent arithmetic and matched-case controls for the demographic screen."""

import unittest
from math import isfinite, prod
from unittest.mock import patch

from studies.grid import demography


BASE = {
    "fertility": 2.1,
    "migration": "zero",
    "productivity": 0.0,
    "longevity": "stable",
    "pension": "payg",
    "housing": "flexible",
    "mortgage": "fixed_nominal",
    "money": "btc",
    "credit": "market",
    "years": 50,
}


def scenario(**overrides):
    return demography.run(**(BASE | overrides))


class DemographyTest(unittest.TestCase):
    def test_stationary_population_and_real_accounts(self):
        result = scenario()
        self.assertAlmostEqual(result["children"], 20)
        self.assertAlmostEqual(result["workers"], 45 * 20 / 21)
        self.assertAlmostEqual(result["retirees"], 20 * 20 / 21)
        self.assertAlmostEqual(result["population"], 20 + 65 * 20 / 21)
        self.assertAlmostEqual(result["old_age_dependency"], 20 / 45)
        self.assertAlmostEqual(result["real_output_index"], 1)
        self.assertAlmostEqual(result["real_output_per_capita_index"], 1)
        self.assertAlmostEqual(result["pension_unpaid_share"], 0)
        self.assertAlmostEqual(result["worker_pension_share"], 0.35 * 20 / 45)
        self.assertAlmostEqual(result["housing_shortfall_share"], 0)
        self.assertAlmostEqual(result["cpi_index"], 1)
        self.assertAlmostEqual(result["mortgage_service_share"], 0.20)

    def test_fertility_migration_productivity_and_longevity_directions(self):
        low = scenario(fertility=0.8, years=150)
        high = scenario(fertility=3.0, years=150)
        replacement = scenario(fertility=0.8, migration="replacement", years=150)
        aging = scenario(longevity="substantial")
        per_worker = scenario(fertility=0.8, productivity=0.02, years=150)
        self.assertLess(low["children"], high["children"])
        self.assertLess(low["real_output_index"], low["real_output_per_capita_index"])
        self.assertAlmostEqual(replacement["workers"], 45 * 20 / 21)
        self.assertAlmostEqual(aging["old_age_dependency"], 30 / 45)
        self.assertAlmostEqual(
            per_worker["real_output_per_capita_index"] / low["real_output_per_capita_index"],
            1.02**150,
        )

    def test_controls_hold_real_processes_and_indexed_contracts_equal(self):
        fiat = scenario(money="fiat", mortgage="indexed", fertility=1.2)
        bitcoin = scenario(money="btc", mortgage="indexed", fertility=1.2)
        for key in (
            "population", "children", "workers", "retirees", "real_output_index",
            "real_output_per_capita_index", "housing_shortfall_share", "pension_unpaid_share",
            "mortgage_service_share", "peak_mortgage_service_share",
        ):
            self.assertEqual(fiat[key], bitcoin[key], key)
        self.assertGreater(fiat["cpi_index"], bitcoin["cpi_index"])
        self.assertGreater(
            scenario(money="btc")["mortgage_service_share"],
            scenario(money="fiat")["mortgage_service_share"],
        )

    def test_credit_limit_levy_and_housing_shortfall(self):
        capped = scenario(money="fiat", credit="capped", productivity=0.04)
        market = scenario(money="fiat", credit="market", productivity=0.04)
        steady = scenario(credit="stabilization")
        contraction = scenario(fertility=0.8, credit="stabilization", years=150)
        flexible = scenario(fertility=3.0, migration="positive", housing="flexible")
        constrained = scenario(fertility=3.0, migration="positive", housing="constrained")
        self.assertLessEqual(capped["peak_credit_growth"], 0.025 + 1e-12)
        self.assertGreater(market["peak_credit_growth"], 0.025)
        self.assertAlmostEqual(steady["peak_stabilization_levy_share"], 0)
        self.assertGreater(contraction["peak_stabilization_levy_share"], 0)
        self.assertLessEqual(contraction["peak_stabilization_levy_share"], 0.01 + 1e-12)
        self.assertGreater(constrained["housing_shortfall_share"], flexible["housing_shortfall_share"])

    def test_funded_transition_has_explicit_contributions(self):
        funded = scenario(pension="funded")
        hybrid = scenario(pension="hybrid")
        self.assertAlmostEqual(funded["worker_pension_share"], 0.12)
        self.assertAlmostEqual(funded["pension_unpaid_share"], 1 - 0.12 / (0.35 * 20 / 45))
        self.assertGreater(funded["pension_unpaid_share"], hybrid["pension_unpaid_share"])

    def test_monetary_paths_and_extreme_population(self):
        inputs = {"fertility": 0.8, "migration": "negative", "years": 150}
        bitcoin = scenario(money="btc", **inputs)
        backed = scenario(money="btc_backed", **inputs)
        self.assertGreater(bitcoin["workers"], 0)
        self.assertAlmostEqual(bitcoin["monetary_base_index"], 1)
        self.assertAlmostEqual(backed["monetary_base_index"], 1.02**150)
        for rule in ("market", "capped", "stabilization"):
            fiat = scenario(money="fiat", credit=rule, **inputs)
            self.assertAlmostEqual(fiat["cpi_index"], 1.02**150)
            self.assertGreater(fiat["monetary_base_index"], 0)
            self.assertEqual(fiat["money_velocity_index"], bitcoin["money_velocity_index"])
            self.assertEqual(fiat["workers"], bitcoin["workers"])

    def test_money_rename_control_includes_nominal_loans(self):
        inputs = {
            "fertility": 1.2,
            "migration": "negative",
            "credit": "stabilization",
            "years": 150,
        }
        original = scenario(money="btc_backed", **inputs)
        with patch.dict(demography.MONEY_PATHS, btc=demography.MONEY_PATHS["btc_backed"]):
            renamed = scenario(money="btc", **inputs)
        self.assertEqual(renamed, original)

    def test_worker_commitments_keep_paid_pensions_and_contract_costs(self):
        steady = scenario()
        self.assertAlmostEqual(steady["peak_worker_commitments_share"], 0.20 + 0.35 * 20 / 45)
        growing = scenario(fertility=3.0, migration="positive", pension="funded", years=150)
        self.assertGreater(growing["pension_assets_to_output"], 0)
        self.assertGreater(growing["pension_capital_payer_share"], 0)
        self.assertLessEqual(growing["pension_capital_payer_share"], 0.70)

    def test_pension_sensitivity_separates_legacy_funding_and_contribution_ceiling(self):
        inputs = {"fertility": 2.1, "productivity": 0.0, "years": 50}
        empty = demography.pension_run(
            **inputs, pension="funded", contribution_ceiling=0.12, opening_fund="empty",
        )
        legacy = demography.pension_run(
            **inputs, pension="funded", contribution_ceiling=0.12, opening_fund="legacy",
        )
        low_payg = demography.pension_run(
            **inputs, pension="payg", contribution_ceiling=0.12, opening_fund="legacy",
        )
        high_payg = demography.pension_run(
            **inputs, pension="payg", contribution_ceiling=0.20, opening_fund="empty",
        )
        self.assertAlmostEqual(empty["pension_unpaid_share"], 1 - 0.12 / (0.35 * 20 / 45))
        self.assertAlmostEqual(empty["pension_unpaid_share"], low_payg["pension_unpaid_share"])
        self.assertEqual(low_payg["opening_legacy_transfer_to_output"], 0)
        self.assertEqual(empty["opening_legacy_transfer_to_output"], 0)
        self.assertAlmostEqual(legacy["opening_legacy_transfer_to_output"], 2 * 0.65)
        annual_gap = 0.65 * (0.35 * 20 / 45 - 0.12)
        return_multiplier = 1.02**inputs["years"]
        independently_valued_assets = 1.30 * return_multiplier - annual_gap * (return_multiplier - 1) / 0.02
        self.assertAlmostEqual(legacy["pension_assets_to_output"], independently_valued_assets)
        self.assertAlmostEqual(legacy["pension_unpaid_share"], 0)
        self.assertAlmostEqual(high_payg["pension_unpaid_share"], 0)
        self.assertEqual(prod(len(values) for values in demography.PENSION_AXES.values()), 1_080)
        first = next(demography.pension_cases())
        out = demography.pension_run(**first)
        self.assertEqual(tuple(out), tuple(empty))
        self.assertFalse(set(first) & set(out))

    def test_grid_shape_and_flat_result(self):
        # Enumerate no long-run trajectories here.
        self.assertEqual(prod(len(values) for values in demography.AXES.values()), 174_960)
        first = next(demography.cases())
        self.assertEqual(set(first), set(BASE))
        result = demography.run(**first)
        self.assertFalse(set(result) & set(first))
        self.assertNotIn("id", result)
        self.assertTrue(all(isinstance(value, (int, float)) and isfinite(value) for value in result.values()))
        self.assertEqual(tuple(result), tuple(scenario()))
