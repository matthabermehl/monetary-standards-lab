import unittest
from dataclasses import replace
from fractions import Fraction

from lab.bank import BankLedger, BankPolicy, CreditLine, Payment, Refusal
from lab.ledger import Claim
from lab.policy import BondBid, FiscalBook, FiscalRule, IssuerBook, PublicBill, RateRule, Release, WageTax
from lab.state import Account, Actor, Amount, Asset, Event, Period, Stamp, Unit


def stamp(quarter, step=0):
    return Stamp(Period(quarter), 1, step)


class RateExample(unittest.TestCase):
    def test_steady_first_move_and_unpublished_revision(self):
        rule = RateRule()
        previous = Fraction(3, 100)
        steady = (
            Release('inflation', Period(0), stamp(1), Fraction(2, 100)),
            Release('output_gap', Period(0), stamp(1), Fraction(0)),
        )
        self.assertEqual(rule.decide(stamp(1, 1), previous, steady).annual_rate, previous)

        surprise = Release('inflation', Period(0), stamp(1, 2), Fraction(3, 100))
        later = (
            Release('inflation', Period(0), stamp(1, 4), Fraction(9, 100)),
            Release('inflation', Period(1), stamp(1, 2), Fraction(10, 100)),
        )
        decision = rule.decide(stamp(1, 3), previous, steady + (surprise,) + later)
        self.assertEqual(decision.annual_rate, Fraction(27, 800))
        self.assertEqual(decision.target, Fraction(9, 200))
        self.assertEqual(decision.inflation, surprise)
        self.assertEqual(decision, rule.decide(stamp(1, 3), previous, steady + (surprise,)))


UNIT = Unit('TEST', 'currency', 1)
ANNUAL_TEN_QUARTER = Fraction(11, 10)**4 - 1


def amount(ticks):
    return Amount(ticks, UNIT)


def event(quarter, sequence, actor=0):
    return Event(f'policy-{quarter}-{sequence}', stamp(quarter, sequence), 'policy', actor, 'synthetic')


def fixture(*, fiat=True, reserve=100, funding=20, treasury=5, reserve_funding=True,
            restricted_debt=None):
    actors = tuple(
        Actor(actor, kind, Period(0), 'lab')
        for actor, kind in enumerate(('bank', 'bank', 'treasury', 'issuer', 'household', 'household'),
                                     start=1)
    )
    claims, accounts = [], []
    for key, holder, ticks, kind, issuer in (
        ('r1', 1, reserve, 'reserve', 4 if fiat else None),
        ('r2', 2, 60, 'reserve', 4 if fiat else None),
        ('treasury', 3, treasury, 'cash', 4 if fiat else None),
        ('issuer-deposit', 4, funding, 'deposit', 2),
        ('saver', 5, 10, 'cash', 4 if fiat else None),
        ('other', 6, 30, 'deposit', 2),
        ('advance-loan', 4, 0, 'loan', 1),
        ('second-loan', 4, 0, 'loan', 1),
    ):
        accounts.append(Account(key, holder, amount(ticks), instrument=kind, issuer_or_outside=issuer))
        if issuer is not None:
            claim_id = {'advance-loan': 'a1', 'second-loan': 'a2'}.get(key, key)
            accounts.append(Account(f'{key}-debt', issuer, amount(ticks), instrument='liability',
                                    issuer_or_outside=issuer,
                                    restricted_ticks=int(f'{key}-debt' == restricted_debt)))
            claims.append(Claim(claim_id, key, f'{key}-debt'))
    if not fiat:
        accounts.append(Account('issuer-cash', 4, amount(funding)))
    ledger = BankLedger(actors=actors, accounts=tuple(accounts), claims=tuple(claims), unit=UNIT,
                        as_of=Stamp(Period(0), 0, 0), central_bank=4 if fiat else None,
                        policies={1: BankPolicy(), 2: BankPolicy()},
                        assets=(Asset('equipment', 1, 'lab', Amount(1, Unit('TOOL', 'goods', 1))),))
    fiscal = FiscalBook(ledger, treasury=3, cash='treasury')
    source = 'issuer-deposit' if fiat else 'issuer-cash'
    issuer = IssuerBook(ledger, issuer=4, remittance_source=source,
                        reserve_funding={'r1': source} if reserve_funding else {})
    return ledger, fiscal, issuer


def signals():
    return (
        Release('inflation', Period(0), stamp(1), Fraction(2, 100)),
        Release('output_gap', Period(0), stamp(1), Fraction(0)),
    )


