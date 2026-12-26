import unittest
from dataclasses import replace
from fractions import Fraction

from lab.bank import BankLedger, BankPolicy, CreditLine, Payment, Refusal
from lab.ledger import Claim
from lab.state import Account, Actor, Amount, Asset, Event, Period, Stamp, Unit

from lab.workout import Claim as WorkoutClaim, ClaimMovement

UNIT = Unit('TEST', 'currency', 1)
OPEN = Stamp(Period(0), 0, 0)


def event(step, actor):
    return Event(f'e{step}', Stamp(Period(0), 1, step), 'bank', actor, 'synthetic')


def fixture(*, fiat=False, seller=0, cash=0, reserve_restricted=0, bank_lender=False,
            borrower_debt_available=None, issue_restricted=0, issue_available=None):
    actors = tuple(Actor(i, kind, Period(0), 'lab') for i, kind in enumerate(
        ('bank', 'bank', 'household', 'household', 'household', 'issuer'), start=1))
    accounts = []
    claims = []
    for key, holder, ticks, kind, restricted in (
        ('r1', 1, 30, 'reserve', reserve_restricted), ('r2', 2, int(bank_lender), 'reserve', 0),
        ('cash', 4, cash, 'cash', 0),
    ):
        accounts.append(Account(key, holder, Amount(ticks, UNIT), restricted, 6 if fiat else None, kind))
        if fiat:
            accounts.append(Account(f'{key}-issue', 6, Amount(ticks, UNIT),
                                    issuer_or_outside=6, instrument='liability',
                                    restricted_ticks=issue_restricted if key == 'r1' else 0,
                                    availability=issue_available if key == 'r1' else None))
            claims.append(Claim(key, key, f'{key}-issue'))
    for key, holder, issuer, kind, ticks in (
        ('old', 1, 5, 'loan', 80), ('new', 1, 3, 'loan', 0),
        ('next', 1, 3, 'loan', 0), ('borrower', 3, 1, 'deposit', 0),
        ('seller', 4, 2, 'deposit', seller), ('saver', 5, 1, 'deposit', 100),
        ('facility', 6 if fiat else (2 if bank_lender else 4), 1, 'loan', 0),
        ('second-facility', 6 if fiat else 4, 1, 'loan', 0),
    ):
        accounts.extend((Account(key, holder, Amount(ticks, UNIT), issuer_or_outside=issuer,
                                 instrument=kind),
                         Account(f'{key}-debt', issuer, Amount(ticks, UNIT),
                                 issuer_or_outside=issuer, instrument='liability',
                                 availability=borrower_debt_available if key == 'borrower' else None)))
        claims.append(Claim(key, key, f'{key}-debt'))
    return BankLedger(actors=actors, accounts=tuple(accounts), claims=tuple(claims),
                      unit=UNIT, as_of=OPEN, central_bank=6 if fiat else None,
                      assets=(Asset('equipment', 1, 'lab', Amount(1, Unit('ITEM', 'goods', 1))),),
                      workout_claim_ids={100: 'old'},
                      policies={1: BankPolicy(Fraction(1, 10), Fraction(1, 5)),
                                2: BankPolicy(Fraction(1, 10), Fraction(1, 5))})


def totals(ledger, bank):
    sheet = ledger.bank_balance(bank)
    return sheet.reserves, sheet.loans, sheet.deposits, sheet.equity


