"""Exact, executable cases for dated trade credit and secured facilities."""

from dataclasses import replace
from unittest import TestCase

from studies.fit.firms.bank import Book
from studies.fit.renewal import model, underwriting
from studies.fit.renewal.test_model import configuration
from . import finance


class ThreeFirms(Book):
    SIZE = 3


SHIPMENTS = ((2, 8, 4), (4, 1, 0), (0, 0, 0))
GROSS = ((0, 80, 40), (40, 0, 0), (0, 0, 0))


class TradeCredit(TestCase):
    def test_opening_reverses_only_unpaid_dispatch_cash(self):
        original = ThreeFirms((15, 60, 1), 12, 12, (80, 30, 0), 30)
        opened, claims = finance.opening(original, SHIPMENTS, 10)
        self.assertEqual(claims, ((0, 20, 1), (10, 0, 0), (0, 0, 0)))
        self.assertEqual(opened.cash, (26, 50, 0))
        self.assertEqual(opened.deposits, original.deposits)
        self.assertEqual(opened.equity, original.equity)
        self.assertEqual(replace(opened, cash=original.cash), original)

    def test_opening_reversal_preserves_seller_service_without_guaranteeing_it(self):
        # At an effective annual rate of 0.4641, service on 100 is 10 interest
        # ticks plus 1 principal. Firm 1 can defer only 2, and firm 2 was
        # already short of bank service at the opening.
        original = ThreeFirms((15, 13, 10), 12, 12, (0, 100, 100), 50)
        opened, claims = finance.opening(original, SHIPMENTS, 10, rate=.4641)
        self.assertEqual(claims, ((0, 2, 0), (10, 0, 0), (0, 0, 0)))
        self.assertEqual(opened.cash, (7, 21, 10))
        # No offset from the second trading relationship is needed to protect
        # firm 1's service, and the original shortfall in firm 2 remains.
        self.assertEqual(opened.cash[1] - sum(claims[1]), 11)
        self.assertEqual(opened.fund("F", (0,) * 3, (0,) * 3, .4641, 0.).defaults,
                         (False, False, True))

    def test_collections_pay_after_bank_service_and_do_not_reuse_incoming_cash(self):
        opened = ThreeFirms((5, 20, 0), 12, 12, (100, 50, 0), 40)
        claims = ((0, 6, 6), (10, 0, 0), (0, 0, 0))
        settled = finance.collect(opened, claims, 0., 0.)
        self.assertEqual(settled.paid, ((0, 2, 2), (10, 0, 0), (0, 0, 0)))
        self.assertEqual(settled.losses, ((0, 4, 4), (0, 0, 0), (0, 0, 0)))
        self.assertEqual(settled.book.cash, (11, 12, 2))
        finance.validate_collections(opened, claims, settled)
        with self.assertRaises(ArithmeticError):
            finance.validate_collections(opened, claims, replace(settled, losses=claims))
        with self.assertRaises(ArithmeticError):
            finance.validate_collections(opened, claims, replace(settled, book=opened))

    def test_defer_at_dispatch_books_one_paired_claim_and_keeps_gross_shipment(self):
        cash, claims = finance.defer(GROSS, (50, 90, 55))
        self.assertEqual(claims, ((0, 20, 10), (10, 0, 0), (0, 0, 0)))
        self.assertEqual(cash, (70, 80, 45))
        self.assertEqual(finance.cash_payments(GROSS, claims), ((0, 60, 30), (30, 0, 0), (0, 0, 0)))
        finance.validate_deferral(GROSS, claims)
        with self.assertRaises(ArithmeticError):
            finance.validate_deferral(GROSS, ((0, 21, 10), *claims[1:]))
        with self.assertRaises(ValueError):
            finance.defer(GROSS, (0, 90, 55))

    def test_self_invoices_and_negative_or_fractional_claims_are_invalid(self):
        opened = ThreeFirms((0, 0, 0), 1, 1, (0, 0, 0), 3)
        for claims in (((1, 0, 0), (0, 0, 0), (0, 0, 0)),
                       ((0, -1, 0), (0, 0, 0), (0, 0, 0)),
                       ((0, 1.5, 0), (0, 0, 0), (0, 0, 0))):
            with self.assertRaises(ValueError):
                finance.collect(opened, claims, 0., 0.)

    def test_terminal_loss_has_no_automatic_following_period_claim(self):
        opened = ThreeFirms((0, 5, 0), 1, 1, (0, 0, 0), 10)
        claims = ((0, 8, 0), (0, 0, 0), (0, 0, 0))
        settled = finance.collect(opened, claims, 0., 0.)
        self.assertEqual(settled.losses, claims)
        self.assertEqual(settled.book, opened)
        _, next_claims = finance.defer(((0, 0, 0),) * 3, opened.cash)
        self.assertEqual(next_claims, ((0, 0, 0),) * 3)
        self.assertEqual(finance.collect(opened, next_claims, 0., 0.).losses, next_claims)


