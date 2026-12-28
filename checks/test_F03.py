import unittest
from dataclasses import replace
from fractions import Fraction

from lab.bank import BankPolicy, CreditLine, Payment, Refusal
from lab.ledger import Claim
from lab.money import EmergencyFund, FiatPolicy, SettlementLedger, SubsidySchedule, TransferGrowth
from lab.policy import BondBid, FiscalRule, PublicBill, RateRule, Release, WageTax
from lab.resolution import Contribution, Share
from lab.state import Account, Actor, Amount, Asset, Event, Period, Reservation, Stamp, Unit


UNIT = Unit('LAB', 'currency', 100_000_000)
ENERGY = Unit('J', 'energy', 1)


def amount(ticks):
    return Amount(ticks, UNIT)


def stamp(quarter, step):
    return Stamp(Period(quarter), 1, step)


def event(step, actor=0, *, quarter=1, kind='settlement'):
    return Event(f'{quarter}:{step}', stamp(quarter, step), kind, actor, 'synthetic')


def fixture(regime='B', *, subsidy=None, growth=None, emergency=None, edits=None, channels=None,
            base_issuer=None):
    actors = tuple(Actor(i, kind, Period(0), 'lab') for i, kind in enumerate(
        ('household', 'household', 'bank', 'bank', 'treasury', 'producer', 'custodian', 'insurance',
         'issuer', 'firm'), 1))
    issuer = (9 if regime in {'F', 'P'} else None) if base_issuer is None else base_issuer
    accounts, claims = [], []
    for key, owner, ticks, instrument, debtor, backing in (
        ('alice', 1, 18, 'cash', issuer, None),
        ('bob', 2, 12, 'cash', issuer, None),
        ('alice-channel', 1, 10, 'channel', issuer, None),
        ('bob-channel', 2, 10, 'channel', issuer, None),
        ('r3', 3, 20, 'reserve', issuer, None),
        ('r4', 4, 10, 'reserve', issuer, None),
        ('treasury', 5, 10, 'cash', issuer, None),
        ('producer', 6, 5, 'cash', issuer, None),
        ('backing', 7, 0, 'backing', issuer, None),
        ('support', 8, 5, 'cash', issuer, None),
        ('alice-lost', 1, 0, 'inaccessible', issuer, None),
        ('merchant', 10, 0, 'cash', issuer, None),
        ('a-custody', 1, 0, 'custody', 7, 'backing'),
        ('alice-deposit', 1, 14, 'deposit', 3, None),
        ('bob-deposit', 2, 0, 'deposit', 4, None),
        ('loan3', 3, 0, 'loan', 1, None),
        ('facility', 9, 0, 'loan', 3, None),
        ('funding', 9, 5, 'deposit', 4, None),
    ):
        account = Account(key, owner, amount(ticks), instrument=instrument, issuer_or_outside=debtor)
        if edits is not None and key in edits:
            account = replace(account, **edits[key])
        accounts.append(account)
        if debtor is not None:
            debt = Account(f'{key}-debt', debtor, account.balance,
                           issuer_or_outside=debtor, instrument='liability')
            if edits is not None and debt.account_id in edits:
                debt = replace(debt, **edits[debt.account_id])
            accounts.append(debt)
            claims.append(Claim(key, key, f'{key}-debt', backing))
    fiat = None
    if regime in {'F', 'P'}:
        target = Fraction(1, 50) if regime == 'F' else Fraction(-1, 100)
        fiat = FiatPolicy(9, 'funding', (('r3', 'funding'),), RateRule(inflation_target=target))
    return SettlementLedger(
        regime=regime, actors=actors, accounts=tuple(accounts), claims=tuple(claims),
        unit=UNIT, as_of=Stamp(Period(0), 0, 0),
        policies={3: BankPolicy(), 4: BankPolicy()},
        assets=(Asset('plant', 3, 'lab', Amount(1, Unit('machine', 'goods', 1))),),
        channels=(('alice-channel', 'bob-channel'),) if channels is None else channels, collector='producer',
        fee_resources=(Amount(2, ENERGY),), block_resources=(Amount(3, ENERGY),), subsidy=subsidy,
        growth=growth, fiat=fiat, treasury_cash='treasury', emergency=emergency)


