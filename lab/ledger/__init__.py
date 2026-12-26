"""Exact double-entry settlement for one simulation branch."""
from collections import Counter
from dataclasses import dataclass, replace
from threading import RLock

from lab.state import Account, Actor, Amount, Asset, Event, Reservation, Stamp, Unit


BASE = frozenset({"cash", "reserve", "channel", "backing", "inaccessible"})
PAYABLE = frozenset({"cash", "reserve", "channel", "deposit"})
CLAIM_ASSETS = frozenset({"deposit", "custody", "loan"})


class LedgerError(ValueError):
    """The proposed transaction violates a ledger invariant."""


def require(condition, message):
    if not condition:
        raise LedgerError(message)


def lookup(rows, key, kind):
    require(key in rows, f"unknown {kind}: {key}")
    return rows[key]


def index(rows, field):
    keyed = {}
    for row in rows:
        key = getattr(row, field)
        require(key not in keyed, f"duplicate {field}: {key}")
        keyed[key] = row
    return keyed


@dataclass(frozen=True, slots=True)
class Claim:
    claim_id: str
    asset_account: str
    liability_account: str
    backing_account: str | None = None


@dataclass(frozen=True, slots=True)
class Issuance:
    """One preauthorized increment at an exact stamp to a named base account."""

    rule_id: str
    issuer: int
    recipient: str
    amount: Amount
    when: Stamp


@dataclass(frozen=True, slots=True)
class Posting:
    leg_id: int
    account_id: str
    counterparty: int
    amount: Amount
    debit_ticks: int
    credit_ticks: int
    claim_id: str | None


@dataclass(frozen=True, slots=True)
class TitleTransfer:
    asset_id: str
    seller: int
    buyer: int


@dataclass(frozen=True, slots=True)
class JournalEntry:
    event: Event
    postings: tuple[Posting, ...]
    payment_id: str | None = None
    reservation: Reservation | None = None
    reservation_action: str | None = None
    title: TitleTransfer | None = None
    lien: tuple[str, str] | None = None
    released_lien: str | None = None
    issuance_rule: str | None = None


@dataclass(frozen=True, slots=True)
class BalanceSheet:
    unit: Unit
    assets: int
    liabilities: int
    equity: int


@dataclass(frozen=True, slots=True)
class _State:
    accounts: dict[str, Account]
    assets: dict[str, Asset]
    reservations: dict[str, Reservation]
    liens: dict[str, str]
    journal: tuple[JournalEntry, ...]
    event_ids: frozenset[str]
    payment_ids: frozenset[str]
    reservation_ids: frozenset[str]
    issued_rules: frozenset[str]
    stock: dict[Unit, int]
    as_of: Stamp