class OperatingFacility(TestCase):
    def test_commitment_counts_dispatch_cash_once_and_never_counts_self_supply(self):
        claims = ((0, 20, 10), (10, 0, 0), (0, 0, 0))
        facility = finance.facility((10, 5, 0), SHIPMENTS, 10, claims)
        self.assertEqual(facility.trade_cash, ((0, 60, 30), (30, 0, 0), (0, 0, 0)))
        self.assertEqual(facility.final_cash, (100, 50, 0))
        self.assertEqual(facility.limit, (7, 15, 7))

    def test_reuses_bank_and_fixed_stock_label_without_automatic_credit(self):
        p, _, policy, signals = configuration(1)
        old, prior = model.opening(p, policy)
        approved = (0,) * len(prior.sales)
        commitments = finance.facility(prior.final, prior.shipments, old.quote)
        args = p, policy, old, prior, prior.sales, old.quote, old.wage, signals[0], approved, .03
        base = underwriting.underwrite("F", *args)
        self.assertEqual(finance.underwrite("F", *args), base)
        continued = finance.underwrite("F", *args, facility=commitments)
        self.assertGreater(continued[1][2], base[1][2])
        self.assertLessEqual(continued[1][2] - base[1][2], commitments.limit[2])
        small = replace(commitments, final_cash=(0,) * len(commitments.limit),
                        trade_cash=tuple(tuple(ticks // 1000 for ticks in row)
                                         for row in commitments.trade_cash))
        self.assertTrue(any(finance._facility_capacity(small, prior.active)[0]))
        self.assertEqual(finance.underwrite("F", *args, facility=small), base)
        # Firm 2 has no commitment if all its past customers fail. Historical
        # cash evidence disappears before the current draw estimate.
        survives = tuple(not row[2] for row in commitments.trade_cash)
        limits, receipts = finance._facility_capacity(commitments, survives)
        self.assertEqual(limits[2], 0)
        self.assertEqual(receipts[2], commitments.final_cash[2] // 2)
        fixed = finance.underwrite("B", *args, facility=commitments)
        self.assertEqual(finance.underwrite("K", *args, facility=commitments), fixed)
        for regime in ("F", "B", "K"):
            with_line = finance.underwrite(regime, *args, facility=commitments)
            funding, draws, _, _, metrics = with_line
            self.assertEqual(funding.book.loan, old.book.loan + funding.draw - sum(funding.losses))
            self.assertEqual(funding.book.equity, old.book.equity + funding.retained - sum(funding.losses))
            self.assertLessEqual(sum(draws), sum(metrics.requested_line))
            self.assertTrue(any(metrics.requested_line))
            self.assertTrue(all(actual <= wanted - cut for actual, wanted, cut
                                in zip(draws, metrics.requested_line, metrics.underwriting_cut)))