def payment(key, source, target, ticks, actor=1):
    return Payment(key, actor, source, target, amount(ticks))


def reserve(ledger, step, key, ticks, actor=1, expiry=20):
    hold = Reservation(f'hold-{step}', key, f'purchase-{step}', amount(ticks),
                       stamp(1, step), stamp(1, expiry))
    ledger.reserve(event(step, actor), hold)
    return hold


class SettlementExample(unittest.TestCase):
    def path(self, regime):
        ledger = fixture(regime)
        snapshots = [ledger.inventory()]
        ledger.transfer(event(1, 1), payment('fund', 'alice', 'alice-channel', 3))
        ledger.transfer(event(2, 1), payment('rail', 'alice-channel', 'bob-channel', 4))
        ledger.custody(event(3, 1), 'a-custody', 'alice', amount(5))
        snapshots.append(ledger.inventory())
        hold = reserve(ledger, 4, 'alice', 8)
        with self.assertRaisesRegex(Refusal, 'funds'):
            ledger.transfer(event(5, 1), payment('reuse', 'alice', 'merchant', 3))
        ledger.settle_reserved(event(5, 1), hold.reservation_id, 'merchant', fee=amount(2))
        ledger.custody(event(6, 1), 'a-custody', 'alice', amount(2), redeem=True)
        ledger.lose_access(event(7, 1), 'alice', 'alice-lost', amount(1))
        ledger.originate(event(8, 3), 'loan3', 'alice-deposit', amount(12))
        ledger.clear_wave(event(9), (payment('bank', 'alice-deposit', 'bob-deposit', 8),))
        ledger.fiscal.service(event(10), (PublicBill('benefit', 'benefit', 'bob', Period(1), amount(1)),))
        snapshots.append(ledger.inventory())
        return ledger, snapshots

    def test_label_only_and_exact_stock_transaction_money_and_fee(self):
        bitcoin, snapshots = self.path('B')
        conventional, other_snapshots = self.path('K')
        self.assertEqual((bitcoin.regime, conventional.regime), ('B', 'K'))
        self.assertEqual((bitcoin.accounts, bitcoin.journal, bitcoin.money_events, snapshots),
                         (conventional.accounts, conventional.journal, conventional.money_events, other_snapshots))
        self.assertEqual([row.stock for row in snapshots], [100, 100, 100])
        self.assertEqual([row.transaction_money for row in snapshots], [89, 89, 100])
        self.assertEqual(snapshots[-1].accessible_stock, 99)
        buckets = {bucket: sum(row.ticks for row in snapshots[-1].locations if row.bucket == bucket)
                   for bucket in ('cash', 'reserve', 'channel', 'treasury', 'producer',
                                  'insurance', 'backing', 'inaccessible')}
        self.assertEqual(buckets, dict(cash=22, reserve=30, channel=23, treasury=9, producer=7,
                                       insurance=5, backing=3, inaccessible=1))
        reserve_entry = bitcoin.journal[4]
        fee_entry = bitcoin.journal[5]
        self.assertEqual((reserve_entry.postings, fee_entry.stock_change), ((), 0))
        self.assertEqual([(p.payment.destination, p.paid_ticks) for p in fee_entry.settlements],
                         [('merchant', 6), ('producer', 2)])
        self.assertEqual(bitcoin.money_events[2].resources, (Amount(2, ENERGY),))
        self.assertEqual((bitcoin.reconcile()['a-custody'], bitcoin.fiscal.reconcile().closing_cash_ticks), (3, 9))
        self.assertEqual([bitcoin.account(key).balance.ticks for key in ('r3', 'r4', 'alice-lost')], [12, 18, 1])

    def test_holds_and_custody_reject_double_spends_without_mutation(self):
        ledger = fixture()
        ledger.custody(event(1, 1), 'a-custody', 'alice', amount(4))
        ledger.transfer(event(2, 1), payment('channel-fund', 'alice', 'alice-channel', 2))
        hold = reserve(ledger, 3, 'alice-channel', 10, expiry=8)
        prior = ledger.journal, ledger.money_events, ledger.accounts, ledger.reservations
        for call, error in (
            (lambda: ledger.transfer(event(4, 1), payment('take', 'alice-channel', 'bob-channel', 3)), 'funds'),
            (lambda: ledger.clear_wave(event(4), (payment(hold.order_id, 'alice-channel', 'bob-channel', 1),)),
             'must use its reservation'),
            (lambda: ledger.transfer(event(4, 7), payment('empty-backing', 'backing', 'merchant', 1, 7)),
             'cannot settle'),
            (lambda: ledger.settle_reserved(event(4, 1), hold.reservation_id, 'merchant', fee=amount(1)),
             'channel entry or exit'),
            (lambda: ledger.lose_access(event(4, 1), 'alice-channel', 'alice-lost', amount(3)), 'funds'),
            (lambda: ledger.custody(event(4, 2), 'a-custody', 'bob', amount(1), redeem=True), 'claim owner'),
            (lambda: ledger.custody(event(4, 1), 'a-custody', 'alice', amount(5), redeem=True), 'funds'),
            (lambda: ledger.settle_reserved(event(8, 1), hold.reservation_id, 'bob-channel'), 'unexpired'),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(Refusal, error):
                call()
            self.assertEqual((ledger.journal, ledger.money_events, ledger.accounts, ledger.reservations), prior)
        self.assertEqual((ledger.inventory().stock, ledger.inventory().accessible_stock), (100, 90))
        ledger.cancel(event(8), hold.reservation_id)
        self.assertEqual(ledger.inventory().accessible_stock, 100)
        ledger.transfer(event(9, 1), payment('rail', 'alice-channel', 'bob-channel', 12))
        self.assertEqual(ledger.account('bob-channel').balance.ticks, 22)
        with self.assertRaisesRegex(Refusal, 'exclusive pair'):
            fixture(channels=())

    def test_custody_paired_availability_and_restricted_backing(self):
        inaccessible = fixture(edits={'backing': {'availability': stamp(1, 5)}})
        with self.assertRaisesRegex(Refusal, 'account unavailable'):
            inaccessible.custody(event(1, 1), 'a-custody', 'alice', amount(2))
        self.assertEqual((len(inaccessible.journal), inaccessible.stock), (1, 100))
        inaccessible.custody(event(5, 1), 'a-custody', 'alice', amount(2))
        chart = {'a-custody': {'balance': amount(2)}, 'alice': {'balance': amount(16)},
                 'backing': {'balance': amount(2), 'restricted_ticks': 2}}
        restricted = fixture(edits=chart)
        self.assertEqual((restricted.available_ticks('a-custody'), restricted.inventory().accessible_stock), (0, 98))
        with self.assertRaisesRegex(Refusal, 'funds'):
            restricted.custody(event(1, 1), 'a-custody', 'alice', amount(1), redeem=True)
        self.assertEqual(restricted.reconcile()['a-custody'], 2)

    def test_deposit_reservation_survives_failed_separate_reserve_leg(self):
        ledger = fixture(edits={'r3': {'restricted_ticks': 10}})
        hold = reserve(ledger, 1, 'alice-deposit', 14)
        frozen = ledger.accounts, ledger.journal, ledger.reservations, ledger.money_events
        with self.assertRaisesRegex(Refusal, 'funds'):
            ledger.settle_reserved(event(2, 1), hold.reservation_id, 'bob-deposit', fee=amount(1))
        self.assertEqual((ledger.accounts, ledger.journal, ledger.reservations, ledger.money_events), frozen)
        wave = ledger.clear_withdrawals(event(2), 3, (payment('withdraw', 'alice-deposit', 'alice', 1),))
        self.assertEqual(wave.settlements[0].paid_ticks, 0)
        ledger.cancel(event(3, 1), hold.reservation_id)
        self.assertEqual(ledger.available_ticks('alice-deposit'), 14)

        paired = fixture(edits={'alice-deposit-debt': {'restricted_ticks': 6}})
        self.assertEqual(paired.available_ticks('alice-deposit'), 8)
        with self.assertRaisesRegex(Refusal, 'insufficient funds to reserve'):
            reserve(paired, 1, 'alice-deposit', 9)
        hold = reserve(paired, 1, 'alice-deposit', 8)
        self.assertEqual(paired.spendable_ticks('alice-deposit', stamp(1, 1)), 0)
        paired.settle_reserved(event(2, 1), hold.reservation_id, 'bob-deposit')
        self.assertEqual(paired.account('alice-deposit-debt').restricted_ticks, 6)

    def test_fixed_regime_cannot_create_reserves_or_replace_loss(self):
        ledger = fixture()
        line = CreditLine('facility', 'plant', amount(100), Fraction(1, 2), amount(50))
        with self.assertRaisesRegex(Refusal, 'cannot create reserves'):
            ledger.open_line(event(1, 9), line)
        with self.assertRaisesRegex(Refusal, 'no scheduled issue'):
            ledger.issue_quarter(event(1, 9))
        with self.assertRaisesRegex(Refusal, 'wrong base issuer'):
            fixture(base_issuer=9)
        with self.assertRaisesRegex(Refusal, 'proceeds cannot directly fund'):
            ledger.originate(event(1, 3), 'loan3', 'alice-deposit', amount(8), destination='r4')
        ledger.lose_access(event(1, 1), 'alice', 'alice-lost', amount(3))
        with self.assertRaisesRegex(Refusal, 'replacement requires disclosed'):
            ledger.transfer(event(2, 8, kind='loss_replacement'), payment('replace', 'support', 'alice', 3, 8))
        with self.assertRaisesRegex(Refusal, 'emergency support disabled'):
            ledger.emergency_support(event(2, 8), 'alice', amount(3), trigger='1:1')
        self.assertEqual((ledger.stock, ledger.inventory().accessible_stock, ledger.account('alice').balance.ticks),
                         (100, 97, 15))

    def test_prefunded_liquidity_and_emergency_support_are_separate(self):
        fund = EmergencyFund('support', amount(7), ('alice', 'r3'))
        ledger = fixture(emergency=fund)
        self.assertEqual(ledger.inventory().transaction_money, 84)
        ledger.lose_access(event(1, 1), 'alice', 'alice-lost', amount(3))
        with self.assertRaisesRegex(Refusal, 'disclosed emergency'):
            ledger.transfer(event(2, 2, kind='emergency_support'), payment('bad', 'bob', 'alice', 1, 2))
        with self.assertRaisesRegex(Refusal, 'segregated fund'):
            fixture(emergency=EmergencyFund('support', amount(2), ('treasury',)))
        with self.assertRaisesRegex(Refusal, 'declared support route'):
            ledger.transfer(event(2, 8), payment('bad', 'support', 'alice', 1, 8))
        with self.assertRaisesRegex(Refusal, 'facility or emergency'):
            ledger.transfer(event(2, 1), payment('bad', 'alice-deposit', 'r4', 1))
        with self.assertRaisesRegex(Refusal, 'declared support route'):
            ledger.clear_wave(event(2), (payment('in', 'bob', 'support', 1, 2),
                                         payment('out', 'support', 'bob', 1, 8)))
        with self.assertRaisesRegex(Refusal, 'named authorization'):
            ledger.emergency_support(event(2, 8), 'alice', amount(3), trigger='missing')
        action = ledger.emergency_support(event(2, 8, kind='emergency_support'), 'alice', amount(3), trigger='1:1')
        self.assertEqual((action.stock_change, ledger.money_events[-1].reference), (0, '1:1'))
        for amount_due, error in ((3, 'funds'), (5, 'capacity')):
            with self.assertRaisesRegex(Refusal, error):
                ledger.emergency_support(event(3, 8), 'r3', amount(amount_due), trigger='1:1')
        self.assertEqual((ledger.account('support').balance.ticks, ledger.stock,
                          ledger.account('alice-lost').balance.ticks), (2, 100, 3))
        bids = (BondBid('a', 8, 'support', amount(2), Fraction(0)),
                BondBid('b', 2, 'bob', amount(5), Fraction(0)))
        auction = ledger.fiscal.auction(event(4), amount(5), Period(2), bids, max_coupon=Fraction(0))
        self.assertEqual([(flow.reference, flow.paid_ticks) for flow in auction.allocations], [('a', 0), ('b', 5)])
        fixed = fixture(edits={'facility': {'holder': 10}, 'merchant': {'balance': amount(5)},
                               'alice': {'balance': amount(13)}})
        line = CreditLine('facility', 'plant', amount(100), Fraction(1, 2), amount(50), 'merchant')
        fixed.open_line(event(1, 10), line)
        fixed.draw_line(event(2, 3), 'facility', amount(5))
        self.assertEqual((fixed.stock, fixed.account('merchant').balance.ticks, fixed.reconcile()['facility']),
                         (100, 0, 5))
        fixed.repay_line(event(3, 3), 'facility', amount(5))
        self.assertEqual((fixed.stock, fixed.account('merchant').balance.ticks, fixed.reconcile()['facility']),
                         (100, 5, 0))

    def test_exact_schedule_steps_and_authority(self):
        schedule = SubsidySchedule(9, 'producer', 839_999, (2, 0, 3), 50 * UNIT.ticks_per_unit,
                                   210_000, 'synthetic heights, Bitcoin Core v28.0 subsidy parameters')
        ledger = fixture('S', subsidy=schedule)
        with self.assertRaisesRegex(Refusal, 'quarter and authority'):
            ledger.issue_quarter(event(1, 6))
        with self.assertRaisesRegex(Refusal, 'previous scheduled'):
            ledger.clear_wave(event(1, quarter=2), ())
        self.assertEqual(ledger.issue_quarter(event(1, 9)).stock_change, 937_500_000)
        self.assertEqual((ledger.account('producer').balance.ticks, ledger.money_events[-1].resources),
                         (937_500_005, (Amount(6, ENERGY),)))
        hold = reserve(ledger, 2, 'alice', 4)
        self.assertEqual(ledger.settle_reserved(event(3, 1), hold.reservation_id, 'bob',
                                                fee=amount(1)).stock_change, 0)
        self.assertEqual(ledger.account('producer').balance.ticks, 937_500_006)
        with self.assertRaisesRegex(Refusal, 'quarter and authority'):
            ledger.issue_quarter(event(2, 9))
        self.assertEqual(ledger.issue_quarter(event(1, 9, quarter=2)).stock_change, 0)
        self.assertEqual(ledger.issue_quarter(event(1, 9, quarter=3)).stock_change, 937_500_000)
        self.assertEqual(ledger.money_events[-1].first_height, 840_001)
        self.assertEqual(schedule.reward(33 * 210_000 - 1, 2), 1)
        self.assertEqual(schedule.reward(33 * 210_000, 1_000_000_000_000), 0)
        self.assertEqual(ledger.inventory().stock, 1_875_000_100)

    def test_t_has_equal_transfers_and_no_rate_target(self):
        for annual_growth in (Fraction(0), Fraction(1, 25)):
            ledger = fixture('T', growth=TransferGrowth(9, ('bob', 'alice'), annual_growth))
            increments = tuple(ledger.issue_quarter(event(1, 9, quarter=q)).stock_change for q in range(1, 5))
            self.assertEqual(increments, (0, 0, 2, 2) if annual_growth else (0, 0, 0, 0))
            self.assertEqual((ledger.account('alice').balance.ticks, ledger.account('bob').balance.ticks),
                             (20, 14) if annual_growth else (18, 12))
            with self.assertRaisesRegex(Refusal, 'no fiat rate'):
                ledger.open_policy_quarter(event(2, quarter=4), ())

    def test_f_and_p_use_real_issuer_and_fiscal_operations(self):
        for regime, target, chosen in (('F', Fraction(3, 100), Fraction(3, 100)),
                                       ('P', Fraction(0), Fraction(9, 400))):
            ledger = fixture(regime)
            releases = (
                Release('inflation', Period(0), stamp(1, 1),
                        Fraction(1, 50) if regime == 'F' else Fraction(-1, 100)),
                Release('output_gap', Period(0), stamp(1, 1), Fraction(0)),
            )
            decision = ledger.open_policy_quarter(event(1), releases)
            self.assertEqual((decision.target, decision.annual_rate), (target, chosen))
            line = CreditLine('facility', 'plant', amount(100), Fraction(1, 2), amount(50))
            with self.assertRaisesRegex(Refusal, 'fiat policy book'):
                ledger.open_line(event(2, 9), line)
            ledger.issuer.open_advance(event(2, 9), line, Period(2), spread=Fraction(0))
            with self.assertRaisesRegex(Refusal, 'stock change outside'):
                ledger.draw_line(event(3, 3), 'facility', amount(50))
            ledger.issuer.draw_advance(event(3, 3), 'facility', amount(50))
            self.assertEqual((ledger.stock, ledger.reconcile()['facility'], ledger.lien('plant')),
                             (150, 50, 'facility'))
            ledger.fiscal.collect_taxes(event(4), (WageTax('income', 'alice', amount(6)),), FiscalRule(
                Fraction(1, 2), Fraction(1, 2)))
            self.assertEqual(ledger.fiscal.reconcile().closing_cash_ticks, 13)
            self.assertEqual(ledger.issuer.pay_reserve_interest(event(5)).reserve_expense_ticks, 0)
            ledger.open_policy_quarter(event(1, quarter=2), releases)
            ledger.issuer.pay_reserve_interest(event(2, quarter=2))
            paid = ledger.issuer.service_advance(event(3, 3, quarter=2), 'facility')
            self.assertEqual((paid.principal_ticks, paid.coupon_ticks), (50, 0))
            self.assertEqual(ledger.issuer.reconcile().advance_principal_ticks, 0)
            self.assertEqual(ledger.inventory().stock, 100)

    def test_funded_reserve_remuneration_and_p_rate_floor(self):
        ledger = fixture('F', edits={'r3': {'balance': amount(1000)}})
        releases = (
            Release('inflation', Period(0), stamp(1, 1), Fraction(1, 50)),
            Release('output_gap', Period(0), stamp(1, 1), Fraction(0)),
        )
        ledger.open_policy_quarter(event(1), releases)
        interest = ledger.issuer.pay_reserve_interest(event(2))
        self.assertEqual((interest.reserve_expense_ticks, interest.flows[0].paid_ticks), (7, 5))
        self.assertEqual((ledger.account('r3').balance.ticks, ledger.account('r4').balance.ticks,
                          ledger.issuer.reconcile().reserve_arrears_ticks, ledger.stock), (1005, 5, 2, 1080))

        declining = fixture('P')
        releases = (replace(releases[0], value=Fraction(-1, 5)), releases[1])
        decision = declining.open_policy_quarter(event(1), releases)
        self.assertEqual((decision.target, decision.annual_rate, declining.rate_rule.floor),
                         (Fraction(-57, 200), 0, 0))
        self.assertEqual(decision.inflation.value - declining.rate_rule.inflation_target, Fraction(-19, 100))

    def test_e04_uses_live_e03_withdrawal_and_reconciled_resolution(self):
        ledger = fixture(edits={'r3': {'balance': amount(5)}, 'alice': {'balance': amount(33)},
                                'loan3': {'balance': amount(17)}},
                         emergency=EmergencyFund('support', amount(1), ('alice',)))
        wave = ledger.clear_withdrawals(event(1), 3, (payment('run', 'alice-deposit', 'alice', 14),))
        self.assertIs(ledger.journal[-1], wave)
        self.assertEqual((wave.settlements[0].paid_ticks, wave.settlements[0].unpaid_ticks), (5, 9))
        with self.assertRaisesRegex(Refusal, 'declared support route'):
            ledger.preview_resolution(wave, event(2), 3, owners=(Share(8, 1),),
                                      contributions=(Contribution(8, 'support', amount(2)),))
        with self.assertRaisesRegex(Refusal, 'fiscal policy book'):
            ledger.preview_resolution(wave, event(2), 3, owners=(Share(5, 1),),
                                      contributions=(Contribution(5, 'treasury', amount(2)),))
        projected = ledger.preview_resolution(wave, event(2), 3, owners=(Share(10, 1),))
        self.assertEqual((projected.pre_run.stock, projected.closing.stock, projected.status), (100, 100, 'frozen'))
        self.assertEqual((projected.requests[0].frozen_ticks, projected.closing.claim('alice-deposit').face_ticks),
                         (9, 9))
        self.assertEqual((ledger.account('r3').balance.ticks, ledger.account('alice').balance.ticks), (0, 38))

        estate = fixture()
        wave = estate.clear_withdrawals(event(1), 3, ())
        with self.assertRaisesRegex(Refusal, 'fiscal policy book'):
            estate.preview_resolution(wave, event(2), 3, owners=(Share(5, 1),), liquidate=True,
                                      payouts={1: 'alice', 5: 'treasury'})
        self.assertEqual(estate.fiscal.reconcile().closing_cash_ticks, 10)

    def test_deferred_public_reserve_bill_is_refused_before_booking(self):
        for regime in ('B', 'K', 'F', 'P'):
            ledger = fixture(regime)
            benefit = PublicBill('benefit', 'benefit', 'bob', Period(2), amount(3))
            for category in ('rescue', 'purchases', 'benefit'):
                with self.subTest(regime=regime, category=category):
                    bill = PublicBill('unsupported', category, 'r3', Period(2), amount(4))
                    prior = ledger.journal, ledger.fiscal.journal, ledger.fiscal.bills
                    with self.assertRaisesRegex(Refusal, 'public bills cannot directly fund bank reserves'):
                        ledger.fiscal.service(event(1), (benefit, bill))
                    self.assertEqual((ledger.journal, ledger.fiscal.journal, ledger.fiscal.bills), prior)
            destinations = ('treasury', 'alice-channel', 'a-custody', 'alice-lost')
            if regime in {'F', 'P'}:
                destinations += ('funding',)
            for destination in destinations:
                with self.subTest(regime=regime, destination=destination):
                    bill = PublicBill('unsupported', 'benefit', destination, Period(2), amount(4))
                    prior = ledger.journal, ledger.fiscal.journal, ledger.fiscal.bills
                    with self.assertRaisesRegex(Refusal, 'invalid fiscal counterparty'):
                        ledger.fiscal.service(event(1), (benefit, bill))
                    self.assertEqual((ledger.journal, ledger.fiscal.journal, ledger.fiscal.bills), prior)
            ledger.fiscal.service(event(1), (benefit,))
            paid = ledger.fiscal.service(event(1, quarter=2))
            self.assertEqual(paid.flows[0].paid_ticks, 3)
            self.assertEqual(ledger.fiscal.reconcile().closing_cash_ticks, 7)

    def test_policy_wallets_reject_unjournaled_e03_changes(self):
        wallets = (('B', 'treasury', 5), ('K', 'treasury', 5), ('F', 'treasury', 5),
                   ('P', 'treasury', 5), ('F', 'funding', 9), ('P', 'funding', 9))
        for regime, wallet, owner in wallets:
            with self.subTest(regime=regime, wallet=wallet):
                ledger = fixture(regime)
                hold = reserve(ledger, 1, 'alice', 2)
                before = ledger.accounts, ledger.journal, ledger.reservations, ledger.money_events
                out = payment('out', wallet, 'alice', 1, owner)
                incoming = payment('in', 'alice', wallet, 1)
                calls = (
                    lambda: ledger.transfer(event(2, owner), out),
                    lambda: ledger.transfer(event(2, 1), incoming),
                    lambda: ledger.clear_wave(event(2), (incoming, out)),
                    lambda: reserve(ledger, 2, wallet, 1, owner),
                    lambda: ledger.settle_reserved(event(2, 1), hold.reservation_id, wallet),
                    lambda: ledger.originate(event(2, 3), 'loan3', 'alice-deposit', amount(1),
                                             destination=wallet),
                )
                for operation in calls:
                    with self.assertRaisesRegex(Refusal, 'policy book'):
                        operation()
                    self.assertEqual((ledger.accounts, ledger.journal, ledger.reservations,
                                      ledger.money_events), before)
                ledger.settle_reserved(event(2, 1), hold.reservation_id, 'bob')
                self.assertEqual(ledger.fiscal.reconcile().closing_cash_ticks, 10)
                if ledger.issuer is not None:
                    self.assertEqual(ledger.issuer.reconcile().retained_income_ticks, 0)

    def test_ordinary_fiat_remittance_updates_both_books(self):
        ledger = fixture('F')
        releases = (
            Release('inflation', Period(0), stamp(1, 1), Fraction(1, 50)),
            Release('output_gap', Period(0), stamp(1, 1), Fraction(0)),
        )
        ledger.open_policy_quarter(event(1), releases)
        line = CreditLine('facility', 'plant', amount(100), Fraction(1, 2), amount(50))
        spread = Fraction(11, 10)**4 - Fraction(103, 100)
        ledger.issuer.open_advance(event(2, 9), line, Period(2), spread=spread)
        ledger.issuer.draw_advance(event(3, 3), 'facility', amount(50))
        ledger.issuer.pay_reserve_interest(event(4))
        ledger.open_policy_quarter(event(1, quarter=2), releases)
        ledger.issuer.pay_reserve_interest(event(2, quarter=2))
        paid = ledger.issuer.service_advance(event(3, 3, quarter=2), 'facility')
        self.assertEqual((paid.principal_ticks, paid.coupon_ticks, ledger.stock), (50, 5, 95))
        flow = ledger.issuer.remit(event(4, quarter=2), ledger.fiscal, amount(5))
        self.assertEqual((flow.paid_ticks, ledger.stock, ledger.issuer.reconcile().retained_income_ticks,
                          ledger.fiscal.reconcile().closing_cash_ticks), (5, 95, 0, 15))
        ledger.fiscal.receive_transfer(event(5, quarter=2), 'alice', amount(2))
        self.assertEqual(ledger.fiscal.reconcile().closing_cash_ticks, 17)

    def test_zero_size_t(self):
        ledger = SettlementLedger(regime='T', actors=(Actor(1, 'issuer', Period(0), 'lab'),),
                                  accounts=(), unit=UNIT, as_of=Stamp(Period(0), 0, 0), claims=(),
                                  policies={}, growth=TransferGrowth(1, ()))
        self.assertEqual(ledger.issue_quarter(event(1, 1)).stock_change, 0)
        self.assertEqual((ledger.inventory().accessible_stock, ledger.inventory().transaction_money), (0, 0))


if __name__ == '__main__':
    unittest.main()
