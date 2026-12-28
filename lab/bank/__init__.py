"""Deposit-bank accounting and deterministic settlement for one branch and currency."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.ledger import BASE, CLAIM_ASSETS, PAYABLE, BalanceSheet, Claim, Posting
from lab.state import Account, Actor, Amount, Asset, Event, Stamp, Unit


class Refusal(ValueError):
    """A proposal failed validation before committing any postings."""


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def indexed(records, field):
    result = {getattr(record, field): record for record in records}
    require(len(result) == len(records), f'duplicate {field}')
    return result


@dataclass(frozen=True, slots=True)
class BankPolicy:
    capital_floor: Fraction = Fraction(1, 10)
    reserve_floor: Fraction = Fraction(1, 5)

    def __post_init__(self):
        for ratio in (self.capital_floor, self.reserve_floor):
            require(type(ratio) in (Fraction, int) and 0 <= ratio <= 1, 'invalid policy ratio')


@dataclass(frozen=True, slots=True)
class BankBalance:
    reserves: int
    loans: int
    allowance: int
    deposits: int
    other_liabilities: int
    equity: int


@dataclass(frozen=True, slots=True)
class Payment:
    payment_id: str
    actor_id: int
    source: str
    destination: str
    amount: Amount
    priority: int = 0


@dataclass(frozen=True, slots=True)
class Settlement:
    payment: Payment
    paid_ticks: int
    reason: str

    @property
    def unpaid_ticks(self):
        return self.payment.amount.ticks - self.paid_ticks


@dataclass(frozen=True, slots=True)
class CreditLine:
    claim_id: str
    collateral: str
    value: Amount
    haircut: Fraction
    limit: Amount
    funding: str | None = None


@dataclass(frozen=True, slots=True)
class Entry:
    event: Event
    postings: tuple[Posting, ...]
    stock_change: int = 0
    settlements: tuple[Settlement, ...] = ()
    lien: tuple[str, str] | None = None
    released_lien: str | None = None


class BankLedger:
    """Serial accounting reference. Each command commits one strictly ordered event."""

    def __init__(self, *, actors: tuple[Actor, ...], accounts: tuple[Account, ...],
                 claims: tuple[Claim, ...], unit: Unit, as_of: Stamp,
                 policies: dict[int, BankPolicy], assets: tuple[Asset, ...] = (),
                 opening_liens: dict[str, str] | None = None, central_bank: int | None = None,
                 workout_claim_ids: dict[int, str] | None = None):
        self._actors = indexed(actors, 'actor_id')
        self._claims = indexed(claims, 'claim_id')
        self._assets = indexed(assets, 'asset_id')
        self._policies = dict(policies)
        self._unit = unit
        self._central = central_bank
        self._as_of = as_of
        self._journal = []
        self._payment_ids = set()
        self._event_ids = set()
        self._lines = {}
        self._liens = dict(opening_liens or {})
        self._accounts = indexed(accounts, 'account_id')
        self._pairs = indexed(claims, 'asset_account')
        self._debts = indexed(claims, 'liability_account')
        self._reserves = {}
        self._opening_claims = set()
        self._allowances = {}
        self._workout_claim_ids = dict(workout_claim_ids or {})
        require(len(set(self._workout_claim_ids.values())) == len(self._workout_claim_ids),
                'duplicate workout claim mapping')
        for bank in self._policies:
            require(bank in self._actors and self._actors[bank].kind == 'bank', 'invalid deposit bank')
        for asset in assets:
            require(asset.owner_id in self._actors, 'unknown title owner')
        for account in accounts:
            require(account.account_id and not account.account_id.startswith('@')
                    and account.holder in self._actors, 'invalid account id or holder')
            require(account.balance.unit == unit and account.balance.ticks >= 0, 'invalid opening amount')
            kind = account.instrument
            require(kind in BASE | CLAIM_ASSETS | {'liability'}, 'invalid opening instrument')
            if kind == 'liability':
                require(account.account_id in self._debts, 'unpaired liability')
            elif kind in CLAIM_ASSETS or account.issuer_or_outside is not None:
                require(account.account_id in self._pairs, 'unpaired claim asset')
            if kind == 'reserve':
                require(account.holder in policies and account.holder not in self._reserves,
                        'invalid reserve ownership')
                self._reserves[account.holder] = account.account_id
        require(self._reserves.keys() == policies.keys(), 'missing bank reserve')
        issuers = {a.issuer_or_outside for a in accounts if a.instrument in BASE}
        require(len(issuers) <= 1, 'mixed base issuers')
        require(central_bank is None or (issuers == {central_bank} and central_bank in self._actors
                                        and central_bank not in policies), 'wrong currency issuer')
        seen_backing = set()
        for claim in claims:
            asset, debt = self._sides(claim.claim_id)
            require(asset.instrument in BASE | CLAIM_ASSETS and debt.instrument == 'liability'
                    and asset.issuer_or_outside == debt.holder == debt.issuer_or_outside
                    and asset.holder != debt.holder and asset.seniority == debt.seniority,
                    'invalid claim counterparties')
            if asset.instrument == 'deposit':
                require(debt.holder in policies, 'deposit issuer must be a bank')
            if asset.balance.ticks and asset.instrument == 'loan':
                self._opening_claims.add(claim.claim_id)
            if asset.instrument == 'custody':
                backing = self.account(claim.backing_account)
                require(backing.instrument == 'backing' and backing.holder == debt.holder
                        and backing.account_id not in seen_backing, 'invalid custody backing')
                seen_backing.add(backing.account_id)
            else:
                require(claim.backing_account is None, 'invalid backing claim')
        require(seen_backing == {a.account_id for a in accounts if a.instrument == 'backing'},
                'unused custody backing')
        require(len(set(self._liens.values())) == len(self._liens), 'duplicate opening loan lien')
        for asset_id, claim_id in self._liens.items():
            loan, debt = self._loan(claim_id)
            self._check_collateral(asset_id, debt.holder)
            require(loan.balance.ticks > 0, 'empty opening secured claim')
        for workout_id, claim_id in self._workout_claim_ids.items():
            require(type(workout_id) is int and workout_id > 0, 'invalid workout claim id')
            self._loan(claim_id)
        for actor in sorted(self._actors):
            key = self._equity_key(actor)
            self._accounts[key] = Account(key, actor, Amount(0, unit), instrument='equity')
        for loan in sorted(self._claims):
            asset, _ = self._sides(loan)
            if asset.instrument == 'loan':
                key = f'@allowance:{loan}'
                self._allowances[loan] = key
                self._accounts[key] = Account(key, asset.holder, Amount(0, unit), instrument='allowance')
        opening = Counter({a.account_id: a.balance.ticks for a in accounts if a.balance.ticks})
        self._accounts.update({a.account_id: replace(a, balance=Amount(0, unit), restricted_ticks=0)
                               for a in accounts})
        self._stock = 0
        self._commit(Event('@opening', as_of, 'opening', 0, 'opening_balances'), opening,
                     stock_change=sum(opening[a.account_id] for a in accounts if a.instrument in BASE),
                     opening=True)
        for a in accounts:
            self._accounts[a.account_id] = a

    @property
    def unit(self):
        return self._unit

    @property
    def as_of(self):
        return self._as_of

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def accounts(self):
        return tuple(self._accounts[key] for key in sorted(self._accounts))

    @property
    def stock(self):
        return self._stock

    def account(self, account_id):
        require(account_id in self._accounts, f'unknown account: {account_id}')
        return self._accounts[account_id]

    def lien(self, asset_id):
        return self._liens.get(asset_id)

    def reconcile(self):
        return self._reconcile(self._accounts, self._stock)

    @staticmethod
    def _equity_key(actor):
        return f'@equity:{actor}'

    def _sides(self, claim_id):
        require(claim_id in self._claims, f'unknown claim: {claim_id}')
        claim = self._claims[claim_id]
        return self.account(claim.asset_account), self.account(claim.liability_account)

    def _loan(self, claim_id):
        asset, debt = self._sides(claim_id)
        require(asset.instrument == 'loan', 'claim is not a loan')
        return asset, debt

    def _amount(self, amount, *, zero=False):
        require(isinstance(amount, Amount) and amount.unit == self._unit and amount.ticks >= int(not zero),
                'invalid amount or currency')
        return amount.ticks

    def _position(self, account, changes):
        return account.balance.ticks + changes.get(account.account_id, 0)

    @staticmethod
    def _sign(account):
        return -1 if account.instrument in {'liability', 'equity', 'allowance'} else 1

    def balance_sheet(self, holder):
        require(holder in self._actors, 'unknown balance sheet holder')
        totals = Counter()
        for account in self._accounts.values():
            if account.holder == holder:
                totals[account.instrument] += account.balance.ticks
        equity = totals.pop('equity')
        liabilities = totals.pop('liability', 0)
        allowance = totals.pop('allowance', 0)
        return BalanceSheet(self._unit, sum(totals.values()) - allowance, liabilities, equity)

    def bank_balance(self, bank):
        return self._bank_balance(bank, {})

    def _bank_balance(self, bank, changes):
        require(bank in self._policies, 'unknown bank')
        totals = Counter()
        equity = 0
        for key, a in self._accounts.items():
            if a.holder != bank or a.instrument == 'equity':
                continue
            kind = a.instrument
            if kind == 'liability':
                asset = self.account(self._debts[key].asset_account)
                kind = 'deposit_liability' if asset.instrument == 'deposit' else 'other_liability'
            ticks = self._position(a, changes)
            totals[kind] += ticks
            equity += ticks * self._sign(a)
        return BankBalance(totals['reserve'], totals['loan'], totals['allowance'],
                           totals['deposit_liability'], totals['other_liability'], equity)

    def _check_floors(self, bank, changes, when):
        sheet = self._bank_balance(bank, changes)
        policy = self._policies[bank]
        reserve = self.account(self._reserves[bank])
        available = self._capacity(reserve, when, changes)
        require(available >= policy.reserve_floor * sheet.deposits, 'reserve_floor')
        require(sheet.equity >= policy.capital_floor * (sheet.loans - sheet.allowance), 'capital_floor')

    def _move(self, changes, account, ticks):
        changes[account.account_id] += ticks
        claim = self._pairs.get(account.account_id)
        if claim is not None:
            changes[claim.liability_account] += ticks

    def _account_funds(self, account, changes):
        funds = self._position(account, changes) - account.restricted_ticks
        pair = self._pairs.get(account.account_id)
        if pair is not None:
            # The two sides describe the same claim. A hold on either binds once.
            debt = self.account(pair.liability_account)
            funds = min(funds, self._position(debt, changes) - debt.restricted_ticks)
        return funds

    def _capacity(self, account, when, changes):
        # An unreleased account contributes nothing to a funding plan.
        # Actual payment instructions still undergo strict validation.
        try:
            self._available(account, when)
        except Refusal:
            return 0
        return self._account_funds(account, changes)

    def spendable_ticks(self, account_id, when: Stamp):
        """Dated cash capacity for budgeting, before any proposed movements."""
        account = self.account(account_id)
        require(account.instrument in PAYABLE, 'instrument cannot settle payment')
        return self._capacity(account, when, {})

    def _active(self, actor_id, when):
        require(actor_id in self._actors, 'unknown actor')
        actor = self._actors[actor_id]
        require(actor.birth <= when.period and (actor.exit is None or when.period <= actor.exit),
                'event outside actor lifetime')

    def _available(self, account, when):
        self._active(account.holder, when)
        require(account.availability is None or account.availability <= when, 'account unavailable')
        claim = self._pairs.get(account.account_id)
        if claim is not None:
            liability = self.account(claim.liability_account)
            self._active(liability.holder, when)
            require(liability.availability is None or liability.availability <= when, 'paired liability unavailable')

    def _payment(self, payment, when):
        require(isinstance(payment.payment_id, str) and payment.payment_id.strip()
                and type(payment.priority) is int and payment.priority >= 0, 'invalid payment identity or priority')
        require(payment.payment_id not in self._payment_ids, 'duplicate payment')
        payer, payee = self.account(payment.source), self.account(payment.destination)
        require(payer.holder == payment.actor_id, 'payment actor does not own source')
        self._validate_payment_accounts(payer, payee, when)
        return payer, payee, self._amount(payment.amount)

    def _validate_payment_accounts(self, payer, payee, when):
        require(payer.account_id != payee.account_id, 'payment must use distinct accounts')
        for account in (payer, payee):
            require(account.instrument in PAYABLE, 'instrument cannot settle payment')
            self._available(account, when)
        require(not (payer.instrument == 'reserve' and payee.instrument == 'deposit'
                     and payer.holder == payee.issuer_or_outside), 'own reserve-to-deposit payment loop')
        require(not (payee.instrument == 'reserve' and payer.instrument == 'deposit'
                     and payee.holder == payer.issuer_or_outside), 'own deposit-to-reserve payment loop')

    @staticmethod
    def _deposit_bank(account):
        return account.issuer_or_outside if account.instrument == 'deposit' else None

    def _reserve_moves(self, payer, payee):
        sender, receiver = self._deposit_bank(payer), self._deposit_bank(payee)
        if sender == receiver:
            return ()
        return tuple((self.account(self._reserves[bank]), sign)
                     for bank, sign in ((sender, -1), (receiver, 1)) if bank is not None)

    def _pay(self, changes, payer, payee, ticks):
        self._move(changes, payer, -ticks)
        self._move(changes, payee, ticks)
        for account, sign in self._reserve_moves(payer, payee):
            self._move(changes, account, sign * ticks)

    def transfer(self, event: Event, payment: Payment):
        require(event.actor_id == payment.actor_id, 'payment requires source authority')
        payer, payee, ticks = self._payment(payment, event.when)
        require(self._account_funds(payer, {}) >= ticks, 'insufficient available payment funds')
        changes = Counter()
        self._pay(changes, payer, payee, ticks)
        return self._commit(event, changes, settlements=(Settlement(payment, ticks, 'settled'),))

    def clear_wave(self, event: Event, payments: tuple[Payment, ...]):
        """Clear internal deposits first, then net prefunded orders or use priority fallback."""
        require(event.actor_id == 0, 'clearing wave requires clearing authority')
        ids = {p.payment_id for p in payments}
        require(len(ids) == len(payments), 'duplicate wave payment')
        internal, external = [], []
        for payment in sorted(payments, key=lambda p: (p.priority, p.payment_id)):
            payer, payee, ticks = self._payment(payment, event.when)
            same_bank = self._deposit_bank(payer) is not None and self._deposit_bank(payer) == self._deposit_bank(payee)
            (internal if same_bank else external).append((payment, payer, payee, ticks))
        changes = Counter()
        result = []
        for payment, payer, payee, ticks in internal:
            result.append(self._priority_payment(changes, payment, payer, payee, ticks))
        net = changes.copy()
        outgoing = Counter()
        for _, payer, payee, ticks in external:
            outgoing[payer.account_id] += ticks
            self._pay(net, payer, payee, ticks)
        if (all(self._account_funds(self.account(key), changes) >= amount for key, amount in outgoing.items())
                and all(self._account_funds(self.account(key), net) >= 0 for key in net)):
            changes = net
            result.extend(Settlement(payment, ticks, 'settled') for payment, _, _, ticks in external)
        else:
            for payment, payer, payee, ticks in external:
                result.append(self._priority_payment(changes, payment, payer, payee, ticks))
        return self._commit(event, changes, settlements=tuple(result))

    def _priority_payment(self, changes, payment, payer, payee, ticks):
        customer_limit = self._account_funds(payer, changes)
        limits = [self._account_funds(account, changes) for account, sign in self._reserve_moves(payer, payee)
                  if sign < 0]
        paid = min(ticks, customer_limit, *limits)
        if paid:
            self._pay(changes, payer, payee, paid)
        if paid == ticks:
            reason = 'settled'
        else:
            reason = 'insufficient_payment_funds' if paid == customer_limit else 'insufficient_reserves'
        return Settlement(payment, paid, reason)

    def _check_collateral(self, collateral, owner):
        require(collateral in self._assets and self._assets[collateral].owner_id == owner,
                'collateral must belong to obligor')

    def originate(self, event: Event, claim_id: str, deposit: str, amount: Amount, *,
                  destination: str | None = None, collateral: str | None = None):
        loan, debt = self._loan(claim_id)
        payee = self.account(deposit)
        bank = loan.holder
        ticks = self._amount(amount)
        require(event.actor_id == bank and bank in self._policies, 'wrong originating bank')
        require(claim_id not in self._opening_claims and claim_id not in self._lines, 'loan already originated')
        require(payee.holder == debt.holder and self._deposit_bank(payee) == bank,
                'origination needs borrower deposit at lender')
        self._available(payee, event.when)
        if collateral is not None:
            self._check_collateral(collateral, debt.holder)
            require(collateral not in self._liens, 'collateral already pledged')
        changes = Counter()
        self._move(changes, loan, ticks)
        self._move(changes, payee, ticks)
        if destination is not None:
            target = self.account(destination)
            self._validate_payment_accounts(payee, target, event.when)
            self._pay(changes, payee, target, ticks)
        self._check_floors(bank, changes, event.when)
        entry = self._commit(event, changes, lien=(collateral, claim_id) if collateral is not None else None)
        self._opening_claims.add(claim_id)
        return entry

    def repay(self, event: Event, claim_id: str, source: str, principal: Amount, *, interest: Amount | None = None):
        loan, debt = self._loan(claim_id)
        payer = self.account(source)
        ticks = self._amount(principal, zero=True)
        coupon = 0 if interest is None else self._amount(interest, zero=True)
        require(event.actor_id == debt.holder == payer.holder, 'repayment requires borrower funds')
        require(claim_id not in self._lines and loan.holder in self._reserves, 'use the facility repayment path')
        require(ticks + coupon > 0 and ticks <= loan.balance.ticks and loan.balance.ticks > 0, 'invalid repayment amount')
        return self._reduce_loan(event, claim_id, ticks, 0, payer, coupon)

    def set_allowance(self, event: Event, claim_id: str, amount: Amount):
        loan, _ = self._loan(claim_id)
        key = self._allowances[claim_id]
        ticks = self._amount(amount, zero=True)
        require(event.actor_id == loan.holder and claim_id not in self._lines
                and ticks <= loan.balance.ticks, 'invalid allowance')
        return self._commit(event, Counter({key: ticks - self.account(key).balance.ticks}))

    def charge_off(self, event: Event, claim_id: str, amount: Amount):
        loan, _ = self._loan(claim_id)
        ticks = self._amount(amount)
        require(event.actor_id == loan.holder and claim_id not in self._lines
                and ticks <= loan.balance.ticks, 'invalid charge-off')
        return self._reduce_loan(event, claim_id, 0, ticks)

    def apply_workout(self, event: Event, claim_id: str, movement, *, source: str | None = None):
        """Post D02 recovery from named cleared proceeds and any legal discharge together."""
        loan, _ = self._loan(claim_id)
        require(event.actor_id == 0 and loan.holder == movement.before.creditor_id == movement.after.creditor_id
                and movement.before.claim_id == movement.after.claim_id
                and self._workout_claim_ids.get(movement.before.claim_id) == claim_id
                and claim_id not in self._lines,
                'workout lender or authority mismatch')
        allowance = self.account(self._allowances[claim_id]).balance.ticks
        paid, loss = movement.paid_ticks, movement.loss_ticks
        require(movement.before.balance_ticks == loan.balance.ticks and movement.before.allowance_ticks == allowance
                and type(paid) is int and type(loss) is int and min(paid, loss) >= 0
                and paid + loss + movement.after.balance_ticks == loan.balance.ticks
                and 0 <= movement.allowance_used_ticks <= loss
                and 0 <= movement.allowance_released_ticks
                and movement.after.allowance_ticks + movement.allowance_used_ticks
                + movement.allowance_released_ticks == allowance, 'workout movement does not reconcile')
        require(paid == 0 or source is not None, 'workout recovery must be funded')
        payer = self.account(source) if source is not None else None
        require(payer is None or event.subject_id == payer.account_id, 'workout clearing source not authorized')
        return self._reduce_loan(event, claim_id, paid, loss, payer,
                                 allowance_after=movement.after.allowance_ticks)

    def _reduce_loan(self, event, claim_id, paid, loss, payer=None, coupon=0, *, allowance_after=None):
        loan, _ = self._loan(claim_id)
        changes = Counter()
        if paid + coupon:
            require(self._account_funds(payer, {}) >= paid + coupon, 'insufficient repayment funds')
            self._available(payer, event.when)
            if self._deposit_bank(payer) == loan.holder:
                self._move(changes, payer, -(paid + coupon))
            else:
                target = self.account(self._reserves[loan.holder])
                self._validate_payment_accounts(payer, target, event.when)
                self._pay(changes, payer, target, paid + coupon)
        self._move(changes, loan, -(paid + loss))
        balance = loan.balance.ticks - paid - loss
        key = self._allowances[claim_id]
        opening = self.account(key).balance.ticks
        remaining = min(opening - min(opening, loss), balance) if allowance_after is None else allowance_after
        changes[key] = remaining - opening
        return self._commit(event, changes, release=claim_id if balance == 0 else None)

    def open_line(self, event: Event, line: CreditLine):
        """Pledge exclusive collateral. A funded line draws from a named account."""
        asset, debt = self._loan(line.claim_id)
        require(event.actor_id == asset.holder and debt.holder in self._reserves,
                'invalid facility parties')
        require(line.claim_id not in self._opening_claims and line.claim_id not in self._lines,
                'facility claim already used')
        self._check_collateral(line.collateral, debt.holder)
        require(line.collateral not in self._liens, 'collateral already pledged')
        value, limit = self._amount(line.value), self._amount(line.limit)
        require(type(line.haircut) in (int, Fraction) and 0 <= line.haircut <= 1
                and limit <= value * (1 - line.haircut), 'line exceeds collateral after haircut')
        if line.funding is None:
            require(self._central is not None and asset.holder == self._central, 'issuer cannot create reserves')
        else:
            payer = self.account(line.funding)
            require(payer.holder == asset.holder and payer.instrument in {'cash', 'reserve'}, 'invalid line funding')
            self._available(payer, event.when)
        entry = self._commit(event, Counter(), lien=(line.collateral, line.claim_id))
        self._lines[line.claim_id] = line
        return entry

    def draw_line(self, event: Event, claim_id: str, amount: Amount):
        line = self._facility(claim_id)
        loan, debt = self._loan(claim_id)
        ticks = self._amount(amount)
        require(event.actor_id == debt.holder, 'facility draw requires borrower authority')
        require(loan.balance.ticks + ticks <= line.limit.ticks, 'facility limit exceeded')
        reserve = self.account(self._reserves[debt.holder])
        changes = Counter()
        self._move(changes, loan, ticks)
        if line.funding is not None:
            self._move(changes, self.account(line.funding), -ticks)
        self._move(changes, reserve, ticks)
        if loan.holder in self._policies:
            self._check_floors(loan.holder, changes, event.when)
        return self._commit(event, changes, stock_change=ticks if line.funding is None else 0)

    def repay_line(self, event: Event, claim_id: str, principal: Amount, *, interest: Amount | None = None):
        line = self._facility(claim_id)
        loan, debt = self._loan(claim_id)
        ticks = self._amount(principal, zero=True)
        coupon = 0 if interest is None else self._amount(interest, zero=True)
        require(event.actor_id == debt.holder and ticks <= loan.balance.ticks
                and ticks + coupon > 0 and loan.balance.ticks > 0, 'invalid facility repayment')
        changes = Counter()
        self._move(changes, self.account(self._reserves[debt.holder]), -(ticks + coupon))
        self._move(changes, loan, -ticks)
        if line.funding is not None:
            self._move(changes, self.account(line.funding), ticks + coupon)
        return self._commit(event, changes, stock_change=-(ticks + coupon) if line.funding is None else 0)

    def close_line(self, event: Event, claim_id: str):
        self._facility(claim_id)
        loan, debt = self._loan(claim_id)
        require(event.actor_id in {loan.holder, debt.holder} and loan.balance.ticks == 0,
                'cannot close funded facility')
        entry = self._commit(event, Counter(), release=claim_id)
        del self._lines[claim_id]
        self._opening_claims.add(claim_id)
        return entry

    def _facility(self, claim_id):
        require(claim_id in self._lines, 'unknown facility')
        return self._lines[claim_id]

    def _commit(self, event, changes, *, settlements=(), stock_change=0, lien=None, release=None,
                opening=False):
        require(event.event_id and event.event_id not in self._event_ids, 'duplicate or missing event')
        require(opening or event.when > self._as_of, 'event must advance the ledger stamp')
        if event.actor_id:
            self._active(event.actor_id, event.when)
        candidate = self._accounts.copy()
        equity_changes = Counter()
        for key, delta in changes.items():
            prior = self.account(key)
            if delta:
                if not opening:
                    self._available(prior, event.when)
                equity_changes[prior.holder] += delta * self._sign(prior)
        for owner, delta in equity_changes.items():
            changes[self._equity_key(owner)] += delta
        postings = []
        stock = self._stock + stock_change
        for key, delta in sorted(changes.items()):
            if not delta:
                continue
            prior = self.account(key)
            ticks = prior.balance.ticks + delta
            require(prior.instrument == 'equity' or ticks >= prior.restricted_ticks,
                    f'insufficient available funds or claim balance: {key}')
            candidate[key] = replace(prior, balance=Amount(ticks, self._unit))
            claim = self._pairs.get(key) or self._debts.get(key)
            counterparty = event.actor_id
            if claim is not None:
                opposite = claim.asset_account if key == claim.liability_account else claim.liability_account
                counterparty = self.account(opposite).holder
            debit = delta * self._sign(prior)
            postings.append(Posting(len(postings) + 1, key, counterparty, Amount(abs(delta), self._unit),
                                    max(0, debit), max(0, -debit), claim.claim_id if claim else None))
        self._reconcile(candidate, stock)
        entry = Entry(event, tuple(postings), stock_change, settlements, lien, release)
        self._accounts = candidate
        self._stock = stock
        self._as_of = event.when
        self._journal.append(entry)
        self._event_ids.add(event.event_id)
        self._payment_ids.update(row.payment.payment_id for row in settlements)
        if lien is not None:
            self._liens[lien[0]] = lien[1]
        if release is not None:
            self._liens = {asset: claim for asset, claim in self._liens.items() if claim != release}
        return entry

    def _reconcile(self, accounts, stock):
        matches = {}
        for claim in self._claims.values():
            asset, debt = accounts[claim.asset_account], accounts[claim.liability_account]
            require(asset.balance == debt.balance, f'unmatched bilateral claim: {claim.claim_id}')
            if claim.backing_account is not None:
                require(accounts[claim.backing_account].balance == asset.balance, 'unfunded custody claim')
            if asset.instrument == 'loan':
                require(accounts[self._allowances[claim.claim_id]].balance.ticks <= asset.balance.ticks,
                        'allowance exceeds gross claim')
            matches[claim.claim_id] = asset.balance.ticks
        require(stock >= 0 and sum(a.balance.ticks for a in accounts.values() if a.instrument in BASE) == stock,
                'unreconciled monetary stock')
        residual = Counter()
        for a in accounts.values():
            residual[a.holder] += a.balance.ticks * self._sign(a)
        require(not any(residual.values()), 'unbalanced financial books')
        return matches
