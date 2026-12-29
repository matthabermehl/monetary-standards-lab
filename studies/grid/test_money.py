from fractions import Fraction
import unittest

from studies.grid import money


def example(regime, *, basket="flat", issuance="none", run_bps=8000, market="sole"):
    return money.run(
        regime=regime, basket=basket, issuance=issuance, run_bps=run_bps, market=market
    )


class MoneyTests(unittest.TestCase):
    def test_fractional_run_leaves_claims_and_conserves_reserves(self):
        row = example("fractional")
        self.assertEqual(row["redemption_requested_tokens"], 32_000)
        self.assertEqual(row["redemption_paid_tokens"], 24_000)
        self.assertEqual(row["redemption_unmet_tokens"], 8_000)
        self.assertEqual(row["reserve_end_btc_ticks"], 0)
        self.assertEqual(row["outstanding_tokens"], 16_000)
        self.assertEqual(row["asset_end_btc_ticks"], 16_000)
        self.assertEqual(row["private_btc_end_ticks"], 40_000)
        self.assertEqual(row["end_asset_shortfall_btc_ticks"], 0)

    def test_proportional_crawl_preserves_proportional_opening_claims(self):
        row = example("crawl_250", issuance="holders")
        self.assertEqual(row["new_tokens"], 1000)
        self.assertEqual(row["issue_borrower_tokens"], 75)
        self.assertEqual(row["issue_saver_tokens"], 300)
        self.assertEqual(row["issue_wealthy_tokens"], 625)
        self.assertEqual(
            Fraction(row["quote_btc_num"], row["quote_token_den"]), Fraction(40, 41)
        )
        self.assertEqual(row["new_issue_net_borrower_btc_ticks"], 0)
        self.assertEqual(row["new_issue_net_saver_btc_ticks"], 0)
        self.assertEqual(row["new_issue_net_wealthy_btc_ticks"], 0)

    def test_redemption_ceiling_can_raise_quote_only_to_funded_limit(self):
        cheap = example("cpi_redemption", basket="appreciation")
        mild = example("cpi_redemption", basket="depreciation")
        dear = example("cpi_redemption", basket="import_shock")
        posted = example("cpi_posted", basket="import_shock")
        self.assertLess(cheap["quoted_cpi_bps"], 2500)
        self.assertEqual(mild["treasury_capital_used_btc_ticks"], 2147)
        self.assertEqual(mild["quoted_cpi_bps"], 250)
        self.assertEqual(dear["ceiling_funding_gap_btc_ticks"], 8683)
        self.assertEqual(dear["quoted_cpi_bps"], 2273)
        self.assertEqual(dear["baskets_unfilled"], 0)
        self.assertEqual(posted["quoted_cpi_bps"], 250)
        self.assertEqual(posted["baskets_unfilled"], 241)

    def test_insurance_improves_credit_compensation_from_a_funded_pool(self):
        insurance = example("crawl_200", basket="import_shock", issuance="insurance")
        bank = example("crawl_200", basket="import_shock", issuance="banks")
        self.assertEqual(insurance["issue_insurer_tokens"], 800)
        self.assertEqual(bank["issue_bank_tokens"], 800)
        self.assertEqual(insurance["insurance_paid_tokens"], 263)
        self.assertEqual(insurance["loan_repayment_local_ticks"], 787)
        self.assertEqual(insurance["redemption_bank_btc_ticks"], 823)
        self.assertEqual(insurance["ending_bank_local_ticks"], 210)
        self.assertEqual(insurance["ending_borrower_local_ticks"], 443)
        self.assertEqual(insurance["ending_insurer_local_ticks"], 107)
        self.assertEqual(insurance["loan_break_even_interest_bps"], 200)
        self.assertEqual(bank["loan_break_even_interest_bps"], 3600)
        self.assertEqual(bank["insurance_paid_tokens"], 0)
        self.assertGreater(insurance["loan_minus_btc_hold_ticks"], bank["loan_minus_btc_hold_ticks"])

    def test_voluntary_choice_responds_to_funding_and_access(self):
        low = example("fixed", market="competitive_low_cost")
        high = example("fixed", market="competitive_high_cost")
        fragile = example("fractional", market="competitive_low_cost")
        fiat = example("fiat", market="competitive_low_cost")
        self.assertGreater(low["candidate_users"], high["candidate_users"])
        self.assertGreater(low["candidate_users"], fragile["candidate_users"])
        self.assertEqual(fiat["candidate_users"], 0)
        self.assertEqual(low["candidate_users"] + low["fiat_users"], 3)

    def test_largest_remainder_tie_and_accounting(self):
        self.assertEqual(money._allocate(4, (1, 1, 1)), (2, 1, 1))
        row = example("crawl_250", issuance="equal", run_bps=10_000)
        self.assertEqual(row["redeemed_btc_ticks"], 40_000)
        self.assertEqual(row["reserve_end_btc_ticks"], 0)
        self.assertEqual(row["outstanding_tokens"], 0)
        self.assertEqual(row["issue_borrower_tokens"], 334)

    def test_treasury_keeps_btc_redeemed_from_its_own_award(self):
        row = example("crawl_250", issuance="treasury")
        self.assertEqual(row["redemption_treasury_btc_ticks"], 780)
        self.assertEqual(row["treasury_btc_end_ticks"], 4_780)
        self.assertEqual(row["private_btc_end_ticks"], 31_220)
        self.assertEqual(row["reserve_end_btc_ticks"], 8_000)

    def test_local_holding_comparator_gets_holder_award(self):
        row = example("crawl_250", issuance="holders")
        self.assertEqual(row["local_hold_incremental_issue_tokens"], 25)
        self.assertEqual(row["loan_payoff_btc_ticks"], 1024)
        self.assertEqual(row["loan_minus_local_hold_btc_ticks"], 24)
