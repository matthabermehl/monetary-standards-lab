import unittest
from fractions import Fraction

from studies.grid import credit


class CreditTest(unittest.TestCase):
    def test_zero_rate_amortization_reconciles(self):
        claim = credit.project(credit.BORROWERS[-1], "fiat", "fixed", 0, "normal", "direct")
        self.assertEqual((claim.payments, claim.interest, claim.loss), (4800, 0, 0))
        self.assertEqual(claim.close_quarter, 40)

    def test_rounded_cap_expiry_and_protected_spending(self):
        borrower = credit.BORROWERS[1]
        capped = credit.project(borrower, "fiat", "cap_no_extension", 600, "normal", "bank")
        extended = credit.project(borrower, "fiat", "cap_extension", 600, "normal", "bank")
        self.assertEqual((capped.closure, capped.loss, capped.permitted_deferral), ("expiry", 24, 0))
        self.assertEqual((extended.closure, extended.close_quarter), ("repaid", 41))
        share = credit.project(borrower, "fiat", "income_share", 600, "permanent", "bank")
        self.assertEqual(share.protected_gap, 0)

    def test_realized_income_shock_preserves_origination(self):
        settings = dict(standard="fiat", institution="competition", contract="menu", pricing="grid")
        normal = credit.run(**settings, shock="normal")
        loss = credit.run(**settings, shock="permanent")
        for key in ("funded", "advanced_ticks", "quoted_rate_bps_sum", "expected_margin_real_ticks"):
            self.assertEqual(normal[key], loss[key], key)
        self.assertGreater(loss["need_gap_real_ticks"], normal["need_gap_real_ticks"])

    def test_defi_collateral_does_not_create_cash(self):
        b = credit.Borrower(0, 0, 0, 5520)
        claim = credit.project(b, "fiat", "fixed", 0, "permanent", "defi")
        self.assertEqual((claim.payments, claim.recovered, claim.loss), (0, 4692, 108))
        self.assertEqual(claim.recovered, claim.collateral_sale)

    def test_bank_settlement_drought_and_cash_hurdle(self):
        args = dict(standard="fiat", institution="bank", contract="fixed", pricing="grid")
        normal = credit.run(**args, shock="normal")
        drought = credit.run(**args, shock="drought")
        self.assertEqual((normal["funded"], drought["funded"]), (4, 2))
        self.assertEqual(drought["bank_settlement_room_ticks"], 11400 - 2 * (4800 + 95))
        quotes = credit.offers(credit.BORROWERS[-1], "fiat", "direct", "declining_2pct", "grid")
        self.assertEqual(quotes[0].rate_bps, 0)
        self.assertLess(quotes[0].margin, 0)

    def test_low_cap_can_reduce_current_payments(self):
        borrower = credit.BORROWERS[0]
        reference = credit.project(borrower, "fiat", "fixed", 1200, "normal", "bank")
        tight = credit.project(borrower, "fiat", "cap8_no_extension", 1200, "normal", "bank")
        extended = credit.project(borrower, "fiat", "cap8_extension", 1200, "normal", "bank")
        self.assertGreater(tight.permitted_deferral, 0)
        self.assertLess(tight.need_gap, reference.need_gap)
        self.assertLess(extended.loss, tight.loss)

    def test_declining_installments_are_priced_and_reconcile(self):
        opening = credit.declining_opening_instalment(Fraction(0))
        self.assertGreater(opening, 120)
        self.assertAlmostEqual(float(credit.DECLINE_WEIGHTS[4]), 0.98, places=10)
        declining = credit.project(credit.BORROWERS[-1], "fiat", "declining_2pct", 0, "normal", "bank")
        self.assertEqual((declining.payments, declining.loss, declining.close_quarter), (4800, 0, 40))

    def test_twin_and_admission_denominators(self):
        args = dict(institution="defi", contract="fixed", shock="normal", pricing="grid")
        result = credit.run(standard="btc", **args)
        self.assertEqual(result, credit.run(standard="fixed_twin", **args))
        self.assertGreater(result["underwriting_denied"], 0)
        self.assertEqual(result["households"], sum(result[key] for key in
                         ("funded", "self_funded", "underwriting_denied", "borrower_declined",
                          "no_viable_offer", "capacity_denied")))

    def test_invalid_combinations_and_waterfall(self):
        with self.assertRaises(ValueError):
            credit.run("btc", "defi", "menu", "normal", "grid")
        self.assertEqual(credit.bank_waterfall(-600, 400, 300), (0, 100, 200))
        with self.assertRaises(ValueError):
            credit.bank_waterfall(-701, 400, 300)


if __name__ == "__main__":
    unittest.main()
