import unittest
from dataclasses import replace
from fractions import Fraction

from lab.bank import BankLedger, BankPolicy, Payment, Refusal
from lab.contracts import LoanTerms, originate
from lab.ledger import Claim
from lab.pool import PoolError, Sale as FundSale, TermFund
from lab.resolution import (
    Bid, Contribution, Disclosure, Insurance, Intent, ResolutionError, Share, clear_run, decide,
    resolve_wave,
)
from lab.state import Account, Actor, Amount, Event, Period, Stamp, Unit
from lab.workout import Offer, Rule, Servicing, auction, open_estate, service


UNIT = Unit('TEST', 'currency', 1)
OPEN = Stamp(Period(0), 0, 0)


def amount(ticks):
    return Amount(ticks, UNIT)


def event(step, actor=0, kind='synthetic'):
    return Event(f'e{step}', Stamp(Period(0), 1, step), kind, actor, 'synthetic')


def bank(*, reserves=20, sale_face=12, other_face=78, buyer_cash=10,
         deposit_a=100, deposit_b=0, sub_debt=0, premium_cash=0,
         insurer_cash=0, issued=False, reserve_issued_at=None, issuer_exit=None):
    actors = tuple(Actor(i, kind, Period(0), 'lab') for i, kind in enumerate(
        ('bank', 'household', 'firm', 'household', 'household', 'household',
         'insurer', 'household', 'firm', 'issuer'), start=1))
    if issuer_exit is not None:
        actors = (*actors[:-1], replace(actors[-1], exit=issuer_exit))
    accounts = [
        Account('reserve', 1, amount(reserves), instrument='reserve'),
        Account('alice-cash', 2, amount(premium_cash)),
        Account('bob-cash', 4, amount(0)),
        Account('buyer-cash', 5, amount(buyer_cash)),
        Account('owner-cash', 6, amount(3)),
        Account('insurance', 7, amount(insurer_cash)),
        Account('junior-cash', 8, amount(0)),
        Account('cost-cash', 9, amount(0)),
        Account('estate-cash', 3, amount(0)),
    ]
    claims = []
    if issued:
        accounts = [replace(account, issuer_or_outside=10) for account in accounts]
        for account in tuple(accounts):
            debt = account.account_id + '-issue'
            restricted = int(account.account_id == 'buyer-cash')
            accounts.append(Account(debt, 10, account.balance, restricted,
                                    issuer_or_outside=10, instrument='liability',
                                    availability=reserve_issued_at if account.account_id == 'reserve' else None))
            claims.append(Claim(debt, account.account_id, debt))
    for key, creditor, obligor, ticks, instrument, rank in (
        ('alice', 2, 1, deposit_a, 'deposit', 0),
        ('bob', 4, 1, deposit_b, 'deposit', 0),
        ('sale', 1, 3, sale_face, 'loan', 0),
        ('other', 1, 3, other_face, 'loan', 0),
        ('junior', 8, 1, sub_debt, 'loan', 1),
    ):
        accounts.extend((
            Account(key, creditor, amount(ticks), issuer_or_outside=obligor,
                    instrument=instrument, seniority=rank),
            Account(key + '-debt', obligor, amount(ticks), issuer_or_outside=obligor,
                    instrument='liability', seniority=rank),
        ))
        claims.append(Claim(key, key, key + '-debt'))
    return BankLedger(actors=actors, accounts=tuple(accounts), claims=tuple(claims), unit=UNIT,
                      as_of=OPEN, policies={1: BankPolicy()}, workout_claim_ids={100: 'other'},
                      central_bank=10 if issued else None)


def withdrawal(payment_id, ticks, actor=2, priority=0):
    name = {2: 'alice', 4: 'bob'}[actor]
    return Payment(payment_id, actor, name, name + '-cash', amount(ticks), priority)


