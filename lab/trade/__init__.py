"""Synthetic regional trade with physical delivery and funded bilateral settlement."""

from collections import Counter
from dataclasses import dataclass, replace

from lab.ledger import Claim, Ledger, require
from lab.state import Account, Actor, Amount, Event, Period, Stamp, Unit


START = Stamp(Period(0), 0, 0)


def _whole(value, minimum=0):
    return type(value) is int and value >= minimum


def _named(value):
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True, slots=True)
class Region:
    name: str
    cash_ticks: int
    goods: tuple[Amount, ...] = ()


@dataclass(frozen=True, slots=True)
class Order:
    shipment_id: str
    exporter: str
    importer: str
    good: Unit
    quantity: int
    price_ticks: int
    arrives: Stamp


@dataclass(frozen=True, slots=True)
class Credit:
    credit_id: str
    lender: str
    borrower: str
    limit_ticks: int
    due: Period


@dataclass(frozen=True, slots=True)
class Shipment:
    order: Order
    quantity: int
    dispatched: Stamp
    reason: str
    status: str
    completed: Stamp | None = None

    @property
    def unfilled_quantity(self):
        return self.order.quantity - self.quantity

    @property
    def value_ticks(self):
        return self.quantity * self.order.price_ticks


@dataclass(frozen=True, slots=True)
class Flow:
    event: Event
    reference: str
    payer: str
    payee: str
    requested_ticks: int
    paid_ticks: int
    reason: str
    written_off_ticks: int = 0

    @property
    def unpaid_ticks(self):
        return self.requested_ticks - self.paid_ticks


@dataclass(frozen=True, slots=True)
class ClaimPosition:
    credit: Credit
    asset_ticks: int
    liability_ticks: int
    default_ticks: int


@dataclass(frozen=True, slots=True)
class RegionPosition:
    region: str
    cash_ticks: int
    escrow_ticks: int
    goods: tuple[Amount, ...]
    transit_goods: tuple[Amount, ...]
    imports_ticks: int
    exports_ticks: int
    net_remittances_ticks: int
    foreign_assets_ticks: int
    foreign_liabilities_ticks: int
    writeoff_adjustment_ticks: int

    @property
    def current_account_ticks(self):
        return self.exports_ticks - self.imports_ticks + self.net_remittances_ticks

    @property
    def net_foreign_claims_ticks(self):
        return self.foreign_assets_ticks - self.foreign_liabilities_ticks

    @property
    def financial_position_ticks(self):
        return self.cash_ticks + self.escrow_ticks + self.net_foreign_claims_ticks


@dataclass(frozen=True, slots=True)
class Snapshot:
    when: Stamp
    unit: Unit
    regions: tuple[RegionPosition, ...]
    claims: tuple[ClaimPosition, ...]
    shipments: tuple[Shipment, ...]

    @property
    def stock_ticks(self):
        return sum(row.cash_ticks + row.escrow_ticks for row in self.regions)


class _SettlementBook(Ledger):
    def write_off(self, event, credit_id, amount):
        """Discharge an existing principal claim on both books without moving cash."""
        _, loan, debt = self._loan_accounts(credit_id)
        self._payer(event, loan)
        self._positive(amount, loan)
        ticks = amount.ticks
        require(ticks <= loan.balance.ticks, 'writeoff exceeds outstanding principal')
        return self._commit(event, (
            (loan.account_id, -ticks, debt.holder),
            (self._equity(loan.holder, amount.unit), -ticks, debt.holder),
            (self._equity(debt.holder, amount.unit), ticks, loan.holder),
        ))