class Ledger:
    """Own the chart, exact balances and audit journal of one branch.

    The chart and rules are configured once. Commands stage a complete successor
    under the ledger lock and publish it only after validation.
    """

    def __init__(self, *, actors: tuple[Actor, ...], accounts: tuple[Account, ...], as_of: Stamp,
                 assets: tuple[Asset, ...] = (), claims: tuple[Claim, ...] = (),
                 opening: dict[str, int] | None = None, issuance: tuple[Issuance, ...] = ()):
        self._lock = RLock()
        self._actors = index(actors, "actor_id")
        self._claims = index(claims, "claim_id")
        self._rules = index(issuance, "rule_id")
        chart = index(accounts, "account_id")
        title = index(assets, "asset_id")
        units = {}
        for account in chart.values():
            require(not account.account_id.startswith("@"), "reserved internal account prefix")
            require(account.holder in self._actors, "unknown account holder")
            require(account.instrument in BASE | CLAIM_ASSETS | {"liability"}, "unknown instrument")
            require(account.balance.ticks == 0, "use opening allocations for initial balances")
            unit = account.balance.unit
            require(units.setdefault(unit.code, unit) == unit, "inconsistent currency tick scale")
        for asset in title.values():
            require(asset.owner_id in self._actors, "unknown title owner")

        self._asset_claims = index(claims, "asset_account")
        self._liability_claims = index(claims, "liability_account")
        backing_accounts = set()
        for claim in claims:
            asset = lookup(chart, claim.asset_account, "asset account")
            debt = lookup(chart, claim.liability_account, "liability account")
            require(asset.instrument in BASE | CLAIM_ASSETS and debt.instrument == "liability",
                    "invalid claim account sides")
            require(asset.issuer_or_outside == debt.holder and debt.issuer_or_outside == debt.holder
                    and asset.holder != debt.holder, "invalid claim counterparties")
            require(asset.balance.unit == debt.balance.unit and asset.seniority == debt.seniority,
                    "claim currency or seniority mismatch")
            if asset.instrument == "deposit":
                require(self._actors[debt.holder].kind == "bank", "deposit issuer must be a bank")
            if claim.backing_account is not None:
                backing = lookup(chart, claim.backing_account, "backing account")
                require(asset.instrument == "custody" and backing.instrument == "backing"
                        and backing.holder == debt.holder and backing.balance.unit == asset.balance.unit
                        and backing.account_id not in backing_accounts, "invalid segregated backing")
                backing_accounts.add(backing.account_id)
            else:
                require(asset.instrument != "custody", "custody claim needs segregated backing")
        self._base_issuers = {}
        for account in chart.values():
            if account.instrument == "liability":
                require(account.account_id in self._liability_claims, "unpaired liability")
            elif account.instrument in CLAIM_ASSETS or account.issuer_or_outside is not None:
                require(account.account_id in self._asset_claims, "unpaired claim asset")
            if account.instrument in BASE:
                unit = account.balance.unit
                require(self._base_issuers.setdefault(unit, account.issuer_or_outside)
                        == account.issuer_or_outside, "mixed base issuers")
            if account.instrument == "backing":
                require(account.account_id in backing_accounts, "unused custody backing")

        self._reserves = {}
        for account in accounts:
            if account.instrument == "reserve":
                key = account.holder, account.balance.unit
                require(key not in self._reserves, "ambiguous settlement reserve account")
                self._reserves[key] = account.account_id
        for rule in issuance:
            recipient = lookup(chart, rule.recipient, "issuance account")
            require(rule.issuer in self._actors and rule.when > as_of, "invalid issuance authority or time")
            self._positive(rule.amount, recipient)
            require(recipient.instrument in BASE - {"backing"}, "issuance requires a base account")
            issuer = recipient.issuer_or_outside
            require(issuer is None or rule.issuer == issuer, "wrong currency issuer")

        for holder in self._actors:
            for unit in units.values():
                key = self._equity(holder, unit)
                chart[key] = Account(key, holder, Amount(0, unit), instrument="equity")
        self._state = _State(chart, title, {}, {}, (), frozenset(), frozenset(), frozenset(),
                             frozenset(), {}, as_of)
        if opening:
            event = Event("@opening", as_of, "opening", 0, "opening_endowment")
            moves = []
            for key, ticks in sorted(opening.items()):
                account = self.account(key)
                require(account.instrument in BASE - {"backing"}, "opening requires a base account")
                self._positive(Amount(ticks, account.balance.unit), account)
                moves.extend(self._issue_moves(account, ticks, event.actor_id))
            self._commit(event, moves, opening=True)

    @property
    def as_of(self):
        return self._state.as_of

    @property
    def journal(self):
        return self._state.journal

    @property
    def accounts(self):
        return tuple(self._state.accounts.values())

    @property
    def reservations(self):
        return tuple(self._state.reservations.values())

    def account(self, account_id):
        return lookup(self._state.accounts, account_id, "account")

    def asset(self, asset_id):
        return lookup(self._state.assets, asset_id, "asset")

    def lien(self, asset_id):
        self.asset(asset_id)
        return self._state.liens.get(asset_id)

    def stock(self, unit: Unit):
        """Settlement stock, including backing, reserves and inaccessible ticks."""
        return self._state.stock.get(unit, 0)

    def reconcile(self):
        """Return each matched bilateral balance after checking both books and stock."""
        state = self._state
        return self._reconcile(state.accounts, state.stock)

    def balance_sheet(self, holder: int, unit: Unit):
        require(holder in self._actors, "unknown balance sheet holder")
        totals = Counter()
        for account in self.accounts:
            if account.holder == holder and account.balance.unit == unit:
                kind = account.instrument
                totals[kind if kind in {"liability", "equity"} else "asset"] += account.balance.ticks
        return BalanceSheet(unit, totals["asset"], totals["liability"], totals["equity"])

    def reserve(self, event: Event, reservation: Reservation):
        with self._lock:
            account = self.account(reservation.account_id)
            self._payer(event, account)
            self._positive(reservation.amount, account)
            require(account.instrument in PAYABLE, "instrument cannot fund a reservation")
            self._available(account, event.when)
            require(event.when == reservation.opened_at, "reservation opening stamp mismatch")
            require(reservation.reservation_id not in self._state.reservation_ids, "duplicate reservation")
            self._unique_payment(reservation.order_id)
            require(all(hold.order_id != reservation.order_id
                        for hold in self._state.reservations.values()), "payment already reserved")
            return self._commit(event, (), add_hold=reservation)

    def cancel(self, event: Event, reservation_id: str):
        """Release a hold and record a cancellation or failed delivery, including after expiry."""
        with self._lock:
            hold = self._hold(reservation_id)
            if event.actor_id != 0 or event.when < hold.expires_at:
                self._payer(event, self.account(hold.account_id))
            return self._commit(event, (), release_hold=hold)

    def settle(self, event: Event, reservation_id: str, payee: str, *, asset_id: str | None = None,
               fee: tuple[str, Amount] | None = None):
        """Consume the exact hold, including any fee, and optionally transfer title."""
        with self._lock:
            hold = self._hold(reservation_id)
            require(event.when < hold.expires_at, "expired reservation")
            amount = hold.amount
            if fee is not None:
                self._positive(fee[1], self.account(hold.account_id))
                amount = replace(amount, ticks=amount.ticks - fee[1].ticks)
            return self._transfer(event, hold.order_id, hold.account_id, payee, amount, fee,
                                  release_hold=hold, asset_id=asset_id)

    def transfer(self, event: Event, payment_id: str, payer: str, payee: str, amount: Amount,
                 *, fee: tuple[str, Amount] | None = None):
        with self._lock:
            require(all(hold.order_id != payment_id for hold in self._state.reservations.values()),
                    "payment must consume its reservation")
            return self._transfer(event, payment_id, payer, payee, amount, fee)

    def issue(self, event: Event, rule_id: str):
        with self._lock:
            rule = lookup(self._rules, rule_id, "issuance rule")
            require(rule_id not in self._state.issued_rules, "issuance rule already used")
            require(event.actor_id == rule.issuer and event.when == rule.when,
                    "issuance outside approved actor or stamp")
            account = self.account(rule.recipient)
            return self._commit(event, self._issue_moves(account, rule.amount.ticks, rule.issuer),
                                issuance_rule=rule_id)

    def custody(self, event: Event, payment_id: str, claim_id: str, cash_account: str,
                amount: Amount, *, redeem: bool = False):
        """Deposit or redeem segregated base with matched custodian liabilities."""
        with self._lock:
            self._unique_unreserved_payment(payment_id)
            claim = lookup(self._claims, claim_id, "claim")
            asset = self.account(claim.asset_account)
            cash = self.account(cash_account)
            self._payer(event, asset)
            self._positive(amount, asset)
            self._positive(amount, cash)
            require(cash.holder == asset.holder and cash.instrument == "cash"
                    and claim.backing_account is not None, "invalid custody settlement accounts")
            backing = self.account(claim.backing_account)
            ticks = -amount.ticks if redeem else amount.ticks
            moves = [(cash.account_id, -ticks, backing.holder),
                     (asset.account_id, ticks, backing.holder),
                     (backing.account_id, ticks, asset.holder)]
            return self._commit(event, moves, payment_id=payment_id)

    def originate(self, event: Event, claim_id: str, destination: str, amount: Amount,
                  *, funding: str | None = None, collateral: str | None = None):
        """Create a loan against a funded payment or the lender's own bank deposit."""
        with self._lock:
            claim, loan, debt = self._loan_accounts(claim_id)
            payee = self.account(destination)
            self._payer(event, loan)
            self._positive(amount, loan)
            self._positive(amount, payee)
            require(payee.holder == debt.holder, "loan destination must belong to borrower")
            self._unique_unreserved_payment(claim.claim_id)
            lien = None
            if collateral is not None:
                asset = self.asset(collateral)
                require(asset.owner_id == debt.holder, "collateral must belong to borrower")
                require(collateral not in self._state.liens, "collateral already pledged")
                lien = (collateral, claim.claim_id)
            if funding is None:
                require(payee.instrument == "deposit" and payee.issuer_or_outside == loan.holder
                        and self._actors[loan.holder].kind == "bank", "deposit creation requires own bank")
                moves = [(payee.account_id, amount.ticks, loan.holder)]
            else:
                source = self.account(funding)
                require(source.holder == loan.holder, "funding must belong to lender")
                self._funded(source, amount.ticks)
                moves = self._payment_moves(source, payee, amount, event.when, principal=True)
            moves.append((loan.account_id, amount.ticks, debt.holder))
            return self._commit(event, moves, payment_id=claim.claim_id, lien=lien)

    def repay(self, event: Event, payment_id: str, claim_id: str, source: str, amount: Amount,
              *, destination: str | None = None):
        """Repay principal, extinguishing same-bank deposits or paying a funded lender."""
        with self._lock:
            self._unique_unreserved_payment(payment_id)
            _, loan, debt = self._loan_accounts(claim_id)
            payer = self.account(source)
            self._payer(event, payer)
            self._positive(amount, loan)
            self._positive(amount, payer)
            require(payer.holder == debt.holder, "repayment must come from borrower")
            require(amount.ticks <= loan.balance.ticks, "repayment exceeds outstanding principal")
            self._funded(payer, amount.ticks)
            if destination is None:
                require(payer.instrument == "deposit" and payer.issuer_or_outside == loan.holder,
                        "repayment requires a funded lender destination or own bank deposit")
                moves = [(payer.account_id, -amount.ticks, loan.holder)]
            else:
                payee = self.account(destination)
                require(payee.holder == loan.holder, "repayment must go to lender")
                moves = self._payment_moves(payer, payee, amount, event.when, principal=True)
            moves.append((loan.account_id, -amount.ticks, debt.holder))
            return self._commit(event, moves, payment_id=payment_id,
                                release_lien=claim_id if amount.ticks == loan.balance.ticks else None)

    def _loan_accounts(self, claim_id):
        claim = lookup(self._claims, claim_id, "claim")
        loan = self.account(claim.asset_account)
        require(loan.instrument == "loan", "claim is not a loan")
        return claim, loan, self.account(claim.liability_account)

    def _hold(self, reservation_id):
        require(reservation_id in self._state.reservations, "inactive reservation")
        return self._state.reservations[reservation_id]

    def _unique_payment(self, payment_id):
        require(isinstance(payment_id, str) and payment_id.strip(), "payment ID must be nonblank")
        require(payment_id not in self._state.payment_ids, "duplicate payment")

    def _unique_unreserved_payment(self, payment_id):
        self._unique_payment(payment_id)
        require(all(hold.order_id != payment_id for hold in self._state.reservations.values()),
                "payment must consume its reservation")

    @staticmethod
    def _positive(amount, account):
        require(amount.ticks > 0 and amount.unit == account.balance.unit, "invalid amount or currency")

    @staticmethod
    def _payer(event, account):
        require(account.holder == event.actor_id, "event actor does not own account")

    @staticmethod
    def _available(account, when):
        require(account.availability is None or account.availability <= when, "account unavailable")

    @staticmethod
    def _funded(account, ticks, release_hold=None):
        released = 0 if release_hold is None else release_hold.amount.ticks
        require(ticks <= account.balance.ticks - account.restricted_ticks + released,
                f"insufficient available funds: {account.account_id}")

    @staticmethod
    def _equity(holder, unit):
        return f"@equity:{holder}:{unit.code}"

    def _issue_moves(self, account, ticks, authorized_actor):
        unit = account.balance.unit
        issuer = account.issuer_or_outside
        moves = [(account.account_id, ticks, issuer if issuer is not None else authorized_actor),
                 (self._equity(account.holder, unit), ticks,
                  issuer if issuer is not None else authorized_actor)]
        if issuer is not None:
            moves.append((self._equity(issuer, unit), -ticks, account.holder))
        return moves

    def _payment_moves(self, payer, payee, amount, when, *, principal=False):
        for account in (payer, payee):
            self._positive(amount, account)
            self._available(account, when)
            require(account.instrument in PAYABLE, "instrument cannot settle payment")
        require(payer.account_id != payee.account_id, "payment must use distinct accounts")
        ticks = amount.ticks
        moves = [(payer.account_id, -ticks, payee.holder), (payee.account_id, ticks, payer.holder)]
        sender = payer.issuer_or_outside if payer.instrument == "deposit" else None
        receiver = payee.issuer_or_outside if payee.instrument == "deposit" else None
        if sender != receiver:
            if sender is not None:
                reserve = lookup(self._reserves, (sender, amount.unit), "settlement reserve")
                moves.append((reserve, -ticks, receiver if receiver is not None else payee.holder))
            if receiver is not None:
                reserve = lookup(self._reserves, (receiver, amount.unit), "settlement reserve")
                require(payer.account_id != reserve, "own reserve-to-deposit loop cannot settle payment")
                moves.append((reserve, ticks, sender if sender is not None else payer.holder))
        if not principal and payer.holder != payee.holder:
            moves.extend(((self._equity(payer.holder, amount.unit), -ticks, payee.holder),
                          (self._equity(payee.holder, amount.unit), ticks, payer.holder)))
        return moves

    def _transfer(self, event, payment_id, payer, payee, amount, fee, *,
                  release_hold=None, asset_id=None):
        self._unique_payment(payment_id)
        source = self.account(payer)
        target = self.account(payee)
        self._payer(event, source)
        moves = self._payment_moves(source, target, amount, event.when)
        total = amount.ticks
        if fee is not None:
            fee_account, fee_amount = fee
            moves.extend(self._payment_moves(source, self.account(fee_account), fee_amount, event.when))
            total += fee_amount.ticks
        self._funded(source, total, release_hold)
        title = None
        if asset_id is not None:
            require(target.holder == self.asset(asset_id).owner_id, "seller does not own title")
            require(asset_id not in self._state.liens, "title is pledged")
            require(source.holder != target.holder, "title needs distinct seller and buyer")
            title = TitleTransfer(asset_id, target.holder, source.holder)
        return self._commit(event, moves, payment_id=payment_id, release_hold=release_hold, title=title)

    def _commit(self, event, moves, *, payment_id=None, add_hold=None, release_hold=None, title=None,
                lien=None, release_lien=None, opening=False, issuance_rule=None):
        old = self._state
        require(event.event_id not in old.event_ids, "duplicate event")
        require(opening or event.when > old.as_of, "event must advance the ledger stamp")
        if event.actor_id != 0:
            self._active_actor(event.actor_id, event.when)

        accounts = old.accounts.copy()
        reservations = old.reservations.copy()
        hold = add_hold or release_hold
        if hold is not None:
            account = accounts[hold.account_id]
            if add_hold is not None:
                reservations[hold.reservation_id] = hold
                restricted = account.restricted_ticks + hold.amount.ticks
            else:
                del reservations[hold.reservation_id]
                restricted = account.restricted_ticks - hold.amount.ticks
            require(0 <= restricted <= account.balance.ticks, "insufficient funds for reservation")
            accounts[hold.account_id] = replace(account, restricted_ticks=restricted)

        entries = []
        journal_totals = Counter()
        changes = Counter()
        stock_changes = Counter()
        for key, ticks, counterparty in moves:
            account = accounts[key]
            unit = account.balance.unit
            changes[key] += ticks
            if account.instrument in BASE:
                stock_changes[unit] += ticks
            claim = self._asset_claims.get(key)
            if claim is not None:
                entries.append((claim.liability_account, ticks, account.holder, claim.claim_id))
                counterparty = accounts[claim.liability_account].holder
            entries.append((key, ticks, counterparty, None if claim is None else claim.claim_id))
        postings = []
        for key, ticks, counterparty, claim_id in entries:
            account = accounts[key]
            self._available(account, event.when)
            self._active_actor(account.holder, event.when)
            if key in self._liability_claims:
                changes[key] += ticks
            unit = account.balance.unit
            debit = -ticks if account.instrument in {"liability", "equity"} else ticks
            journal_totals[account.holder, unit] += debit
            postings.append(Posting(len(postings) + 1, key, counterparty, Amount(abs(ticks), unit),
                                    max(0, debit), max(0, -debit), claim_id))
        require(not any(journal_totals.values()), "unbalanced journal by entity and currency")

        stock = old.stock.copy()
        if opening or issuance_rule is not None:
            for unit, ticks in stock_changes.items():
                stock[unit] = stock.get(unit, 0) + ticks
        else:
            require(not any(stock_changes.values()), "base money creation outside issuer rule")
        for key, delta in changes.items():
            account = accounts[key]
            balance = account.balance.ticks + delta
            require(account.instrument == "equity" or balance >= account.restricted_ticks,
                    f"insufficient available funds or claim balance: {key}")
            accounts[key] = replace(account, balance=replace(account.balance, ticks=balance))
        self._reconcile(accounts, stock)

        assets = old.assets
        if title is not None:
            assets = old.assets.copy()
            assets[title.asset_id] = replace(assets[title.asset_id], owner_id=title.buyer)
        liens = old.liens
        if lien is not None:
            assets_key, claim_id = lien
            liens = {**liens, assets_key: claim_id}
        if release_lien is not None:
            liens = {asset_id: claim for asset_id, claim in liens.items() if claim != release_lien}
        entry = JournalEntry(event, tuple(postings), payment_id,
                             hold, ("hold" if add_hold else "release") if hold else None,
                             title, lien, release_lien, issuance_rule)
        self._state = _State(
            accounts, assets, reservations, liens, (*old.journal, entry),
            old.event_ids | {event.event_id},
            old.payment_ids | {payment_id} if payment_id is not None else old.payment_ids,
            old.reservation_ids | {add_hold.reservation_id} if add_hold else old.reservation_ids,
            old.issued_rules | {issuance_rule} if issuance_rule is not None else old.issued_rules,
            stock, event.when,
        )
        return entry

    def _active_actor(self, actor_id, when):
        actor = lookup(self._actors, actor_id, "actor")
        require(actor.birth <= when.period and (actor.exit is None or when.period <= actor.exit),
                "event outside actor lifetime")

    def _reconcile(self, accounts, stock):
        matched = {}
        for claim in self._claims.values():
            asset = accounts[claim.asset_account].balance
            liability = accounts[claim.liability_account].balance
            require(asset == liability, f"unmatched claim: {claim.claim_id}")
            if claim.backing_account is not None:
                require(accounts[claim.backing_account].balance == asset,
                        f"unfunded custody claim: {claim.claim_id}")
            matched[claim.claim_id] = asset.ticks
        actual_stock = Counter()
        for account in accounts.values():
            if account.instrument in BASE:
                actual_stock[account.balance.unit] += account.balance.ticks
        require(all(actual_stock[unit] == stock.get(unit, 0) for unit in actual_stock.keys() | stock.keys()),
                "unreconciled settlement stock")
        return matched