def line(*, limit=100, claim_id='a1', funding=None):
    return CreditLine(claim_id, 'equipment', amount(200), Fraction(1, 2), amount(limit), funding)


class FiscalExample(unittest.TestCase):
    def test_auction_skips_restricted_issuer_cash_for_next_bid(self):
        ledger, fiscal, _ = fixture(treasury=0, restricted_debt="saver-debt")
        bids = (BondBid("a", 5, "saver", amount(10), Fraction(0)),
                BondBid("b", 6, "other", amount(10), Fraction(0)))
        result = fiscal.auction(event(1, 1), amount(10), Period(2), bids, max_coupon=Fraction(0))
        self.assertEqual([(flow.reference, flow.paid_ticks) for flow in result.allocations],
                         [("a", 9), ("b", 1)])
        self.assertEqual((result.unfunded_ticks, fiscal.reconcile().bond_principal_ticks), (0, 10))
        self.assertEqual(ledger.account("saver").balance.ticks, 1)

    def test_funded_auction_shared_wallet_failed_auction_and_maturity(self):
        ledger, fiscal, _ = fixture(treasury=0)
        bids = (
            BondBid('a', 5, 'saver', amount(20), ANNUAL_TEN_QUARTER),
            BondBid('b', 5, 'saver', amount(20), ANNUAL_TEN_QUARTER),
            BondBid('c', 6, 'other', amount(10), ANNUAL_TEN_QUARTER),
        )
        auction = fiscal.auction(event(1, 1), amount(25), Period(2), bids[::-1], max_coupon=ANNUAL_TEN_QUARTER)
        self.assertEqual(auction.unfunded_ticks, 5)
        self.assertEqual([(flow.reference, flow.paid_ticks) for flow in auction.allocations],
                         [('a', 10), ('b', 0), ('c', 10)])
        failed = fiscal.auction(event(1, 2), amount(20), Period(2), (bids[0],), max_coupon=ANNUAL_TEN_QUARTER)
        self.assertEqual((failed.unfunded_ticks, failed.bonds), (20, ()))
        self.assertEqual((fiscal.reconcile().closing_cash_ticks, fiscal.reconcile().bond_principal_ticks), (20, 20))
        bill = PublicBill('unemployment', 'benefit', 'other', Period(2), amount(3))
        service = fiscal.service(event(2, 1), (bill,))
        self.assertEqual([flow.paid_ticks for flow in service.flows], [1, 1, 10, 8, 0])
        self.assertEqual(ledger.account('treasury').balance.ticks, 0)
        self.assertEqual(ledger.account('saver').balance.ticks, 11)
        check = fiscal.reconcile()
        self.assertEqual((check.bond_principal_ticks, check.public_arrears_ticks,
                          check.principal_in_arrears_ticks), (2, 5, 2))
        self.assertEqual(dict(check.expenditures), {'benefit': 0, 'interest': 2, 'principal': 18})
        self.assertEqual(ledger.journal[-1].event, service.event)

    def test_alternative_priority_and_cure(self):
        outcomes = []
        for priority in (('interest', 'principal', 'benefit', 'purchases', 'rescue'),
                         ('interest', 'principal', 'purchases', 'benefit', 'rescue')):
            ledger, _, _ = fixture(treasury=3)
            fiscal = FiscalBook(ledger, treasury=3, cash='treasury', priority=priority)
            bills = (
                PublicBill('benefit-a', 'benefit', 'other', Period(1), amount(4)),
                PublicBill('supply-a', 'purchases', 'saver', Period(1), amount(4)),
            )
            first = fiscal.service(event(1, 1), bills[::-1])
            outcomes.append(next(flow.reference for flow in first.flows if flow.paid_ticks))
            self.assertEqual(fiscal.reconcile().public_arrears_ticks, 5)
            fiscal.receive_transfer(event(2, 1), 'other', amount(5))
            fiscal.service(event(2, 2))
            self.assertEqual(fiscal.reconcile().public_arrears_ticks, 0)
        self.assertEqual(outcomes, ['benefit-a', 'supply-a'])

    def test_reconcile_detects_offsetting_unrecorded_cash_transfers(self):
        ledger, fiscal, _ = fixture()
        ledger.transfer(event(1, 1, 5), Payment('take-in', 5, 'saver', 'treasury', amount(1)))
        ledger.transfer(event(1, 2, 3), Payment('send-back', 3, 'treasury', 'saver', amount(1)))
        self.assertEqual(ledger.account('treasury').balance.ticks, 5)
        with self.assertRaisesRegex(Refusal, 'cash postings do not reconcile'):
            fiscal.reconcile()

    def test_tax_lag_collection_and_explicit_invalid_intents(self):
        ledger, fiscal, _ = fixture(treasury=0)
        rule = FiscalRule(Fraction(1, 2), Fraction(1, 2), Fraction(1, 2), Fraction(2, 5))
        debt = (
            Release('debt_gdp', Period(0), stamp(1), Fraction(3, 5)),
            Release('debt_gdp', Period(0), stamp(1, 2), Fraction(1)),
        )
        row = fiscal.collect_taxes(event(1, 1), (WageTax('w', 'saver', amount(20)),), rule, debt)
        self.assertEqual((row.flows[0].requested_ticks, row.flows[0].paid_ticks), (12, 10))
        self.assertEqual(rule.benefit_ticks(8), 4)
        self.assertEqual(fiscal.reconcile().tax_arrears_ticks, 2)
        ledger.transfer(event(1, 2, 6), Payment('gift', 6, 'other', 'saver', amount(2)))
        fiscal.collect_taxes(event(1, 3), (), rule)
        self.assertEqual((fiscal.reconcile().tax_arrears_ticks, fiscal.reconcile().closing_cash_ticks), (0, 12))
        snapshot = ledger.journal, fiscal.journal
        bids = (BondBid('valid', 6, 'other', amount(1), Fraction(0)),
                BondBid(2, 6, 'other', amount(1), Fraction(1)))
        with self.assertRaisesRegex(Refusal, 'invalid bid'):
            fiscal.auction(event(1, 4), amount(1), Period(2), bids, max_coupon=Fraction(0))
        bank_bid = BondBid('bank', 1, 'r1', amount(1), Fraction(0))
        with self.assertRaisesRegex(Refusal, 'nonbank'):
            fiscal.auction(event(1, 4), amount(1), Period(2), (bank_bid,), max_coupon=Fraction(0))
        with self.assertRaisesRegex(Refusal, 'counterparty'):
            fiscal.receive_transfer(event(1, 4), 'issuer-deposit', amount(1))
        with self.assertRaisesRegex(Refusal, 'duplicate'):
            fiscal.collect_taxes(event(1, 5), (WageTax('w', 'saver', amount(1)),), rule, debt)
        self.assertEqual((ledger.journal, fiscal.journal), snapshot)