class BankExample(unittest.TestCase):
    def test_paired_limits_bind_reserve_floor_and_spendable_balance(self):
        ledger = fixture(fiat=True, issue_restricted=1)
        before = ledger.journal, ledger.accounts
        with self.assertRaisesRegex(Refusal, 'reserve_floor'):
            ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT), destination='seller')
        self.assertEqual((ledger.journal, ledger.accounts), before)

    def test_partial_wave_obeys_the_larger_restriction(self):
        # Both restrictions describe the same 30 ticks. Only the larger binds.
        for asset, debt, expected in ((0, 1, 29), (3, 1, 27), (1, 3, 27), (30, 30, 0)):
            with self.subTest(asset=asset, debt=debt):
                ledger = fixture(fiat=True, reserve_restricted=asset, issue_restricted=debt)
                order = Payment('withdraw', 5, 'saver', 'cash', Amount(30, UNIT))
                row, = ledger.clear_wave(event(1, 0), (order,)).settlements
                self.assertEqual((row.paid_ticks, row.unpaid_ticks), (expected, 30 - expected))
                self.assertEqual(ledger.account('r1-issue').balance.ticks, 30 - expected)
                self.assertEqual(ledger.stock, 30)

    def test_unreleased_issuer_reserves_cannot_support_new_internal_lending(self):
        ledger = fixture(fiat=True, issue_available=event(2, 1).when)
        with self.assertRaisesRegex(Refusal, 'reserve_floor'):
            ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT))
        ledger.originate(event(2, 1), 'new', 'borrower', Amount(10, UNIT))
        self.assertEqual(totals(ledger, 1), (30, 90, 110, 10))

    def test_origination_transfer_and_floor(self):
        ledger = fixture()
        self.assertEqual(totals(ledger, 1), (30, 80, 100, 10))
        ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT))
        self.assertEqual(totals(ledger, 1), (30, 90, 110, 10))
        ledger.transfer(event(2, 3), Payment('invoice', 3, 'borrower', 'seller', Amount(10, UNIT)))
        self.assertEqual(totals(ledger, 1), (20, 90, 100, 10))
        self.assertEqual(totals(ledger, 2), (10, 0, 10, 0))
        before = ledger.accounts, ledger.journal
        with self.assertRaisesRegex(Refusal, 'reserve_floor'):
            ledger.originate(event(3, 1), 'next', 'borrower', Amount(1, UNIT), destination='seller')
        self.assertEqual((ledger.accounts, ledger.journal), before)
        self.assertEqual(ledger.reconcile()['new'], 10)
        self.assertEqual(ledger.stock, 30)

    def test_internal_repayment_and_unrelated_deposit(self):
        ledger = fixture()
        ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT))
        ledger.repay(event(2, 3), 'new', 'borrower', Amount(10, UNIT))
        self.assertEqual(totals(ledger, 1), (30, 80, 100, 10))
        ledger.charge_off(event(3, 1), 'old', Amount(15, UNIT))
        self.assertEqual(totals(ledger, 1), (30, 65, 100, -5))
        self.assertEqual(ledger.reconcile()['saver'], 100)
        self.assertEqual(ledger.stock, 30)

    def test_netting_clears_orders_that_fail_gross(self):
        orders = (Payment('a', 5, 'saver', 'seller', Amount(35, UNIT)),
                  Payment('b', 4, 'seller', 'saver', Amount(35, UNIT)))
        ledger = fixture(seller=35)
        with self.assertRaisesRegex(Refusal, 'insufficient available funds'):
            ledger.transfer(event(1, 5), orders[0])
        wave = ledger.clear_wave(event(1, 0), orders)
        self.assertEqual(wave, fixture(seller=35).clear_wave(event(1, 0), orders[::-1]))
        self.assertEqual(tuple(row.paid_ticks for row in wave.settlements), (35, 35))
        self.assertEqual(wave.postings, ())
        self.assertEqual(totals(ledger, 1), (30, 80, 100, 10))

    def test_internal_first_and_unpaid_withdrawal_residual(self):
        ledger = fixture(reserve_restricted=10)
        wave = ledger.clear_wave(event(1, 0), (
            Payment('withdraw', 3, 'borrower', 'cash', Amount(30, UNIT), 1),
            Payment('internal', 5, 'saver', 'borrower', Amount(30, UNIT), 2),
        ))
        book, withdrawal = wave.settlements
        self.assertEqual((book.paid_ticks, withdrawal.paid_ticks, withdrawal.unpaid_ticks), (30, 20, 10))
        self.assertEqual(withdrawal.reason, 'insufficient_reserves')
        self.assertEqual(totals(ledger, 1), (10, 80, 80, 10))
        self.assertEqual(ledger.account('borrower').balance.ticks, 10)
        self.assertEqual(ledger.account('cash').balance.ticks, 20)
        self.assertEqual(ledger.stock, 30)

    def test_funded_line_uses_existing_stock_and_checks_unique_lien(self):
        ledger = fixture(cash=5)
        line = CreditLine('facility', 'equipment', Amount(20, UNIT), Fraction(1, 2),
                          Amount(10, UNIT), 'cash')
        with self.assertRaisesRegex(Refusal, 'issuer cannot create'):
            ledger.open_line(event(1, 4), replace(line, funding=None))
        ledger.open_line(event(1, 4), line)
        with self.assertRaisesRegex(Refusal, 'already pledged'):
            ledger.open_line(event(2, 4), replace(line, claim_id='second-facility'))
        with self.assertRaisesRegex(Refusal, 'insufficient available funds'):
            ledger.draw_line(event(2, 1), 'facility', Amount(6, UNIT))
        ledger.draw_line(event(2, 1), 'facility', Amount(5, UNIT))
        self.assertEqual((ledger.stock, ledger.account('cash').balance.ticks), (35, 0))
        self.assertEqual(ledger.bank_balance(1).other_liabilities, 5)
        ledger.repay_line(event(3, 1), 'facility', Amount(5, UNIT), interest=Amount(1, UNIT))
        self.assertEqual((ledger.stock, ledger.account('cash').balance.ticks), (35, 6))
        self.assertEqual(totals(ledger, 1), (29, 80, 100, 9))
        ledger.close_line(event(4, 1), 'facility')
        self.assertIsNone(ledger.lien('equipment'))

    def test_issuer_retires_advance_and_records_coupon_income(self):
        ledger = fixture(fiat=True)
        line = CreditLine('facility', 'equipment', Amount(20, UNIT), Fraction(1, 3), Amount(13, UNIT))
        with self.assertRaisesRegex(Refusal, 'after haircut'):
            ledger.open_line(event(1, 6), replace(line, limit=Amount(14, UNIT)))
        start = ledger.balance_sheet(6)
        ledger.open_line(event(1, 6), line)
        issued = ledger.draw_line(event(2, 1), 'facility', Amount(13, UNIT))
        self.assertEqual(issued.stock_change, 13)
        self.assertEqual((ledger.stock, ledger.reconcile()['r1'], ledger.reconcile()['facility']), (43, 43, 13))
        issued_sheet = ledger.balance_sheet(6)
        self.assertEqual((issued_sheet.assets - start.assets, issued_sheet.liabilities - start.liabilities,
                          issued_sheet.equity - start.equity), (13, 13, 0))
        repaid = ledger.repay_line(event(3, 1), 'facility', Amount(13, UNIT), interest=Amount(2, UNIT))
        self.assertEqual(repaid.stock_change, -15)
        self.assertEqual((ledger.stock, ledger.reconcile()['facility'], ledger.balance_sheet(6).equity),
                         (28, 0, start.equity + 2))
        ledger.close_line(event(4, 6), 'facility')
        self.assertIsNone(ledger.lien('equipment'))

    def test_workout_recovery_uses_clearing_authority_and_allowance(self):
        ledger = fixture(cash=65)
        ledger.set_allowance(event(1, 1), 'old', Amount(10, UNIT))
        movement = ClaimMovement(WorkoutClaim(100, 1, 80, 10), WorkoutClaim(100, 1, 0), 65, 15, 10, 0)
        with self.assertRaisesRegex(Refusal, 'source not authorized'):
            ledger.apply_workout(event(2, 0), 'old', movement, source='cash')
        cash_authority = replace(event(2, 0), subject_id='cash')
        with self.assertRaisesRegex(Refusal, 'authority mismatch'):
            ledger.apply_workout(replace(cash_authority, actor_id=1), 'old', movement, source='cash')
        ledger.apply_workout(cash_authority, 'old', movement, source='cash')
        self.assertEqual(totals(ledger, 1), (95, 0, 100, -5))
        self.assertEqual((ledger.bank_balance(1).allowance, ledger.reconcile()['saver']), (0, 100))
        with self.assertRaisesRegex(Refusal, 'does not reconcile'):
            ledger.apply_workout(replace(event(3, 0), subject_id='cash'), 'old', movement, source='cash')
        self.assertEqual(ledger.stock, 95)

    def test_unopened_loan_cannot_receive_interest(self):
        ledger = fixture()
        ledger.transfer(event(1, 5), Payment('gift', 5, 'saver', 'borrower', Amount(5, UNIT)))
        with self.assertRaisesRegex(Refusal, 'invalid repayment amount'):
            ledger.repay(event(2, 3), 'new', 'borrower', Amount(0, UNIT), interest=Amount(5, UNIT))
        self.assertEqual(ledger.balance_sheet(3).assets, 5)
        self.assertEqual(totals(ledger, 1), (30, 80, 100, 10))

    def test_every_posting_balances_for_each_actor_and_replays(self):
        ledger = fixture(fiat=True)
        ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT), destination='seller')
        ledger.transfer(event(2, 4), Payment('return', 4, 'seller', 'borrower', Amount(10, UNIT)))
        ledger.repay(event(3, 3), 'new', 'borrower', Amount(9, UNIT), interest=Amount(1, UNIT))
        self.assertEqual(totals(ledger, 1), (30, 81, 100, 11))
        replay = {account.account_id: 0 for account in ledger.accounts}
        for entry in ledger.journal:
            debits = {}
            for posting in entry.postings:
                account = ledger.account(posting.account_id)
                delta = posting.debit_ticks - posting.credit_ticks
                debits[account.holder] = debits.get(account.holder, 0) + delta
                natural = -1 if account.instrument in {'equity', 'liability', 'allowance'} else 1
                replay[account.account_id] += delta * natural
            self.assertTrue(all(amount == 0 for amount in debits.values()))
        self.assertEqual(replay, {a.account_id: a.balance.ticks for a in ledger.accounts})

    def test_empty_chart_and_wave(self):
        ledger = BankLedger(actors=(), accounts=(), claims=(), unit=UNIT, as_of=OPEN, policies={})
        self.assertEqual(ledger.clear_wave(event(1, 0), ()).postings, ())
        self.assertEqual((ledger.stock, ledger.reconcile()), (0, {}))

    def test_funded_bank_lender_cannot_draw_below_its_floor(self):
        ledger = fixture(seller=1, bank_lender=True)
        line = CreditLine('facility', 'equipment', Amount(2, UNIT), Fraction(1, 2), Amount(1, UNIT), 'r2')
        ledger.open_line(event(1, 2), line)
        before = ledger.accounts, ledger.journal
        with self.assertRaisesRegex(Refusal, 'reserve_floor'):
            ledger.draw_line(event(2, 1), 'facility', Amount(1, UNIT))
        self.assertEqual((ledger.accounts, ledger.journal), before)

    def test_atomic_external_loan_requires_open_borrower_deposit_pair(self):
        ledger = fixture(borrower_debt_available=Stamp(Period(1), 0, 0))
        with self.assertRaisesRegex(Refusal, 'paired liability unavailable'):
            ledger.originate(event(1, 1), 'new', 'borrower', Amount(10, UNIT), destination='seller')
        self.assertEqual(totals(ledger, 1), (30, 80, 100, 10))
