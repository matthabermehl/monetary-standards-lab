"""F03 settlement regimes sharing one E03 ledger per branch."""
from collections import Counter
from dataclasses import dataclass, replace

from lab.bank import BankLedger, Payment, Settlement, require
from lab.ledger import BASE, PAYABLE
from lab.policy import FiscalBook, IssuerBook
from lab.resolution import clear_run, resolve_wave
from lab.state import Amount, Event, Reservation, Unit

from .rules import EmergencyFund, FiatPolicy, SubsidySchedule, TransferGrowth

__all__ = [
    'EmergencyFund', 'FiatPolicy', 'Inventory', 'Location', 'MoneyEvent',
    'SettlementLedger', 'SubsidySchedule', 'TransferGrowth',
]


@dataclass(frozen=True, slots=True)
class Location:
    account_id: str
    owner: int
    bucket: str
    ticks: int
    accessible_ticks: int


@dataclass(frozen=True, slots=True)
class Inventory:
    unit: Unit
    locations: tuple[Location, ...]
    transaction_balances: tuple[tuple[str, int], ...]

    @property
    def stock(self):
        return sum(row.ticks for row in self.locations)

    @property
    def accessible_stock(self):
        return sum(row.accessible_ticks for row in self.locations)

    @property
    def transaction_money(self):
        return sum(ticks for _, ticks in self.transaction_balances)


@dataclass(frozen=True, slots=True)
class MoneyEvent:
    event: Event
    category: str
    reference: str | None = None
    reservation: Reservation | None = None
    fee_ticks: int = 0
    first_height: int | None = None
    blocks: int | None = None
    issued_by_account: tuple[tuple[str, int], ...] = ()
    resources: tuple[Amount, ...] = ()


class _FiscalBook(FiscalBook):
    """Authorize treasury payments only while recording the matching fiscal flow."""

    def collect_taxes(self, event, wages, rule, releases=()):
        return self.ledger._run_policy(super().collect_taxes, event, wages, rule, releases)

    def receive_transfer(self, event, source, amount):
        return self.ledger._run_policy(super().receive_transfer, event, source, amount)

    def auction(self, event, target, maturity, bids, *, max_coupon):
        return self.ledger._run_policy(super().auction, event, target, maturity, bids, max_coupon=max_coupon)

    def service(self, event, bills=()):
        bills = tuple(bills)
        require(all(self.ledger.account(bill.destination).instrument != 'reserve' for bill in bills),
                'public bills cannot directly fund bank reserves')
        return self.ledger._run_policy(super().service, event, bills)


class _FiatBook(IssuerBook):
    """Give the existing issuer book exclusive authority for fiat operations."""

    def __init__(self, ledger, policy):
        self._rule = policy.rule
        super().__init__(ledger, issuer=policy.issuer, remittance_source=policy.remittance_source,
                         reserve_funding=dict(policy.reserve_funding), initial_rate=policy.initial_rate)

    def open_quarter(self, event, rule, releases):
        require(rule == self._rule, 'fiat rule differs from the branch policy')
        return super().open_quarter(event, rule, releases)

    def pay_reserve_interest(self, event):
        return self.ledger._run_policy(super().pay_reserve_interest, event)

    def open_advance(self, event, line, maturity, *, spread):
        return self.ledger._run_policy(super().open_advance, event, line, maturity, spread=spread)

    def draw_advance(self, event, claim_id, amount):
        return self.ledger._run_policy(super().draw_advance, event, claim_id, amount)

    def service_advance(self, event, claim_id, principal=None):
        return self.ledger._run_policy(super().service_advance, event, claim_id, principal)

    def close_advance(self, event, claim_id):
        return self.ledger._run_policy(super().close_advance, event, claim_id)

    def remit(self, event, fiscal, amount):
        require(fiscal is not None and fiscal is self.ledger.fiscal, 'remittance requires the branch fiscal policy book')
        return self.ledger._run_policy(super().remit, event, fiscal, amount)


