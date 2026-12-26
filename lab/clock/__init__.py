"""Serial quarter phases and immutable input records for a small reference run."""
from dataclasses import dataclass, replace
from enum import IntEnum

from lab.draws import CHANNELS, DrawAddress, draw, validate_addresses
from lab.ledger import JournalEntry, Ledger
from lab.state import Account, Actor, Amount, Asset, Event, Observation, Order, Period, Reservation, Snapshot, Stamp, Unit


class ClockError(ValueError):
    """The proposed transition violates a clock invariant."""


class InjectedCrash(RuntimeError):
    """A fixture interruption before the quarter is committed."""


class Phase(IntEnum):
    OPEN = 1
    PAYROLL = 2
    ALLOCATE = 3
    DELIVER = 4
    CLOSE = 5


@dataclass(frozen=True, slots=True)
class Wage:
    claim_id: str
    employer_cash: str
    worker_cash: str
    amount: Amount
    priority: int


@dataclass(frozen=True, slots=True)
class Purchase:
    order_id: str
    buyer_cash: str
    seller_cash: str
    price: Amount
    quantity: Amount
    asset_id: str
    expires_at: Stamp
    priority: int
    delivery: str = "delivered"


@dataclass(frozen=True, slots=True)
class ScheduledQuarter:
    wages: tuple[Wage, ...] = ()
    purchases: tuple[Purchase, ...] = ()


@dataclass(frozen=True, slots=True)
class RunPlan:
    study: int
    world: int
    branch: str
    units: tuple[Unit, ...]
    actors: tuple[Actor, ...]
    accounts: tuple[Account, ...]
    assets: tuple[Asset, ...]
    opening: tuple[tuple[str, int], ...]
    observations: tuple[Observation, ...]
    quarters: tuple[ScheduledQuarter, ...]


@dataclass(frozen=True, slots=True)
class Innovation:
    address: DrawAddress
    raw: int
    uniform_hex: str


@dataclass(frozen=True, slots=True)
class PhaseInput:
    snapshot: Snapshot
    innovations: tuple[Innovation, ...]
    wage_claims: tuple["WageClaim", ...]


@dataclass(frozen=True, slots=True)
class WageClaim:
    claim_id: str
    due: Stamp
    priority: int
    obligor: int
    holder: int
    employer_cash: str
    worker_cash: str
    face: Amount
    outstanding: Amount


@dataclass(frozen=True, slots=True)
class QuarterTrace:
    quarter: int
    phases: tuple[PhaseInput, ...]
    journal: tuple[JournalEntry, ...]
    wage_claims: tuple[WageClaim, ...]
    settlement_stock: tuple[Amount, ...]


def require(condition, message):
    if not condition:
        raise ClockError(message)


