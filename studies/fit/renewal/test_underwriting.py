from types import SimpleNamespace
from unittest import TestCase

from studies.fit.adaptive.conditions import Balance, Signal
from studies.fit.firms.bank import Book
from studies.fit.growing.model import coupon_ticks
from studies.fit.renewal.underwriting import provisional, underwrite


class TwoFirms(Book):
    SIZE = 2


def fixture(final=(100, 0), cash=(0, 10_000), debt=(0, 0), reserves=12_000,
            matrix=((0, 1), (1, 0)), funds=None, advances=0):
    book = TwoFirms(cash, 0, 0, debt, reserves, advances)
    old = SimpleNamespace(book=book, annual_rate=.04)
    prior = SimpleNamespace(sales=final, final=final, shipments=((0, 0), (0, 0)),
                            capital=(10_000, 10_000), inventory=(10_000, 10_000),
                            spread=.015, investment=(0, 0), active=(True, True))
    ratio = funds or Balance(.1, .0001, .06, 4.)
    policy = SimpleNamespace(matrix=matrix, funds=(ratio,), heterogeneous=False, measured=True)
    return SimpleNamespace(retain=False), policy, old, prior


def settle(arm, approved, *args, planned=(0, 0), rate=.1, **kw):
    p, policy, old, prior = fixture(*args, **kw)
    quote = provisional(arm, p, policy, old, prior, 10, Signal(), rate)
    result = underwrite(arm, p, policy, old, prior, planned, 10, 1., Signal(),
                        approved, rate, quote=quote)
    return old, quote, result


class Underwriting(TestCase):
    def test_current_invoice_after_zero_last_bill_and_fixed_base_label(self):
        variants = []
        for arm in ("F", "B", "K"):
            old, quote, result = settle(arm, (50, 40))
            funding, bridge, cuts, buffers, metrics = result
            self.assertEqual(quote.funding.book, old.book)
            self.assertEqual(metrics.invoices, (500, 400))
            self.assertEqual(metrics.expected_receipts[0], 700)
            self.assertEqual(bridge, (500, 0))
            self.assertEqual(funding.book.cash, (500, 10_000))
            self.assertEqual(funding.book.debt, bridge)
            self.assertEqual(funding.draw, 500)
            self.assertEqual(funding.book.equity, old.book.equity)
            self.assertGreaterEqual(buffers[0], metrics.next_service[0])
            variants.append(result)
        self.assertEqual(variants[1], variants[2])

    def test_extreme_approved_order_gets_only_serviceable_partial_line(self):
        _, quote, (funding, bridge, _, _, metrics) = settle("F", (10**12, 40), final=(40, 0))
        self.assertEqual(metrics.expected_receipts[0], 400)
        self.assertEqual(metrics.invoices[0], 10**13)
        self.assertEqual(metrics.requested_line[0], 10**13)
        self.assertGreater(metrics.underwriting_cut[0], 0)
        self.assertGreater(bridge[0], 0)
        self.assertEqual(funding.book.debt[0], bridge[0])
        cost = lambda loan: loan + (loan + 99) // 100 + coupon_ticks(loan, .1, quote.spread)
        self.assertLessEqual(cost(bridge[0]), 400)
        self.assertGreater(cost(bridge[0] + 1), 400)

    def test_self_supply_and_unfunded_orders_do_not_count_as_cash(self):
        _, _, (funding, bridge, _, _, metrics) = settle(
            "K", (300, 400), final=(0, 0), cash=(0, 0), matrix=((1, 0), (1, 0)),
        )
        self.assertEqual(metrics.invoices, (0, 4_000))
        self.assertEqual(metrics.expected_receipts, (0, 0))
        self.assertEqual(metrics.requested_line, (0, 4_000))
        self.assertEqual(bridge, (0, 0))
        self.assertEqual(funding.draw, 0)

    def test_still_defaults_and_services_at_old_terms(self):
        _, quote, (funding, bridge, _, _, metrics) = settle(
            "F", (0, 99), final=(0, 500), cash=(100, 0), debt=(20, 100), rate=.7,
        )
        self.assertEqual(funding.defaults, (False, True))
        self.assertEqual(funding.losses, (0, 100))
        self.assertEqual(funding.due, tuple(coupon_ticks(x, .04, .015) for x in (20, 100)))
        self.assertEqual(quote.funding.defaults, funding.defaults)
        self.assertEqual(bridge[1], 0)
        self.assertEqual(metrics.expected_receipts[1], 0)

    def test_bank_rations_the_approved_line_in_fixed_stock(self):
        options = dict(cash=(0, 8_000), debt=(0, 10_000), reserves=1_000)
        _, _, (fiat, fiat_bridge, _, _, _) = settle("F", (50, 40), **options)
        old, _, (fixed, fixed_bridge, _, _, metrics) = settle("B", (50, 40), **options)
        self.assertEqual(metrics.requested_line[0], 500)
        self.assertEqual(metrics.underwriting_cut[0], 0)
        self.assertEqual(fiat_bridge[0], 500)
        self.assertEqual(fixed_bridge[0], 100)
        self.assertEqual(fixed.bank_shortfall[0], 400)
        self.assertEqual(fixed.book.deposits, 8 * old.book.reserves)
        self.assertEqual(fiat.book.reserves - fiat.book.advance, old.book.reserves)
        self.assertEqual(fiat.book.equity, old.book.equity + fiat.retained)
        self.assertEqual(fixed.book.equity, old.book.equity + fixed.retained)

    def test_term_coverage_cut_and_no_financing_against_a_free_internal_order(self):
        # 1,000 revenue ticks at 6% margin and twofold coupon coverage.
        old, quote, (funding, bridge, cuts, _, metrics) = settle(
            "B", (10**9, 0), matrix=((1, 0), (1, 0)), funds=Balance(.1, 9., .06, 4.),
        )
        limit = int(60 / (2 * ((1 + .04 + .015) ** .25 - 1)))
        self.assertEqual(quote.term[0], limit)
        self.assertEqual(cuts[0], 9_000 - limit)
        self.assertEqual(metrics.invoices[0], 0)
        self.assertEqual(bridge[0], 0)
        self.assertEqual(funding.book.debt[0] - old.book.debt[0], limit)
        self.assertEqual(metrics.expected_receipts[0], 0)

    def test_lagged_investment_does_not_determine_current_invoice(self):
        p, policy, old, prior = fixture()
        inputs = ("F", p, policy, old)
        terms = ((0, 0), 10, 1., Signal(), (50, 40), .1)
        before = underwrite(*inputs, prior, *terms)
        changed = SimpleNamespace(**(vars(prior) | {"investment": (10**12, 10**12)}))
        self.assertEqual(underwrite(*inputs, changed, *terms), before)