class SettlementLedger(BankLedger):
    """One serial ledger; all monetary movement uses the E03 posting boundary."""

    def __init__(self, *, regime: str, actors, accounts, claims, unit, as_of, policies,
                 assets=(), opening_liens=None, workout_claim_ids=None, channels=(),
                 collector=None, fee_resources=(), block_resources=(), subsidy=None,
                 growth=None, fiat=None, treasury_cash=None, emergency=None):
        require(regime in {'F', 'B', 'K', 'S', 'P', 'T'}, 'unknown settlement regime')
        require((regime == 'S') == isinstance(subsidy, SubsidySchedule)
                and (regime == 'T') == isinstance(growth, TransferGrowth)
                and (regime in {'F', 'P'}) == isinstance(fiat, FiatPolicy)
                and (subsidy is None or isinstance(subsidy, SubsidySchedule))
                and (growth is None or isinstance(growth, TransferGrowth))
                and (fiat is None or isinstance(fiat, FiatPolicy)), 'wrong rule for settlement regime')
        require((fiat is None and all(row.issuer_or_outside is None
                                     for row in accounts if row.instrument in BASE))
                or (fiat is not None and (fiat.rule.inflation_target < 0) == (regime == 'P')),
                'wrong base issuer or fiat target for regime')
        self._regime = regime
        self._holds = {}
        self._hold_ids = set()
        self._held_orders = set()
        self._money_events = []
        self._emergency = emergency
        self._support_used = 0
        self._policy_command = None
        self._fee_resources = self._resource_inputs(fee_resources)
        self._block_resources = self._resource_inputs(block_resources)
        super().__init__(actors=actors, accounts=accounts, claims=claims, unit=unit, as_of=as_of,
                         policies=policies, assets=assets, opening_liens=opening_liens,
                         workout_claim_ids=workout_claim_ids, central_bank=fiat.issuer if fiat else None)
        self._channels = {}
        for left, right in channels:
            a, b = self.account(left), self.account(right)
            require(a.holder != b.holder and a.instrument == b.instrument == 'channel'
                    and left not in self._channels and right not in self._channels,
                    'invalid or reused channel account')
            self._channels.update({left: right, right: left})
        require(self._channels.keys() == {a.account_id for a in accounts if a.instrument == 'channel'},
                'every channel balance needs an exclusive pair')
        require(collector is None or (self.account(collector).instrument in {'cash', 'channel'}
                                      and collector != treasury_cash),
                'fee collector needs a cash or channel account')
        self._collector = collector
        self._subsidy = subsidy
        self._growth = growth
        self._starting_stock = self.stock
        self._first_quarter = as_of.period.quarter + 1
        self._quarters_issued = 0
        self._next_height = subsidy.first_height if subsidy is not None else None
        if subsidy is not None:
            self._active(subsidy.authority, as_of)
            producer = self.account(subsidy.producer)
            require(producer.instrument == 'cash' and self._actors[producer.holder].kind == 'producer',
                    'scheduled subsidy needs a producer cash account')
        if growth is not None:
            self._active(growth.authority, as_of)
            recipients = [self.account(key) for key in growth.households]
            require(all(a.instrument == 'cash' and self._actors[a.holder].kind == 'household'
                        for a in recipients) and len({a.holder for a in recipients}) == len(recipients)
                    and (recipients or not growth.annual_growth or not self.stock),
                    'uniform transfer requires one cash wallet per eligible household')
        if emergency is not None:
            self._validate_emergency(emergency, treasury_cash)
        self._fiscal = None
        if treasury_cash is not None:
            owner = self.account(treasury_cash).holder
            require(self._actors[owner].kind == 'treasury', 'fiscal cash must belong to the treasury')
            self._fiscal = _FiscalBook(self, treasury=owner, cash=treasury_cash)
        if fiat is not None:
            require(len(dict(fiat.reserve_funding)) == len(fiat.reserve_funding),
                    'duplicate reserve funding route')
        self._issuer = _FiatBook(self, fiat) if fiat is not None else None
        self._fiat_rule = fiat.rule if fiat is not None else None

    @staticmethod
    def _resource_inputs(resources):
        require(all(isinstance(x, Amount) and x.unit.dimension != 'currency' and x.ticks > 0
                    for x in resources) and len({x.unit for x in resources}) == len(resources),
                'resource costs require distinct physical units and positive quantities')
        return tuple(sorted(resources, key=lambda amount: amount.unit.code))

    def _validate_emergency(self, fund, treasury_cash):
        require(isinstance(fund, EmergencyFund), 'invalid emergency rule')
        source = self.account(fund.source)
        self._amount(fund.limit)
        require(source.instrument == 'cash' and source.holder != self._central
                and source.account_id != treasury_cash
                and isinstance(fund.recipients, tuple) and fund.recipients
                and len(set(fund.recipients)) == len(fund.recipients)
                and all(key != treasury_cash and self.account(key).instrument in {'cash', 'reserve'}
                        and self.account(key).holder != source.holder for key in fund.recipients),
                'emergency support requires a segregated fund and named recipients')

    @property
    def regime(self):
        return self._regime

    @property
    def issuer(self):
        return self._issuer

    @property
    def fiscal(self):
        return self._fiscal

    @property
    def rate_rule(self):
        return self._fiat_rule

    @property
    def reservations(self):
        return tuple(self._holds[key] for key in sorted(self._holds))

    @property
    def money_events(self):
        return tuple(self._money_events)

    def spendable_ticks(self, account_id, when):
        if self._emergency is not None and account_id == self._emergency.source:
            return 0
        return super().spendable_ticks(account_id, when)

    def available_ticks(self, account_id):
        account = self.account(account_id)
        if account.instrument in PAYABLE:
            return self.spendable_ticks(account_id, self.as_of)
        if account.instrument == 'custody':
            backing = self.account(self._pairs[account_id].backing_account)
            return min(self._capacity(account, self.as_of, {}), self._capacity(backing, self.as_of, {}))
        return 0

    def inventory(self):
        self.reconcile()
        locations, transaction = [], []
        custody_by_backing = {claim.backing_account: claim.asset_account
                              for claim in self._claims.values() if claim.backing_account is not None}
        for account in self.accounts:
            kind, key = account.instrument, account.account_id
            if kind in BASE:
                accessible = self._capacity(account, self.as_of, {})
                bucket = kind
                if kind == 'cash' and self._actors[account.holder].kind in {'treasury', 'insurance', 'producer'}:
                    bucket = self._actors[account.holder].kind
                if kind == 'backing':
                    accessible = min(accessible, self.available_ticks(custody_by_backing[key]))
                if kind == 'inaccessible':
                    accessible = 0
                locations.append(Location(key, account.holder, bucket, account.balance.ticks, accessible))
            if kind in {'cash', 'channel', 'custody', 'deposit'}:
                transaction.append((key, self.available_ticks(key)))
        view = Inventory(self.unit, tuple(locations), tuple(transaction))
        require(view.stock == self.stock, 'unreconciled location inventory')
        return view

    def _run_policy(self, command, *args, **kwargs):
        prior = self._policy_command
        self._policy_command = command.__name__
        try:
            return command(*args, **kwargs)
        finally:
            self._policy_command = prior

    def _check_policy_account(self, account):
        command = self._policy_command
        if self.fiscal is not None and account.account_id == self.fiscal.cash:
            require(command in {'collect_taxes', 'receive_transfer', 'auction', 'service', 'remit'},
                    'treasury cash requires the fiscal policy book')
        if account.holder == self._central and account.instrument in PAYABLE:
            require(command in {'pay_reserve_interest', 'remit'},
                    'issuer funding requires the fiat policy book')

    def _validate_payment_accounts(self, payer, payee, when):
        super()._validate_payment_accounts(payer, payee, when)
        self._check_policy_account(payer)
        self._check_policy_account(payee)
        if 'channel' not in {payer.instrument, payee.instrument}:
            return
        if payer.instrument == payee.instrument == 'channel':
            require(self._channels.get(payer.account_id) == payee.account_id, 'different payment channels')
        else:
            require({payer.instrument, payee.instrument} == {'cash', 'channel'}
                    and payer.holder == payee.holder, 'channel entry or exit requires its owner cash')

    def _payment(self, payment, when):
        require(payment.payment_id not in self._held_orders, 'payment must use its reservation')
        self._ordinary_source(payment.source)
        destination = self.account(payment.destination)
        require(destination.instrument != 'reserve' or self._policy_command == 'pay_reserve_interest',
                'direct reserve funding requires a declared facility or emergency fund')
        return super()._payment(payment, when)

    def _ordinary_source(self, account_id):
        require(self._emergency is None or account_id != self._emergency.source,
                'emergency fund requires its declared support route')

    def _hold(self, reservation_id):
        require(reservation_id in self._holds, 'inactive reservation')
        return self._holds[reservation_id]

    def reserve(self, event: Event, reservation: Reservation):
        account = self.account(reservation.account_id)
        self._ordinary_source(account.account_id)
        self._check_policy_account(account)
        ticks = self._amount(reservation.amount)
        require(account.holder == event.actor_id and account.instrument in {'cash', 'channel', 'deposit'},
                'reservation requires the payment account owner')
        require(event.when == reservation.opened_at, 'reservation opening stamp mismatch')
        require(reservation.reservation_id not in self._hold_ids and reservation.order_id not in self._payment_ids
                and reservation.order_id not in self._held_orders, 'duplicate hold or payment')
        self._available(account, event.when)
        claim = self._pairs.get(account.account_id)
        held_sides = (account,) if claim is None else (account, self.account(claim.liability_account))
        require(ticks <= self.spendable_ticks(account.account_id, event.when), 'insufficient funds to reserve')
        updates = {side.account_id: replace(side, restricted_ticks=side.restricted_ticks + ticks)
                   for side in held_sides}
        entry = self._commit(event, Counter(), action=MoneyEvent(event, 'hold', reservation=reservation))
        self._accounts.update(updates)
        self._holds[reservation.reservation_id] = reservation
        self._hold_ids.add(reservation.reservation_id)
        self._held_orders.add(reservation.order_id)
        return entry

    def _release(self, event, hold, changes, action, settlements=()):
        account = self.account(hold.account_id)
        claim = self._pairs.get(account.account_id)
        sides = (account,) if claim is None else (account, self.account(claim.liability_account))
        # Let E03 evaluate the successor without the consumed hold. A refused posting
        # leaves the staged chart in place, so restore the original chart on that path.
        original = self._accounts
        released = original.copy()
        for side in sides:
            released[side.account_id] = replace(side, restricted_ticks=side.restricted_ticks - hold.amount.ticks)
        self._accounts = released
        try:
            entry = self._commit(event, changes, settlements=settlements, action=action)
        finally:
            if self._accounts is released:
                self._accounts = original
        del self._holds[hold.reservation_id]
        self._held_orders.remove(hold.order_id)
        return entry

    def cancel(self, event: Event, reservation_id: str):
        hold = self._hold(reservation_id)
        require(event.actor_id == self.account(hold.account_id).holder
                or (event.actor_id == 0 and event.when >= hold.expires_at),
                'cancellation requires the owner or expired hold')
        return self._release(event, hold, Counter(), MoneyEvent(event, 'cancel', reservation=hold))

    def settle_reserved(self, event: Event, reservation_id: str, destination: str, *, fee=None):
        hold = self._hold(reservation_id)
        payer = self.account(hold.account_id)
        payee = self.account(destination)
        require(event.actor_id == payer.holder and event.when < hold.expires_at,
                'settlement requires the owner and unexpired hold')
        fee_ticks = 0 if fee is None else self._amount(fee)
        ticks = hold.amount.ticks - fee_ticks
        require(ticks > 0, 'fee must leave a positive payment in the reservation')
        require(payee.instrument != 'reserve', 'reserved purchase cannot fund reserve')
        self._validate_payment_accounts(payer, payee, event.when)
        changes = Counter()
        self._pay(changes, payer, payee, ticks)
        parts = [Settlement(Payment(hold.order_id, payer.holder, payer.account_id, destination,
                                    Amount(ticks, self.unit)), ticks, 'settled')]
        if fee_ticks:
            require(self._collector is not None, 'no settlement fee collector')
            fee_account = self.account(self._collector)
            fee_id = f'{hold.order_id}:fee'
            require(fee_id not in self._payment_ids and fee_id not in self._held_orders,
                    'duplicate fee payment')
            require(fee_account.holder != payer.holder, 'fee collector cannot be the payer')
            self._validate_payment_accounts(payer, fee_account, event.when)
            self._pay(changes, payer, fee_account, fee_ticks)
            parts.append(Settlement(Payment(fee_id, payer.holder, payer.account_id, fee_account.account_id,
                                            fee), fee_ticks, 'settled'))
        action = MoneyEvent(event, 'reserved_payment', reservation=hold, fee_ticks=fee_ticks,
                            resources=self._fee_resources if fee_ticks else ())
        return self._release(event, hold, changes, action, tuple(parts))

    def custody(self, event: Event, claim_id: str, cash_account: str, amount: Amount, *, redeem=False):
        claim = self._claims.get(claim_id)
        require(claim is not None and claim.backing_account is not None, 'unknown segregated custody claim')
        asset = self.account(claim.asset_account)
        cash = self.account(cash_account)
        backing = self.account(claim.backing_account)
        ticks = self._amount(amount)
        require(event.actor_id == asset.holder == cash.holder and cash.instrument == 'cash',
                'custody transfer requires the claim owner cash')
        if redeem:
            ticks = -ticks
        changes = Counter()
        for account, delta in ((cash, -ticks), (asset, ticks), (backing, ticks)):
            self._move(changes, account, delta)
        action = MoneyEvent(event, 'custody_redeem' if redeem else 'custody_fund', claim_id)
        return self._commit(event, changes, action=action)

    def lose_access(self, event: Event, source: str, inaccessible: str, amount: Amount):
        payer, loss = self.account(source), self.account(inaccessible)
        ticks = self._amount(amount)
        require(payer.instrument in {'cash', 'channel'} and loss.instrument == 'inaccessible'
                and event.actor_id == payer.holder == loss.holder, 'invalid inaccessible stock transfer')
        changes = Counter()
        self._move(changes, payer, -ticks)
        self._move(changes, loss, ticks)
        return self._commit(event, changes, action=MoneyEvent(event, 'access_loss', inaccessible))

    def issue_quarter(self, event: Event):
        require(self._subsidy is not None or self._growth is not None, 'no scheduled issue in this regime')
        quarter = self._quarters_issued + 1
        rule = self._subsidy or self._growth
        require(event.when.period.quarter == self._first_quarter + quarter - 1
                and event.actor_id == rule.authority, 'issue requires the scheduled quarter and authority')
        first_height, blocks = None, None
        resources = ()
        if self._subsidy is not None:
            schedule = self._subsidy.blocks_per_quarter
            require(quarter <= len(schedule), 'no block count for scheduled quarter')
            first_height = self._next_height
            blocks = schedule[quarter - 1]
            ticks = self._subsidy.reward(first_height, blocks)
            recipients = ((self._subsidy.producer, ticks),) if ticks else ()
            resources = tuple(replace(x, ticks=x.ticks * blocks) for x in self._block_resources if blocks)
        else:
            ticks = (self._growth.cumulative_share(self._starting_stock, quarter)
                     - self._growth.cumulative_share(self._starting_stock, quarter - 1))
            recipients = tuple((key, ticks) for key in sorted(self._growth.households) if ticks)
        changes = Counter()
        for key, ticks in recipients:
            self._move(changes, self.account(key), ticks)
        action = MoneyEvent(event, 'subsidy' if self._subsidy else 'uniform_issue',
                            first_height=first_height, blocks=blocks, issued_by_account=recipients,
                            resources=resources)
        entry = self._commit(event, changes, stock_change=sum(changes.values()), action=action)
        self._quarters_issued = quarter
        if blocks is not None:
            self._next_height += blocks
        return entry

    def open_policy_quarter(self, event: Event, releases):
        require(self.issuer is not None, 'this regime has no fiat rate target')
        return self.issuer.open_quarter(event, self._fiat_rule, releases)

    def emergency_support(self, event: Event, destination: str, amount: Amount, *, trigger: str):
        fund = self._emergency
        require(fund is not None, 'discretionary emergency support disabled')
        payer = self.account(fund.source)
        payee = self.account(destination)
        ticks = self._amount(amount)
        require(event.actor_id == payer.holder and destination in fund.recipients
                and trigger in self._event_ids and trigger != '@opening'
                and self._support_used + ticks <= fund.limit.ticks,
                'emergency support requires an existing trigger, named authorization and unused capacity')
        changes = Counter()
        self._move(changes, payer, -ticks)
        self._move(changes, payee, ticks)
        entry = self._commit(event, changes, action=MoneyEvent(event, 'emergency_support', trigger))
        self._support_used += ticks
        return entry

    def clear_withdrawals(self, event, bank, payments):
        return clear_run(self, event, bank, payments)

    def preview_resolution(self, wave, event, bank, **terms):
        """Run E04 against the latest live E03 wave, returning its isolated successor."""
        result = resolve_wave(self, wave, event, bank, **terms)
        for move in result.moves:
            self._ordinary_source(move.source)
            self._check_policy_account(self.account(move.source))
            self._check_policy_account(self.account(move.destination))
        return result

    def originate(self, event, claim_id, deposit, amount, *, destination=None, collateral=None):
        require(destination is None or self.account(destination).instrument != 'reserve',
                'loan proceeds cannot directly fund bank reserves')
        return super().originate(event, claim_id, deposit, amount, destination=destination, collateral=collateral)

    def open_line(self, event, line):
        if self._central is not None and event.actor_id == self._central:
            require(self._policy_command == 'open_advance', 'issuer facility requires the fiat policy book')
        if line.funding is not None:
            self._ordinary_source(line.funding)
            self._check_policy_account(self.account(line.funding))
        return super().open_line(event, line)

    def close_line(self, event, claim_id):
        loan, _ = self._loan(claim_id)
        if self._central is not None and loan.holder == self._central:
            require(self._policy_command == 'close_advance', 'issuer facility requires the fiat policy book')
        return super().close_line(event, claim_id)

    def _commit(self, event, changes, *, settlements=(), stock_change=0, lien=None, release=None,
                opening=False, action=None):
        if not opening:
            fund = self._emergency
            category = action.category if action is not None else None
            if event.kind in {'emergency_support', 'loss_replacement'}:
                require(category == 'emergency_support', 'replacement requires disclosed emergency support')
            if fund is not None and changes.get(fund.source, 0) < 0:
                require(category == 'emergency_support', 'emergency fund requires its declared support route')
            if stock_change:
                require(category in {'subsidy', 'uniform_issue'}
                        or self._policy_command in {'draw_advance', 'service_advance'},
                        'unauthorized settlement stock change outside the policy book')
            issuer_equity_change = 0
            for key, ticks in changes.items():
                if ticks:
                    account = self.account(key)
                    self._check_policy_account(account)
                    if account.holder == self._central:
                        issuer_equity_change += self._sign(account) * ticks
            require(not issuer_equity_change or self._policy_command in {
                'pay_reserve_interest', 'service_advance', 'remit'},
                'issuer equity changes require the fiat policy book')
            next_quarter = self._first_quarter + self._quarters_issued
            scheduled = self._growth is not None or (self._subsidy is not None
                         and self._quarters_issued < len(self._subsidy.blocks_per_quarter))
            require(not scheduled or event.when.period.quarter <= next_quarter,
                    'previous scheduled quarter is still unposted')
        entry = super()._commit(event, changes, settlements=settlements, stock_change=stock_change,
                                lien=lien, release=release, opening=opening)
        if action is not None:
            self._money_events.append(action)
        return entry