class ResolutionExamples(unittest.TestCase):
    def test_funded_sale_covers_named_run_residual_and_costs_equity(self):
        ledger = bank()
        wave = clear_run(ledger, event(1), 1, (withdrawal('run', 30),))
        self.assertEqual((wave.settlements[0].paid_ticks, wave.settlements[0].unpaid_ticks), (20, 10))
        before = ledger.accounts, ledger.journal
        result = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                              bids=(Bid('offer', 'sale', 5, 'buyer-cash', amount(10)),))
        self.assertEqual((result.pre_run.bank.equity, result.opening.bank.equity,
                          result.closing.bank.equity), (10, 10, 8))
        self.assertEqual((result.closing.bank.reserves, result.closing.bank.loans,
                          result.closing.bank.deposits), (0, 78, 70))
        self.assertEqual((result.requests[0].creditor, result.requests[0].cleared_ticks,
                          result.requests[0].remaining_ticks), (2, 10, 0))
        self.assertEqual((result.closing.cash('alice-cash'), result.closing.cash('buyer-cash')), (30, 0))
        self.assertEqual((result.closing.claim('sale').creditor,
                          result.closing.claim('sale').obligor, result.closing.claim('sale').face_ticks,
                          result.closing.claim('sale').carried_ticks), (5, 3, 12, 10))
        self.assertEqual(result.owners[0].loss_ticks, 2)
        self.assertEqual(result.status, 'prudential_hold')
        self.assertEqual(result.closing.stock, ledger.stock)
        replay = {row.account_id: row.balance.ticks for row in result.opening.settlement}
        for move in result.moves:
            replay[move.source] -= move.ticks
            replay[move.destination] += move.ticks
        self.assertEqual(replay, {row.account_id: row.balance.ticks for row in result.closing.settlement})
        self.assertEqual((ledger.accounts, ledger.journal), before)

    def test_no_buyer_or_underfunded_buyer_freezes_solvent_bank(self):
        for cash in (0, 9):
            with self.subTest(cash=cash):
                ledger = bank(buyer_cash=cash)
                wave = clear_run(ledger, event(1), 1, (withdrawal('run', 30),))
                bids = () if not cash else (Bid('bid', 'sale', 5, 'buyer-cash', amount(10)),)
                report = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),), bids=bids)
                self.assertEqual((report.closing.bank.equity, report.status), (10, 'frozen'))
                [request] = report.requests
                self.assertEqual((request.payment.payment_id, request.claim_id, request.creditor,
                                  request.frozen_ticks, request.wave_reason),
                                 ('run', 'alice', 2, 10, 'insufficient_reserves'))
                self.assertEqual(report.closing.claim('alice').face_ticks, 80)
                self.assertEqual(report.closing.cash('buyer-cash'), cash)
                self.assertEqual(report.rejected_bids, (('bid', 'buyer_unfunded'),) if cash else ())

    def test_reserve_issuer_exit_removes_capacity_even_in_an_empty_wave(self):
        for exit_period, expected in ((Period(0), "prudential_hold"), (Period(1), "open")):
            with self.subTest(exit_period=exit_period):
                ledger = bank(issued=True, issuer_exit=exit_period)
                now = replace(event(1), when=Stamp(Period(1), 1, 1))
                later = replace(event(2), when=Stamp(Period(1), 1, 2))
                wave = clear_run(ledger, now, 1, ())
                result = resolve_wave(ledger, wave, later, 1, owners=(Share(6, 1),))
                self.assertEqual(result.status, expected)
                self.assertEqual(result.reserve_floor_met, expected == "open")
                self.assertEqual(result.closing.bank.reserves, 20)

    def test_base_issuer_restriction_limits_cash_bid(self):
        ledger = bank(issued=True)
        wave = clear_run(ledger, event(1), 1, (withdrawal('run', 30),))
        report = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                              bids=(Bid('restricted', 'sale', 5, 'buyer-cash', amount(10)),))
        self.assertEqual(report.rejected_bids, (('restricted', 'buyer_unfunded'),))
        self.assertEqual((report.status, report.closing.stock, report.closing.cash('buyer-cash')),
                         ('frozen', ledger.stock, 10))

    def test_zero_opening_reserve_cannot_receive_before_paired_issuer_is_available(self):
        ledger = bank(reserves=0, deposit_a=80, issued=True, buyer_cash=11,
                      reserve_issued_at=event(100).when)
        wave = clear_run(ledger, event(1), 1, (withdrawal('run', 10),))
        before = ledger.accounts, ledger.journal
        self.assertEqual(wave.settlements[0].paid_ticks, 0)
        with self.assertRaisesRegex(Refusal, 'paired liability unavailable'):
            resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                         bids=(Bid('buyer', 'sale', 5, 'buyer-cash', amount(10)),))
        self.assertEqual((ledger.accounts, ledger.journal), before)

    def test_excess_or_repeated_requests_cannot_freeze_or_trigger_a_sale(self):
        ledger = bank(deposit_a=5, reserves=5, other_face=0)
        bids = (Bid('bid', 'sale', 5, 'buyer-cash', amount(10)),)
        wave = clear_run(ledger, event(1), 1, (withdrawal('excess', 30), withdrawal('empty', 1, 4)))
        report = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),), bids=bids)
        self.assertEqual(report.sales, ())
        self.assertEqual(report.status, 'open')
        self.assertEqual([(r.creditor, r.remaining_ticks, r.frozen_ticks, r.reason) for r in report.requests],
                         [(4, 1, 0, 'insufficient_payment_funds'), (2, 25, 0, 'insufficient_payment_funds')])
        ledger = bank(deposit_a=15, reserves=5, other_face=8)
        wave = ledger.clear_wave(event(1), (withdrawal('a', 15), withdrawal('b', 15)))
        report = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),), bids=bids)
        self.assertEqual([(r.cleared_ticks, r.remaining_ticks, r.frozen_ticks) for r in report.requests],
                         [(10, 0, 0), (0, 15, 0)])
        self.assertEqual(report.closing.claim('alice').face_ticks, 0)

    def test_strategic_orders_use_disclosed_prior_queue_and_priority(self):
        def run(reverse):
            ledger = bank(deposit_a=60, deposit_b=40)
            prior = clear_run(ledger, event(1), 1, (withdrawal('advance', 5, 4),))
            intents = (Intent(withdrawal('first', 10, 2, 1), amount(1)),
                       Intent(withdrawal('second', 20, 4, 2), amount(1)))
            disclosure = Disclosure(prior.event.when, 95, 0, 0)
            self.assertEqual(decide(intents[0], disclosure, event(2).when).reason, 'wait')
            stress = replace(disclosure, loss_ticks=5, signal=Fraction(-1, 5))
            with self.assertRaisesRegex(ResolutionError, 'not known'):
                decide(intents[0], stress, prior.event.when)
            decisions = tuple(decide(intent, stress, event(2).when) for intent in intents)
            self.assertEqual(decisions[0].expected_wait_ticks, Fraction(142, 19))
            self.assertEqual(tuple(row.reason for row in decisions), ('withdraw', 'withdraw'))
            payments = tuple(row.payment for row in decisions)
            wave = clear_run(ledger, event(2), 1, payments[::-1] if reverse else payments)
            result = resolve_wave(ledger, wave, event(3), 1, owners=(Share(6, 1),))
            self.assertEqual([(row.creditor, row.paid_in_wave_ticks, row.frozen_ticks) for row in result.requests],
                             [(2, 10, 0), (4, 5, 15)])
            next_disclosure = Disclosure(wave.event.when, 80, 0, 15)
            next_decision = decide(Intent(withdrawal('later', 10), amount(1)), next_disclosure, event(3).when)
            self.assertEqual((next_decision.reason, next_decision.expected_wait_ticks), ('withdraw', Fraction(65, 8)))
            return result

        self.assertEqual(run(False), run(True))

    def test_only_funded_owner_recapitalization(self):
        ledger = bank()
        wave = clear_run(ledger, event(1), 1, (withdrawal('run', 30),))
        start = ledger.accounts, ledger.journal
        with self.assertRaisesRegex(ResolutionError, 'insufficient funded'):
            resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                         contributions=(Contribution(6, 'owner-cash', amount(4)),))
        with self.assertRaisesRegex(ResolutionError, 'owner mismatch'):
            resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                         contributions=(Contribution(6, 'buyer-cash', amount(3)),))
        report = resolve_wave(ledger, wave, event(2), 1, owners=(Share(6, 1),),
                              contributions=(Contribution(6, 'owner-cash', amount(3)),))
        self.assertEqual((report.closing.bank.equity, report.closing.cash('owner-cash'),
                          report.requests[0].frozen_ticks, report.owners[0].loss_ticks), (13, 0, 7, 0))
        self.assertEqual((ledger.accounts, ledger.journal), start)

    def test_premium_receipt_subrogation_capacity_and_creditor_priority(self):
        insurer = Insurance('insurance', amount(8))
        payouts = {2: 'alice-cash', 4: 'bob-cash', 7: 'insurance', 8: 'junior-cash'}
        params = dict(reserves=75, deposit_a=60, deposit_b=40, sale_face=0, other_face=0, sub_debt=6)

        for premium_event in (None, 'gift'):
            ledger = bank(**params, premium_cash=10, insurer_cash=10 if premium_event is None else 0)
            if premium_event:
                ledger.transfer(event(1, 2, premium_event),
                                Payment('gift', 2, 'alice-cash', 'insurance', amount(10)))
            wave = clear_run(ledger, event(2), 1, ())
            with self.assertRaisesRegex(ResolutionError, 'premium funding'):
                resolve_wave(ledger, wave, event(3), 1, insurance=insurer, liquidate=True, payouts=payouts)

        ledger = bank(**params, premium_cash=10)
        ledger.transfer(event(1, 2, 'insurance_premium'),
                        Payment('premium', 2, 'alice-cash', 'insurance', amount(10)))
        wave = clear_run(ledger, event(2), 1, ())
        report = resolve_wave(ledger, wave, event(3), 1, insurance=insurer, liquidate=True, payouts=payouts)
        self.assertEqual([(x.claim_id, x.creditor, x.paid_ticks) for x in report.insurance],
                         [('alice', 2, 5), ('bob', 4, 5)])
        losses = {x.claim.claim_id: (x.claim.creditor, x.paid_ticks, x.loss_ticks) for x in report.creditors}
        self.assertEqual(losses, {'alice': (2, 41, 14), 'bob': (4, 26, 9), 'junior': (8, 0, 6),
                                 '@subrogation:alice': (7, 4, 1), '@subrogation:bob': (7, 4, 1)})
        self.assertEqual([report.closing.cash(key) for key in ('alice-cash', 'bob-cash', 'insurance')],
                         [46, 31, 8])
        self.assertEqual((report.status, report.closing.bank.equity, report.closing.stock),
                         ('liquidated', 0, ledger.stock))

    def test_d02_recovery_erases_owner_and_junior_value_before_depositor_loss(self):
        ledger = bank(reserves=0, sale_face=0, other_face=100, deposit_a=84, sub_debt=6, buyer_cash=80)
        self.assertEqual(ledger.bank_balance(1).equity, 10)
        rule = Rule()
        start = Servicing(originate(LoanTerms(100, 8, 8, 'level', Fraction(0), 100)))
        missed = service(start, 1, 0, 0, rule=rule)
        default = service(missed.state, 2, 0, 0, rule=rule)
        estate = open_estate(default, rule=rule, borrower_id=3, asset_id=15, claim_id=100, creditor_id=1)
        auction_result = auction(estate, 3, (Offer(1, 15, 5, 3, 3, 80, ledger.account('buyer-cash').balance.ticks),),
                                 reserve_ticks=50, cost_ticks=5)
        [movement] = auction_result.movements
        self.assertEqual((auction_result.winner.buyer_id, movement.paid_ticks, movement.loss_ticks), (5, 75, 25))

        def at_sale(step, actor):
            return replace(event(step, actor), when=Stamp(Period(3), 1, step))

        ledger.transfer(at_sale(1, 5), Payment('sale', 5, 'buyer-cash', 'estate-cash', amount(80)))
        ledger.transfer(at_sale(2, 3), Payment('sale-cost', 3, 'estate-cash', 'cost-cash', amount(5)))
        ledger.apply_workout(replace(at_sale(3, 0), subject_id='estate-cash'), 'other', movement, source='estate-cash')
        self.assertEqual(ledger.bank_balance(1).equity, -15)
        with self.assertRaisesRegex(ResolutionError, 'known insolvent'):
            clear_run(ledger, at_sale(4, 0), 1, (withdrawal('ahead', 1),))
        wave = clear_run(ledger, at_sale(4, 0), 1, ())
        report = resolve_wave(ledger, wave, at_sale(5, 0), 1, liquidate=True, owners=(Share(6, 1),),
                              payouts={2: 'alice-cash', 6: 'owner-cash', 8: 'junior-cash'})
        self.assertEqual([(row.claim.creditor, row.paid_ticks, row.loss_ticks) for row in report.creditors],
                         [(2, 75, 9), (8, 0, 6)])
        self.assertEqual((report.owners[0].closing_ticks, report.owners[0].distributed_ticks), (0, 0))
        self.assertEqual([report.closing.cash(key) for key in ('estate-cash', 'buyer-cash', 'cost-cash')],
                         [0, 0, 5])
        self.assertEqual(report.closing.stock, report.pre_run.stock)

    def test_term_fund_investor_has_variable_recovery_and_no_par_request(self):
        pool = TermFund(UNIT, 'pool', {'pool': 0, 'saver': 100, 'borrower': 0, 'buyer': 75},
                        cost_reserve=0, horizon=2)
        pool.subscribe(event(1).when, 'subscribe', 'saver', 100, Fraction(101), Fraction(100))
        self.assertEqual(pool.distribute(event(2).when, 'early-redemption', 100), {})
        with self.assertRaises(PoolError):
            pool.declare_payout(event(3).when, 'promised-redemption', 100, due=Period(0))
        self.assertEqual(pool.cash['saver'], 0)
        pool.commit_draw(event(3).when, 'loan', 'borrower', LoanTerms(100, 4, 4, 'level', Fraction(0), 100),
                         due=Period(0))
        pool.draw(event(4).when, 'loan')
        ledger = bank()
        before = ledger.accounts, ledger.journal
        with self.assertRaisesRegex(ResolutionError, 'only this bank'):
            clear_run(ledger, event(1), 1, (Payment('term', 8, 'junior', 'junior-cash', amount(30)),))
        self.assertEqual((ledger.accounts, ledger.journal), before)
        pool.service(Stamp(Period(1), 0, 1), 'loan', earnings=0, protected=100)
        pool.service(Stamp(Period(2), 0, 1), 'loan', earnings=0, protected=100)
        close = pool.liquidate(Stamp(Period(2), 0, 2), (FundSale('loan', 'buyer', 75),))
        self.assertEqual((close.payout, close.claims[0].unrecovered, sum(pool.cash.values())),
                         ({'saver': 75}, 25, 175))

    def test_zero_size_and_unsold_liquidation(self):
        ledger = bank(reserves=0, sale_face=0, other_face=0, deposit_a=0)
        wave = clear_run(ledger, event(1), 1, ())
        report = resolve_wave(ledger, wave, event(2), 1)
        self.assertEqual((report.status, report.requests, report.sales, report.closing.bank.equity),
                         ('open', (), (), 0))
        ledger = bank()
        wave = clear_run(ledger, event(1), 1, ())
        with self.assertRaisesRegex(ResolutionError, 'without funded realization'):
            resolve_wave(ledger, wave, event(2), 1, liquidate=True)

    def test_liquidation_pays_face_before_distributing_cash_to_owners(self):
        ledger = bank(reserves=15, deposit_a=7, sub_debt=5, sale_face=0, other_face=0)
        ledger.set_allowance(event(1, 8), 'junior', amount(3))
        wave = clear_run(ledger, event(2), 1, ())
        report = resolve_wave(ledger, wave, event(3), 1, liquidate=True,
                              owners=(Share(6, 1), Share(9, 1)),
                              payouts={2: 'alice-cash', 8: 'junior-cash', 6: 'owner-cash', 9: 'cost-cash'})
        self.assertEqual([(x.claim.creditor, x.claim.carried_ticks, x.paid_ticks) for x in report.creditors],
                         [(2, 7, 7), (8, 2, 5)])
        self.assertEqual([(x.owner, x.distributed_ticks, x.loss_ticks) for x in report.owners],
                         [(6, 2, 0), (9, 1, 0)])
        self.assertEqual(report.closing.bank.equity, 0)