class IssuerExample(unittest.TestCase):
    def test_maturing_advance_keeps_the_issuer_hold_and_unpaid_principal(self):
        ledger, _, issuer = fixture(reserve=1, reserve_funding=False, restricted_debt="r1-debt")
        issuer.open_quarter(event(1, 1), RateRule(), signals())
        issuer.open_advance(event(1, 2, 4), line(), Period(2), spread=Fraction(0))
        issuer.draw_advance(event(1, 3, 1), "a1", amount(100))
        issuer.pay_reserve_interest(event(1, 4))
        issuer.open_quarter(event(2, 1), RateRule(), signals())
        paid = issuer.service_advance(event(2, 2, 1), "a1")
        self.assertEqual((paid.coupon_ticks, paid.principal_ticks), (1, 99))
        self.assertEqual(ledger.reconcile()["a1"], 1)
        self.assertEqual(ledger.account("r1").balance.ticks, 1)
        self.assertEqual(ledger.lien("equipment"), "a1")

    def test_real_e03_draw_repayment_reserve_interest_and_remittance(self):
        ledger, fiscal, issuer = fixture()
        starting_stock = ledger.stock
        issuer.open_quarter(event(1, 1), RateRule(), signals())
        spread = ANNUAL_TEN_QUARTER - Fraction(3, 100)
        with self.assertRaisesRegex(Refusal, 'after haircut'):
            issuer.open_advance(event(1, 2, 4), line(limit=101), Period(2), spread=spread)
        issuer.open_advance(event(1, 2, 4), line(), Period(2), spread=spread)
        with self.assertRaisesRegex(Refusal, 'already pledged'):
            issuer.open_advance(event(1, 3, 4), line(claim_id='a2'), Period(2), spread=spread)
        issuer.draw_advance(event(1, 3, 1), 'a1', amount(100))
        self.assertEqual((ledger.stock - starting_stock, ledger.reconcile()['a1'], ledger.lien('equipment')),
                         (100, 100, 'a1'))
        self.assertEqual(issuer.pay_reserve_interest(event(1, 4)).reserve_expense_ticks, 0)
        issuer.open_quarter(event(2, 1), RateRule(), signals())
        equity_before = ledger.bank_balance(1).equity
        interest = issuer.pay_reserve_interest(event(2, 2))
        self.assertEqual((interest.reserve_expense_ticks, interest.flows[0].paid_ticks, ledger.stock),
                         (2, 2, starting_stock + 100))
        self.assertEqual(ledger.bank_balance(1).equity - equity_before, 2)
        paid = issuer.service_advance(event(2, 3, 1), 'a1')
        self.assertEqual((paid.principal_ticks, paid.coupon_ticks, paid.stock_change), (100, 10, -110))
        issuer.close_advance(event(2, 4, 4), 'a1')
        self.assertIsNone(ledger.lien('equipment'))
        flow = issuer.remit(event(2, 5), fiscal, amount(12))
        self.assertEqual((flow.paid_ticks, flow.reason), (8, 'retained_income_limit'))
        self.assertEqual(issuer.remit(event(2, 6), fiscal, amount(1)).paid_ticks, 0)
        self.assertEqual(ledger.stock, starting_stock - 10)
        self.assertEqual((fiscal.reconcile().closing_cash_ticks, issuer.reconcile().retained_income_ticks), (13, 0))
        public = issuer.public_position(fiscal)
        self.assertEqual((public.internal_cash_eliminated_ticks, public.consolidated_assets_ticks,
                          public.consolidated_liabilities_ticks, public.consolidated_net_ticks), (13, 10, 152, -142))

    def test_rounding_partial_payoff_and_allowance_release(self):
        ledger, _, issuer = fixture(reserve=0, reserve_funding=False)
        issuer.open_quarter(event(1, 1), RateRule(), signals())
        issuer.open_advance(event(1, 2, 4), line(), Period(3), spread=Fraction(0))
        issuer.draw_advance(event(1, 3, 1), 'a1', amount(100))
        issuer.set_advance_allowance(event(1, 4, 4), 'a1', amount(5))
        self.assertEqual((issuer.reconcile().losses_ticks, ledger.reconcile()['a1']), (5, 100))
        partial = issuer.service_advance(event(2, 1, 1), 'a1', amount(100))
        self.assertEqual((partial.principal_ticks, partial.coupon_ticks, partial.loss_ticks), (99, 0, -4))
        self.assertEqual(ledger.lien('equipment'), 'a1')
        with self.assertRaisesRegex(Refusal, 'unresolved coupon'):
            issuer.close_advance(event(2, 2, 4), 'a1')
        ledger.transfer(event(2, 2, 5), Payment('funding', 5, 'saver', 'r1', amount(1)))
        final = issuer.service_advance(event(2, 3, 1), 'a1', amount(1))
        self.assertEqual((final.principal_ticks, final.coupon_ticks, final.loss_ticks), (1, 1, -1))
        issuer.close_advance(event(2, 4, 4), 'a1')
        self.assertEqual((issuer.reconcile().losses_ticks, ledger.reconcile()['a1'], ledger.lien('equipment')),
                         (0, 0, None))

    def test_no_funding_no_reserve_payout_and_no_unbacked_fixed_stock_draw(self):
        ledger, fiscal, issuer = fixture(reserve=1000, funding=0)
        with self.assertRaisesRegex(Refusal, 'no published lagged'):
            issuer.open_quarter(event(1, 1), RateRule(),
                                tuple(replace(signal, published=stamp(1, 2)) for signal in signals()))
        issuer.open_quarter(event(1, 1), RateRule(), signals())
        paid = issuer.pay_reserve_interest(event(1, 2))
        self.assertEqual((paid.reserve_expense_ticks, paid.flows[0].paid_ticks), (7, 0))
        self.assertEqual(issuer.pay_reserve_interest(event(1, 3)).reserve_expense_ticks, 0)
        self.assertEqual(issuer.reconcile().reserve_arrears_ticks, 7)
        self.assertEqual(issuer.remit(event(1, 4), fiscal, amount(5)).paid_ticks, 0)
        with self.assertRaisesRegex(Refusal, 'differs from E03'):
            IssuerBook(ledger, issuer=3, remittance_source='treasury', reserve_funding={})
        other, _, fixed = fixture(fiat=False)
        initial = other.stock
        fixed.open_quarter(event(1, 1), RateRule(), signals())
        with self.assertRaisesRegex(Refusal, 'cannot create reserves'):
            fixed.open_advance(event(1, 2, 4), line(), Period(2), spread=Fraction(0))
        fixed.open_advance(event(1, 2, 4), line(funding='issuer-cash'), Period(2), spread=Fraction(0))
        fixed.draw_advance(event(1, 3, 1), 'a1', amount(20))
        self.assertEqual((other.stock, other.reconcile()['a1']), (initial, 20))


if __name__ == '__main__':
    unittest.main()
