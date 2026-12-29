"""Independent schedule and cash checks for the synthetic mortgage."""
from decimal import Decimal, localcontext
import unittest

from .mortgage import balance, quote, service


class Mortgage(unittest.TestCase):
    def offer(self, **changes):
        fixture = dict(principal=100_000, wages=10_000, room=100_000,
                       annual_rate=.03, loss_rate=0., pricing="fixed")
        return quote(**(fixture | changes))

    def test_fixed_and_risk_rate(self):
        baseline = self.offer()
        self.assertEqual((baseline.reason, baseline.annual_rate), ("accepted", .045))
        with localcontext() as ctx:
            ctx.prec = 40
            quarterly = Decimal("1.045").sqrt().sqrt() - 1
            due = Decimal(100_000) * quarterly / (1 - (1 + quarterly) ** -40)
        self.assertEqual(baseline.instalment, round(due))
        risk = self.offer(annual_rate=.05, loss_rate=.04, pricing="risk")
        self.assertEqual(risk.annual_rate, .075)
        self.assertGreater(risk.instalment, baseline.instalment)
        self.assertEqual(self.offer(annual_rate=.05, loss_rate=.04), baseline)

    def test_affordability_and_capacity(self):
        affordable = self.offer(principal=50_000, room=50_000)
        self.assertEqual(affordable.reason, "accepted")
        self.assertEqual(balance(affordable.account), 50_000)
        self.assertEqual(self.offer(room=99_999).reason, "capacity")
        self.assertEqual(self.offer(wages=2_000, room=1).reason, "affordability")
        self.assertIsNone(self.offer(wages=0).account)
        # For 40,000 principal, the rounded instalment is 1,243 ticks.
        self.assertEqual(self.offer(principal=40_000, wages=3_552).reason, "accepted")
        self.assertEqual(self.offer(principal=40_000, wages=3_551).reason, "affordability")

    def test_amortizes_and_reconciles_every_quarter(self):
        offer = self.offer()
        account = offer.account
        total_paid = 0
        for q in range(1, 41):
            record = service(account, 100_000)
            self.assertEqual(balance(account) + record.interest,
                             record.paid + record.loss + balance(record.account))
            self.assertEqual(record.due, record.paid)
            self.assertFalse(record.defaulted)
            self.assertEqual(record.loss, 0)
            if q < 40:
                self.assertEqual(record.paid, offer.instalment)
            total_paid += record.paid
            account = record.account
        self.assertEqual(service(account, 100_000).due, 0)
        self.assertEqual(balance(account), 0)
        with localcontext() as ctx:
            ctx.prec = 40
            rate = Decimal("1.045").sqrt().sqrt() - 1
            expected_tail = (100_000 * (1 + rate) ** 39 -
                             offer.instalment * ((1 + rate) ** 39 - 1) / rate) * (1 + rate)
        self.assertEqual(total_paid, 39 * offer.instalment + round(expected_tail))

    def test_arrears_default_conserves_posted_principal(self):
        account = self.offer().account
        first = service(account, 0)
        second = service(first.account, 0)
        third = service(second.account, 0)
        self.assertFalse(first.defaulted)
        self.assertFalse(second.defaulted)
        self.assertTrue(third.defaulted)
        self.assertGreater(third.due, 3 * first.due)
        self.assertEqual(third.paid, 0)
        self.assertEqual(third.loss, 100_000 + first.interest + second.interest + third.interest)
        self.assertEqual(balance(third.account), 0)

    def test_unpaid_final_instalment_is_a_loss_even_without_prior_arrears(self):
        offer = self.offer()
        account = offer.account
        for _ in range(39):
            account = service(account, offer.instalment).account
        record = service(account, 100)
        self.assertTrue(record.defaulted)
        self.assertEqual(record.paid, 100)
        self.assertIsNone(record.account)
        self.assertEqual(record.due, balance(account) + record.interest)
        self.assertEqual(record.loss, record.due - record.paid)

    def test_rejects_invalid_ticks_and_rate(self):
        for case in ({"principal": 0}, {"principal": True}, {"room": -1},
                     {"wages": 10_000.0}, {"annual_rate": float("nan")},
                     {"loss_rate": -1}, {"pricing": "other"}):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.offer(**case)
        with self.assertRaises(ValueError):
            service(self.offer().account, -1)
