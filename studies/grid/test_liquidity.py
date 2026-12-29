"""Independent worked examples for the synthetic liquidity ledger."""

import unittest

from studies.grid.liquidity import funded_transfer, run


class LiquidityExamples(unittest.TestCase):
    def test_repayment_writedown_and_distinct_caps(self):
        for rule, lending, money_change, credit_change in (
            ("none", 18, 8, 8),
            ("net_money", 12.5, 2.5, 2.5),
            ("net_credit", 12, 2, 2),
            ("gross_credit", 2, -8, -8),
            ("cpi", 10, 0, 0),
        ):
            with self.subTest(rule=rule):
                row = run(rule=rule, demand=18)
                self.assertEqual(row["gross_lending"], lending)
                self.assertEqual(row["net_transaction_money"], money_change)
                self.assertEqual(row["net_credit"], credit_change)
                self.assertEqual(row["closing_equity"], 10)
        default = run(rule="net_credit", demand=12.5, defaults=3)
        self.assertEqual(default["gross_lending"], 3)
        self.assertEqual(default["net_transaction_money"], -7)
        self.assertEqual(default["net_credit"], -10)
        self.assertEqual(default["closing_equity"], 7)
        self.assertEqual(default["first_limit"], "capital")

    def test_re_lending_replaces_destroyed_deposits_before_expanding_them(self):
        for demand in (7, 10, 12.5):
            row = run(rule="net_money", demand=demand)
            self.assertEqual(row["gross_lending"], demand)
            self.assertEqual(row["net_transaction_money"], demand - 10)
            self.assertEqual(row["closing_reserves"], 30)
            self.assertEqual(row["bank_residual"], 0)
            self.assertEqual(row["base_residual"], 0)

    def test_cpi_target_can_miss_with_compliant_lending(self):
        row = run(rule="cpi", demand=18, price_shock=1)
        self.assertEqual(row["gross_lending"], 10)
        self.assertEqual(row["forecast_cpi_pct"], 2.5)
        self.assertEqual(row["cpi_pct"], 3.5)
        self.assertEqual(row["first_limit"], "cpi")

    def test_redemption_and_authority(self):
        fixed = run(regime="btc", redemption=34)
        self.assertEqual(fixed, run(regime="fixed_conventional", redemption=34))
        self.assertEqual(fixed, run(regime="btc_backed_fractional", redemption=34))
        self.assertEqual(fixed["redemption_failed"], 4)
        self.assertEqual(fixed["first_limit"], "redemption")
        self.assertEqual(fixed["closing_public_cash"], 30)
        self.assertEqual(fixed["net_transaction_money"], -14)
        fiat = run(regime="fiat", redemption=34)
        self.assertEqual(fiat["redemption_failed"], 0)
        self.assertEqual(fiat["base_issued"], 12)
        self.assertEqual(fiat["closing_bank_advance"], 12)
        self.assertEqual(fiat["closing_reserves"], 8)
        self.assertEqual(fiat["gross_lending"], 0)
        self.assertEqual(fiat["first_limit"], "reserves")

    def test_prefunding_and_payer(self):
        recap = run(defaults=3, demand=18, intervention="recap", fund_budget=2)
        self.assertEqual(recap["fund_spent"], 2)
        self.assertEqual(recap["fund_unmet"], 4)
        self.assertEqual(recap["fund_available"], 0)
        self.assertEqual(recap["closing_equity"], 9)
        self.assertEqual(recap["base_issued"], 0)
        self.assertEqual(recap["gross_lending"], 18)
        mortgage = run(demand=7, intervention="mortgage", fund_budget=8)
        self.assertEqual(mortgage["net_credit"], -9)
        self.assertEqual(mortgage["net_transaction_money"], -3)
        self.assertEqual(mortgage["closing_reserves"], 36)
        guarantee = run(defaults=3, intervention="sme_guarantee", fund_budget=2)
        self.assertEqual(guarantee["fund_spent"], 1.5)
        self.assertEqual(guarantee["fund_committed"], 0.5)
        self.assertEqual(guarantee["fund_available"], 0)
        self.assertEqual(guarantee["closing_equity"], 8.5)
        transfer = run(rule="net_money", intervention="household", fund_budget=15)
        self.assertEqual(transfer["gross_lending"], 0)
        self.assertEqual(transfer["net_transaction_money"], 5)
        self.assertEqual(transfer["rule_excess"], 2.5)
        self.assertEqual(transfer["first_limit"], "net_money")
        self.assertEqual(transfer["base_issued"], 0)
        self.assertEqual(transfer["base_open"], transfer["base_close"])
        pension = run(intervention="pension", fund_budget=8, funding_source="premium")
        self.assertEqual(pension["direct_transfer"], 6)
        self.assertEqual(pension["fund_payer"], "prior premium payers")
        self.assertEqual(pension["fund_available"], 2)

    def test_funded_relending_transfers_cash_without_creating_deposits(self):
        for method, term_claim in (("direct", 0), ("term_pool", 10)):
            for demand, funded in ((7, 7), (10, 10), (12.5, 10)):
                with self.subTest(method=method, demand=demand):
                    row = funded_transfer(demand=demand, method=method)
                    self.assertEqual(row["gross_lending"], funded)
                    self.assertEqual(row["denied_lending"], demand - funded)
                    self.assertEqual(row["lender_cash_close"], 10 - funded)
                    self.assertEqual(row["new_borrower_cash_close"], funded)
                    self.assertEqual(row["net_credit"], funded - 10)
                    self.assertEqual(row["net_transaction_money"], 0)
                    self.assertEqual(row["nonredeemable_term_claim"], term_claim)
                    self.assertEqual(row["base_open"], row["base_close"])

    def test_invalid_fractional_tick_is_rejected(self):
        with self.assertRaises(ValueError):
            run(demand=12.501)


if __name__ == "__main__":
    unittest.main()
