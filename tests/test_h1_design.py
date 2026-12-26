"""Independent examples for the draft decision rule, not a confirmation run."""
from fractions import Fraction
import unittest

from tools.plan import ROOT, read, study_check


class H1Design(unittest.TestCase):
    def setUp(self):
        self.study = read(ROOT / "protocol/study.json")

    def test_custody_is_subtracted_once(self):
        # Same 100 committed in both arms, one payment and no price changes.
        lend, cash = (-100, 105), (-100, 100)
        net = sum(lend) - sum(cash)
        self.assertEqual(net, 5)
        self.assertEqual(Fraction(net, 2 * 50), Fraction(1, 20))
        self.assertEqual(self.study["endpoints"]["V"]["statistic"],
                         "net_of_custody_X / (eligible_households * L_star)")
        self.study["endpoints"]["V"]["statistic"] = "V(X)-custody, normalized by L_star"
        with self.assertRaisesRegex(ValueError, "custody"):
            study_check(self.study)

    def test_participation_is_a_feasibility_condition(self):
        self.assertTrue(self.study["inference"]["require_voluntary_subscription"])
        # A positive pooled cash surplus can conceal one investor's refusal.
        terms = [(105, 100, 110), (108, 100, 101)]
        self.assertGreater(sum(pool - cash for pool, cash, _ in terms), 0)
        self.assertEqual([pool > alternative for pool, _, alternative in terms], [False, True])
        self.study["inference"]["require_voluntary_subscription"] = False
        with self.assertRaisesRegex(ValueError, "subscription"):
            study_check(self.study)

    def test_cap_and_extension_are_one_package(self):
        self.assertEqual(self.study["contracts"]["C"]["expiry"], 40)
        self.assertEqual(self.study["contracts"]["X"]["expiry"], 60)
        self.assertIn("equal-maturity controls", self.study["exploratory"])
        self.assertEqual(self.study["inference"]["primary_comparison"],
                         "cap_with_extension_vs_level")