class TradeBook:
    """One serial closed union with immutable opening chart and declared credit limits."""

    def __init__(self, unit: Unit, regions: tuple[Region, ...], credits: tuple[Credit, ...] = (), *,
                 as_of: Stamp = START):
        require(isinstance(unit, Unit) and unit.dimension == 'currency', 'settlement currency required')
        require(isinstance(as_of, Stamp) and isinstance(credits, tuple), 'opening stamp and credit chart required')
        require(isinstance(regions, tuple) and all(isinstance(row, Region) and _named(row.name)
                    and _whole(row.cash_ticks) and isinstance(row.goods, tuple)
                    for row in regions) and len({row.name for row in regions}) == len(regions),
                'invalid or duplicate region')
        self._unit = unit
        self._when = as_of
        self._names = tuple(sorted(row.name for row in regions))
        self._actors = {name: i for i, name in enumerate(self._names, 1)}
        self._opening_cash = {row.name: row.cash_ticks for row in regions}
        self._cash_total = sum(self._opening_cash.values())
        self._credits = {}
        self._goods = Counter()
        self._goods_units = {}
        self._shipments = {}
        self._funded = set()
        self._defaulted = set()
        self._journal = []
        actors = tuple(Actor(i, 'region', as_of.period, name) for name, i in self._actors.items())
        accounts = [Account(key, actor, Amount(0, unit)) for name, actor in self._actors.items()
                    for key in (self._wallet(name), self._escrow(name))]
        claims = []
        for row in regions:
            keys = set()
            for good in row.goods:
                require(isinstance(good, Amount) and good.unit.dimension == 'goods' and good.ticks >= 0
                        and good.unit not in keys
                        and self._goods_units.setdefault(good.unit.code, good.unit) == good.unit,
                        'invalid or duplicate physical stock')
                keys.add(good.unit)
                self._goods[row.name, good.unit] = good.ticks
        self._opening_goods = self._goods.copy()
        for credit in credits:
            require(isinstance(credit, Credit) and _named(credit.credit_id)
                    and credit.credit_id not in self._credits and _whole(credit.limit_ticks, 1)
                    and isinstance(credit.due, Period) and credit.due > as_of.period,
                    'invalid or duplicate credit contract')
            lender, borrower = self._parties(credit.lender, credit.borrower)
            asset = f'claim:{credit.credit_id}'
            debt = f'debt:{credit.credit_id}'
            accounts.extend((Account(asset, lender, Amount(0, unit), instrument='loan',
                                     issuer_or_outside=borrower),
                             Account(debt, borrower, Amount(0, unit), instrument='liability',
                                     issuer_or_outside=borrower)))
            claims.append(Claim(self._claim_id(credit.credit_id), asset, debt))
            self._credits[credit.credit_id] = credit
        self._cash = _SettlementBook(
            actors=actors, accounts=tuple(accounts), claims=tuple(claims), as_of=as_of,
            opening={self._wallet(name): ticks for name, ticks in self._opening_cash.items() if ticks})

    @staticmethod
    def _wallet(region):
        return f'wallet:{region}'

    @staticmethod
    def _escrow(region):
        return f'escrow:{region}'

    @staticmethod
    def _claim_id(credit_id):
        return f'credit:{credit_id}'

    def _parties(self, first, second):
        require(_named(first) and _named(second) and first in self._actors and second in self._actors
                and first != second,
                'transaction requires two named, distinct regions')
        return self._actors[first], self._actors[second]

    def _event(self, when, kind, actor):
        require(isinstance(when, Stamp) and when > self._when, 'trade event must advance the stamp')
        return Event(f'trade:{len(self._journal) + 1}', when, kind, actor, 'synthetic bilateral settlement')

    def _record(self, event, reference, payer, payee, requested, paid, reason, *, writeoff=0):
        row = Flow(event, reference, payer, payee, requested, paid, reason, writeoff)
        self._journal.append(row)
        self._when = event.when
        return row

    def _ticks(self, account):
        return self._cash.account(account).balance.ticks

    def _transfer(self, event, source, destination, ticks):
        if ticks:
            self._cash.transfer(event, event.event_id, source, destination, Amount(ticks, self.unit))

    @property
    def unit(self):
        return self._unit

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def settlement_journal(self):
        return self._cash.journal

    def dispatch(self, when: Stamp, order: Order):
        """Reserve paid, whole units in transit, retaining the remainder as unmet demand."""
        require(isinstance(when, Stamp) and isinstance(order, Order) and _named(order.shipment_id)
                and order.shipment_id not in self._shipments
                and _whole(order.quantity, 1) and _whole(order.price_ticks, 1)
                and isinstance(order.arrives, Stamp) and order.arrives > when
                and isinstance(order.good, Unit) and self._goods_units.get(order.good.code) == order.good,
                'invalid or duplicate shipping order')
        _, importer = self._parties(order.exporter, order.importer)
        event = self._event(when, 'dispatch', importer)
        goods_key = order.exporter, order.good
        inventory = self._goods[goods_key]
        wallet = self._wallet(order.importer)
        affordable = self._ticks(wallet) // order.price_ticks
        quantity = min(order.quantity, inventory, affordable)
        limits = (('cash', affordable), ('inventory', inventory))
        reason = '+'.join(name for name, limit in limits if limit == quantity) if quantity < order.quantity else 'funded'
        row = Shipment(order, quantity, when, reason, 'in_transit' if quantity else 'unfilled')
        self._transfer(event, wallet, self._escrow(order.importer), row.value_ticks)
        self._goods[goods_key] -= quantity
        self._shipments[order.shipment_id] = row
        self._record(event, order.shipment_id, order.importer, order.importer,
                     order.quantity * order.price_ticks, row.value_ticks, reason)
        return row

    def _finish(self, when, shipment_id, *, deliver):
        row = self._shipments.get(shipment_id)
        require(row is not None and row.status == 'in_transit', 'shipment is not in transit')
        order = row.order
        recipient = order.importer if deliver else order.exporter
        payee = order.exporter if deliver else order.importer
        kind = 'delivery' if deliver else 'interruption'
        event = self._event(when, kind, self._actors[order.importer])
        require(not deliver or when >= order.arrives, 'shipment cannot arrive before its route permits')
        self._transfer(event, self._escrow(order.importer), self._wallet(payee), row.value_ticks)
        self._goods[recipient, order.good] += row.quantity
        settled = replace(row, status='delivered' if deliver else 'returned', completed=when)
        self._shipments[shipment_id] = settled
        self._record(event, shipment_id, order.importer, payee, row.value_ticks, row.value_ticks, settled.status)
        return settled

    def deliver(self, when: Stamp, shipment_id: str):
        return self._finish(when, shipment_id, deliver=True)

    def interrupt(self, when: Stamp, shipment_id: str):
        """Return intact goods to the exporter and release the buyer's cash."""
        return self._finish(when, shipment_id, deliver=False)

    def remit(self, when: Stamp, sender: str, recipient: str, ticks: int):
        actor, _ = self._parties(sender, recipient)
        require(_whole(ticks, 1), 'remittance requires positive ticks')
        event = self._event(when, 'remittance', actor)
        wallet = self._wallet(sender)
        paid = min(ticks, self._ticks(wallet))
        self._transfer(event, wallet, self._wallet(recipient), paid)
        return self._record(event, event.event_id, sender, recipient, ticks, paid,
                            'settled' if paid == ticks else 'cash')

    def _credit(self, credit_id):
        credit = self._credits.get(credit_id)
        require(credit is not None, 'unknown bilateral credit')
        return credit

    def fund(self, when: Stamp, credit_id: str, ticks: int):
        """Make one funded draw before maturity. An empty offer leaves future funding possible."""
        credit = self._credit(credit_id)
        require(credit_id not in self._funded and _whole(ticks, 1) and ticks <= credit.limit_ticks,
                'draw exceeds commitment or has already been funded')
        event = self._event(when, 'portfolio_draw', self._actors[credit.lender])
        require(when.period < credit.due, 'draw requires a credit contract before maturity')
        source = self._wallet(credit.lender)
        paid = min(ticks, self._ticks(source))
        if paid:
            self._cash.originate(event, self._claim_id(credit_id), self._wallet(credit.borrower),
                                 Amount(paid, self.unit), funding=source)
            self._funded.add(credit_id)
        return self._record(event, credit_id, credit.lender, credit.borrower, ticks, paid,
                            'settled' if paid == ticks else 'cash')

    def service(self, when: Stamp, credit_id: str):
        credit = self._credit(credit_id)
        due = self._ticks(f'claim:{credit_id}')
        event = self._event(when, 'portfolio_service', self._actors[credit.borrower])
        require(when.period >= credit.due and due > 0, 'no matured principal to service')
        source = self._wallet(credit.borrower)
        paid = min(due, self._ticks(source))
        if paid:
            self._cash.repay(event, event.event_id, self._claim_id(credit_id), source, Amount(paid, self.unit),
                             destination=self._wallet(credit.lender))
        if paid < due:
            self._defaulted.add(credit_id)
        return self._record(event, credit_id, credit.borrower, credit.lender, due, paid,
                            'settled' if paid == due else 'default')

    def write_off(self, when: Stamp, credit_id: str, ticks: int):
        credit = self._credit(credit_id)
        require(credit_id in self._defaulted and _whole(ticks, 1), 'writeoff requires a recorded payment default')
        event = self._event(when, 'portfolio_writeoff', self._actors[credit.lender])
        self._cash.write_off(event, self._claim_id(credit_id), Amount(ticks, self.unit))
        return self._record(event, credit_id, credit.borrower, credit.lender, 0, 0, 'discharged', writeoff=ticks)

    def _shipment_inventory(self):
        flows = {}
        for flow in self._journal:
            if flow.event.kind in {'dispatch', 'delivery', 'interruption'}:
                key = (flow.reference, flow.event.kind)
                require(key not in flows, 'duplicate shipment journal movement')
                flows[key] = flow
        cash_accounts = {key for name in self._names for key in (self._wallet(name), self._escrow(name))}
        posted = {entry.event.event_id: Counter({row.account_id: row.debit_ticks - row.credit_ticks
                                                for row in entry.postings if row.account_id in cash_accounts})
                  for entry in self._cash.journal}

        def check(when, order, kind, payer, payee, source, destination, asked, paid):
            flow = flows.pop((order.shipment_id, kind), None)
            require(flow is not None and (flow.event.when, flow.payer, flow.payee, flow.requested_ticks,
                                         flow.paid_ticks) == (when, payer, payee, asked, paid),
                    'shipment does not match its invoice and counterparties')
            expected = Counter({source: -paid, destination: paid}) if paid else Counter()
            require(posted.get(flow.event.event_id, Counter()) == expected,
                    'shipment cash posting does not match its invoice')

        inventory, transit, escrow = self._opening_goods.copy(), Counter(), Counter()
        for row in self._shipments.values():
            order = row.order
            buyer, seller, paid = order.importer, order.exporter, row.value_ticks
            require(0 <= row.quantity <= order.quantity and
                    ((row.status == 'unfilled' and row.quantity == 0)
                     or (row.status in {'in_transit', 'delivered', 'returned'} and row.quantity > 0)),
                    'invalid shipment quantity or status')
            check(row.dispatched, order, 'dispatch', buyer, buyer, self._wallet(buyer), self._escrow(buyer),
                  order.quantity * order.price_ticks, paid)
            if row.status in {'delivered', 'returned'}:
                recipient = seller if row.status == 'delivered' else buyer
                kind = 'delivery' if row.status == 'delivered' else 'interruption'
                check(row.completed, order, kind, buyer, recipient, self._escrow(buyer), self._wallet(recipient),
                      paid, paid)
            if row.status in {'delivered', 'in_transit'}:
                inventory[seller, order.good] -= row.quantity
            if row.status == 'delivered':
                inventory[buyer, order.good] += row.quantity
            if row.status == 'in_transit':
                transit[seller, order.good] += row.quantity
                escrow[buyer] += paid
        require(not flows and inventory == self._goods and all(qty >= 0 for qty in inventory.values()),
                'unreconciled regional shipment inventory')
        return transit, escrow

    def snapshot(self):
        """Reconcile location, financial ownership and current accounts against actual postings."""
        paired = self._cash.reconcile()
        assets, liabilities = Counter(), Counter()
        claims = []
        for key, credit in sorted(self._credits.items()):
            asset = self._ticks(f'claim:{key}')
            debt = self._ticks(f'debt:{key}')
            require(asset == paired[self._claim_id(key)] == debt, 'unmatched foreign claim')
            assets[credit.lender] += asset
            liabilities[credit.borrower] += debt
            claims.append(ClaimPosition(credit, asset, debt, asset if key in self._defaulted else 0))
        imports, exports, remittances, writeoffs = Counter(), Counter(), Counter(), Counter()
        for flow in self._journal:
            if flow.event.kind == 'delivery':
                imports[flow.payer] += flow.paid_ticks
                exports[flow.payee] += flow.paid_ticks
            if flow.event.kind == 'remittance':
                remittances[flow.payer] -= flow.paid_ticks
                remittances[flow.payee] += flow.paid_ticks
            if flow.written_off_ticks:
                writeoffs[flow.payer] += flow.written_off_ticks
                writeoffs[flow.payee] -= flow.written_off_ticks
        transit, escrow = self._shipment_inventory()
        positions = []
        for name in self._names:
            cash = self._ticks(self._wallet(name))
            require(self._ticks(self._escrow(name)) == escrow[name], 'unreconciled shipment escrow')
            units = sorted(self._goods_units.values(), key=lambda unit: unit.code)
            row = RegionPosition(
                name, cash, escrow[name],
                tuple(Amount(self._goods[name, unit], unit) for unit in units),
                tuple(Amount(transit[name, unit], unit) for unit in units),
                imports[name], exports[name], remittances[name], assets[name], liabilities[name], writeoffs[name])
            require(row.financial_position_ticks == self._opening_cash[name] + row.current_account_ticks
                    + row.writeoff_adjustment_ticks, 'region financial position does not reconcile')
            positions.append(row)
        view = Snapshot(self._when, self.unit, tuple(positions), tuple(claims),
                        tuple(self._shipments[key] for key in sorted(self._shipments)))
        require(view.stock_ticks == self._cash.stock(self.unit) == self._cash_total
                and sum(row.net_foreign_claims_ticks for row in view.regions) == 0
                and sum(row.current_account_ticks for row in view.regions) == 0, 'unreconciled closed union')
        return view