class Clock:
    """Own serial phase advancement for one branch and retain reconciled quarters."""

    def __init__(self, plan: RunPlan):
        self.plan = plan
        self._trace: tuple[QuarterTrace, ...] = ()
        self._incomplete = False
        self._orders: dict[str, Order] = {}
        self._wages: dict[str, WageClaim] = {}
        self._purchases: dict[str, Purchase] = {}
        self._ledger = Ledger(actors=plan.actors, accounts=plan.accounts, assets=plan.assets,
                              opening=dict(plan.opening), as_of=Stamp(Period(0), 0, 0))
        require(len(dict(plan.opening)) == len(plan.opening), "duplicate opening account")
        self._view(self._ledger.as_of, ())
        self._stock = tuple(Amount(self._ledger.stock(unit), unit) for unit in plan.units
                            if unit.dimension == "currency")
        validate_addresses(self._address(quarter) for quarter in range(len(plan.quarters)))
        self._check_plan()

    @property
    def trace(self):
        return self._trace

    @property
    def next_quarter(self):
        return len(self._trace)

    def run_quarter(self, period: Period, *, crash_stage=None):
        require(not self._incomplete, "interrupted clock requires restart from the last close")
        quarter = period.quarter
        require(quarter >= self.next_quarter, "duplicate quarter commit")
        require(quarter == self.next_quarter, "time travel: expected the next quarter")
        require(quarter < len(self.plan.quarters), "quarter outside the run plan")
        self._incomplete = True
        self._period = period
        scheduled = self.plan.quarters[quarter]
        offset = self._journal_offset()
        address = self._address(quarter)
        raw, uniform = draw(address)
        innovations = (Innovation(address, raw, uniform.hex()),)
        phases = [self._phase(Phase.OPEN, innovations),
                  self._phase(Phase.PAYROLL, innovations)]
        self._pay_wages(scheduled.wages)
        phases.append(self._phase(Phase.ALLOCATE, innovations))
        reserved = self._allocate(phases[-1], scheduled.purchases)
        if crash_stage == "after-allocation":
            raise InjectedCrash(f"quarter {quarter} stopped after allocation")
        phases.append(self._phase(Phase.DELIVER, innovations))
        self._deliver(reserved)
        if crash_stage == "after-posting":
            raise InjectedCrash(f"quarter {quarter} stopped after posting")
        phases.append(self._phase(Phase.CLOSE, innovations))
        self._reconcile(phases[-1].snapshot)
        claims = self._claim_rows()
        trace = QuarterTrace(quarter, tuple(phases), self._ledger.journal[offset:], claims, self._stock)
        self._trace = (*self._trace, trace)
        self._incomplete = False
        return trace

    def _address(self, quarter):
        return DrawAddress(self.plan.study, self.plan.world, 0, 0, quarter, CHANNELS["global_shock"], 0)

    def _check_plan(self):
        cash = {account.account_id: account for account in self.plan.accounts}
        claims = set()
        for quarter, scheduled in enumerate(self.plan.quarters):
            for wage in scheduled.wages:
                require(wage.claim_id not in claims, "duplicate wage claim")
                claims.add(wage.claim_id)
                self._cash_pair(cash, wage.employer_cash, wage.worker_cash, wage.amount)
            for order in scheduled.purchases:
                require(order.order_id not in self._purchases, "duplicate order")
                self._purchases[order.order_id] = order
                self._cash_pair(cash, order.buyer_cash, order.seller_cash, order.price)
                require(order.quantity.unit in self.plan.units and order.quantity.unit.dimension != "currency"
                        and order.quantity.ticks > 0, "invalid purchase quantity")
                require(order.delivery in {"delivered", "failed", "pending"}, "invalid delivery status")
                require(order.expires_at.phase in tuple(Phase)
                        and order.expires_at.sequence == 0
                        and order.expires_at > Stamp(Period(quarter), Phase.DELIVER.value, 0),
                        "expiry must follow the delivery phase and land on a phase boundary")
                require(order.quantity == self._ledger.asset(order.asset_id).capacity,
                        "title delivery must cover the asset's exact capacity")

    @staticmethod
    def _cash_pair(chart, payer, payee, amount):
        require(payer in chart and payee in chart, "unknown cash account")
        source, target = chart[payer], chart[payee]
        require(source.holder != target.holder and source.instrument == target.instrument == "cash"
                and source.balance.unit == target.balance.unit == amount.unit and amount.ticks > 0,
                "invalid cash settlement pair")

    def _journal_offset(self):
        if not self._trace:
            return 0
        return len(self._ledger.journal)

    def _event(self, kind, actor, reason, subject):
        self._sequence += 1
        when = Stamp(self._period, self._current_phase.value, self._sequence)
        key = f"q{self._period.quarter}:p{when.phase}:s{when.sequence}"
        return Event(key, when, kind, actor, reason, subject)

    def _phase(self, phase, innovations):
        self._current_phase = phase
        self._sequence = 0
        boundary = Stamp(self._period, phase.value, 0)
        due = sorted((hold for hold in self._ledger.reservations if hold.expires_at <= boundary),
                     key=lambda hold: (hold.expires_at, hold.reservation_id))
        for hold in due:
            self._ledger.cancel(self._event("cancel", 0, "expired", hold.order_id), hold.reservation_id)
            self._orders[hold.order_id] = replace(self._orders[hold.order_id], residual_reason="expired")
        return self._view(Stamp(self._period, phase.value, self._sequence), innovations)

    def _claim_rows(self):
        return tuple(self._wages[key] for key in sorted(self._wages))

    def _view(self, when, innovations):
        snapshot = Snapshot(
            study=self.plan.study, world=self.plan.world, branch=self.plan.branch, as_of=when,
            units=self.plan.units, actors=self.plan.actors,
            accounts=tuple(sorted(self._ledger.accounts, key=lambda account: account.account_id)),
            events=tuple(entry.event for entry in self._ledger.journal),
            orders=tuple(self._orders[key] for key in sorted(self._orders)),
            reservations=tuple(sorted(self._ledger.reservations, key=lambda hold: hold.reservation_id)),
            observations=tuple(sorted((row for row in self.plan.observations if row.available_at <= when),
                                      key=lambda row: row.observation_id)),
            assets=tuple(self._ledger.asset(asset.asset_id) for asset in self.plan.assets),
        )
        return PhaseInput(snapshot, innovations, self._claim_rows())

    def _available(self, account_id):
        account = self._ledger.account(account_id)
        when = Stamp(self._period, self._current_phase.value, self._sequence)
        if account.availability is not None and account.availability > when:
            return 0
        return account.balance.ticks - account.restricted_ticks

    def _pay_wages(self, wages):
        due = Stamp(self._period, Phase.PAYROLL.value, 0)
        for wage in wages:
            employer = self._ledger.account(wage.employer_cash)
            worker = self._ledger.account(wage.worker_cash)
            self._wages[wage.claim_id] = WageClaim(
                wage.claim_id, due, wage.priority, employer.holder, worker.holder,
                wage.employer_cash, wage.worker_cash, wage.amount, wage.amount,
            )
        queue = sorted(self._wages.values(), key=lambda claim: (claim.due, claim.priority, claim.claim_id))
        for claim in queue:
            ticks = min(claim.outstanding.ticks, self._available(claim.employer_cash))
            if ticks:
                event = self._event("payroll", claim.obligor, "funded_wage", claim.claim_id)
                self._ledger.transfer(event, f"wage:{event.event_id}", claim.employer_cash,
                                      claim.worker_cash, Amount(ticks, claim.face.unit))
                self._wages[claim.claim_id] = replace(
                    claim, outstanding=replace(claim.outstanding, ticks=claim.outstanding.ticks - ticks),
                )

    def _allocate(self, phase_input, purchases):
        snapshot = phase_input.snapshot
        accounts = {row.account_id: row for row in snapshot.accounts}
        owners = {asset.asset_id: asset.owner_id for asset in snapshot.assets}
        locked = {self._purchases[hold.order_id].asset_id for hold in snapshot.reservations}
        reserved = []
        for purchase in sorted(purchases, key=lambda row: (row.priority, row.order_id)):
            buyer = accounts[purchase.buyer_cash].holder
            seller = accounts[purchase.seller_cash].holder
            if owners[purchase.asset_id] != seller:
                reason = "title_unavailable"
            elif purchase.asset_id in locked:
                reason = "title_reserved"
            elif purchase.price.ticks > self._available(purchase.buyer_cash):
                reason = "unfunded"
            else:
                reason = "awaiting_delivery"
            self._orders[purchase.order_id] = Order(
                purchase.order_id, buyer, purchase.quantity, replace(purchase.quantity, ticks=0),
                reason,
            )
            if reason == "awaiting_delivery":
                event = self._event("reserve", buyer, "funded_order", purchase.order_id)
                hold_id = f"hold:{purchase.order_id}"
                self._ledger.reserve(event, Reservation(hold_id, purchase.buyer_cash, purchase.order_id,
                                                        purchase.price, event.when, purchase.expires_at))
                reserved.append((purchase, hold_id))
                locked.add(purchase.asset_id)
        return tuple(reserved)

    def _deliver(self, reserved):
        for purchase, hold_id in reserved:
            order = self._orders[purchase.order_id]
            if purchase.delivery == "delivered":
                event = self._event("delivery", order.buyer_id, "delivered", order.order_id)
                self._ledger.settle(event, hold_id, purchase.seller_cash, asset_id=purchase.asset_id)
                self._orders[order.order_id] = replace(order, filled=order.requested, residual_reason=None)
            elif purchase.delivery == "failed":
                event = self._event("cancel", order.buyer_id, "delivery_failed", order.order_id)
                self._ledger.cancel(event, hold_id)
                self._orders[order.order_id] = replace(order, residual_reason="delivery_failed")

    def _reconcile(self, close):
        self._ledger.reconcile()
        for amount in self._stock:
            require(self._ledger.stock(amount.unit) == amount.ticks, "unexplained change in settlement stock")
            for actor in self.plan.actors:
                sheet = self._ledger.balance_sheet(actor.actor_id, amount.unit)
                require(sheet.assets == sheet.liabilities + sheet.equity, "unbalanced closing sheet")
        for claim in self._wages.values():
            funded = sum(leg.credit_ticks for entry in self._ledger.journal
                         if entry.event.kind == "payroll" and entry.event.subject_id == claim.claim_id
                         for leg in entry.postings if leg.account_id == claim.employer_cash)
            require(claim.face.ticks == funded + claim.outstanding.ticks >= funded,
                    "unreconciled bilateral wage claim")
        locks = {}
        for hold in close.reservations:
            locks[hold.account_id] = locks.get(hold.account_id, 0) + hold.amount.ticks
        require(all(account.restricted_ticks == locks.get(account.account_id, 0)
                    for account in close.accounts), "unreconciled reservation locks")
        opening_titles = {asset.asset_id: asset.capacity for asset in self.plan.assets}
        require({asset.asset_id: asset.capacity for asset in close.assets} == opening_titles,
                "title or productive capacity disappeared")
