"""A two-quarter producer menu with cleared sales and warranty service."""

from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.durables import Component, Machine, Market, Plan, RepairOffer, SaleOffer, Warranty, clear_quarter
from lab.durables.model import Delivery, Quarter
from lab.state import Unit

from .menu import BEARING_PREMIUM, BEARING_SAVING, Solution, bearing_saving, expected_margin, solve
from .model import Brand, Buyer, Design, Fixture, Offer, REGION, REPAIR_WAGE_PER_HOUR, Resources, Rules, UNIT


@dataclass(frozen=True, slots=True)
class Movement:
    period: int
    payer: int
    payee: int
    ticks: int
    purpose: str
    buyer: int | None = None


@dataclass(frozen=True, slots=True)
class Service:
    buyer: int
    serial: int
    parent: int
    guarantor: int
    promised_ticks: int
    unsettled_promise_ticks: int
    escrow_paid_ticks: int
    manufacturer_paid_ticks: int
    guarantor_paid_ticks: int
    household_paid_ticks: int
    penalty_due_ticks: int
    penalty_paid_ticks: int
    repair_shop: str | None
    warranty_result: str
    delivery: Delivery

    @property
    def delivered_kg(self):
        return self.delivery.delivered_kg


@dataclass(frozen=True, slots=True)
class Sale:
    buyer: int
    brand: int
    parent: int
    serial: int
    price_ticks: int
    price_baskets: Fraction
    expected_claim_ticks: Fraction


@dataclass(frozen=True, slots=True)
class Result:
    unit: Unit
    market: Solution
    sales: tuple[Sale, ...]
    claims: tuple[Service, ...]
    sales_service: Quarter | None
    closing_machines: tuple[Machine, ...]
    outcomes: tuple[Delivery, ...]
    accounts: tuple[tuple[int, str], ...]
    opening_cash: tuple[tuple[int, int], ...]
    closing_cash: tuple[tuple[int, int], ...]
    journal: tuple[Movement, ...]
    used_resources: Resources
    remaining_resources: Resources
    cash_gap: int

    @property
    def parent_hhi(self):
        if self.sales:
            counts = Counter(row.parent for row in self.sales)
            return sum(Fraction(count, len(self.sales)) ** 2 for count in counts.values())


class _Cash:
    def __init__(self, fixture):
        self.opening = dict(fixture.parent_cash)
        self.opening.update({row.actor: row.cash_ticks for row in fixture.buyers})
        self.names = {actor: 'manufacturer' for actor, _ in fixture.parent_cash}
        self.names.update({row.actor: 'household' for row in fixture.buyers})
        top = max(self.opening, default=0)
        (self.supplier, self.independent, self.authorized, self.guarantor,
         self.clearing, self.technician) = range(top + 1, top + 7)
        self.names.update({self.supplier: 'input supplier', self.independent: 'independent repair',
                           self.authorized: 'authorized repair', self.guarantor: 'guarantor',
                           self.clearing: 'claim clearing', self.technician: 'repair workforce'})
        self.opening.update(dict.fromkeys(self.names.keys() - self.opening.keys(), 0))
        self.opening[self.guarantor] = fixture.guarantor_cash_ticks
        self.escrow = {}
        for number, buyer in enumerate(sorted(fixture.buyers, key=lambda item: item.actor), top + 7):
            self.escrow[buyer.actor] = number
            self.names[number] = f'escrow for buyer {buyer.actor}'
            self.opening[number] = 0
        self.balances = dict(self.opening)
        self.journal = []

    def move(self, period, payer, payee, ticks, purpose, buyer=None):
        if ticks:
            if not 0 < ticks <= self.balances[payer] or payer == payee:
                raise ValueError(f'unfunded or invalid {purpose} by actor {payer}')
            self.balances[payer] -= ticks
            self.balances[payee] += ticks
            self.journal.append(Movement(period, payer, payee, ticks, purpose, buyer))

    def settle(self, quarter):
        users = {machine.serial: machine.user for machine in quarter.machines}
        for row in quarter.payments:
            self.move(quarter.period, row.payer, row.recipient, row.ticks, row.purpose, users.get(row.serial))
        if self.balances != dict(quarter.balances):
            raise ValueError('I01 payments did not close on the producer cash ledger')

    def reconcile(self):
        replay = dict(self.opening)
        for row in self.journal:
            replay[row.payer] -= row.ticks
            replay[row.payee] += row.ticks
        gap = sum(abs(replay[actor] - ticks) for actor, ticks in self.balances.items())
        if gap or self.balances[self.clearing]:
            raise ValueError('unexplained product cash movement')
        return gap


class _Run:
    def __init__(self, fixture, solution):
        self.fixture = fixture
        self.solution = solution
        self.cash = _Cash(fixture)
        self.resources = fixture.resources
        self.sales_period = fixture.sale_period
        self.claim_period = self.sales_period + 1
        self.buyers = {buyer.actor: buyer for buyer in fixture.buyers}
        self.brand = {row.brand: row for row in fixture.brands}
        self.listings = {row.brand: row for row in solution.listings}

    def sell(self):
        cash = self.cash
        when = self.sales_period
        machines, offered, plans, sales = [], [], [], []
        for listing in self.solution.listings:
            startup = self.brand[listing.brand].entry_ticks + listing.offer.design.tooling_ticks
            cash.move(when, listing.parent, cash.supplier, startup, 'entry and tooling')
        for serial, choice in enumerate(self.solution.choices, 1):
            actor = choice.buyer
            buyer = self.buyers[actor]
            if choice.brand is None:
                plans.append(Plan(actor, REGION, buyer.cycles, 'forgo'))
                continue
            listing = self.listings[choice.brand]
            offer = listing.offer
            parent = listing.parent
            cash.move(when, parent, cash.supplier, offer.design.unit_ticks, 'production', actor)
            if offer.independent_access:
                cash.move(when, parent, cash.supplier, self.fixture.rules.disclosure_cost_ticks,
                          'open network support', actor)
            escrow = cash.escrow[actor]
            warranty = Warranty(parent, self.claim_period) if offer.warranty else None
            if warranty:
                cash.move(when, parent, escrow, self.fixture.rules.escrow_ticks, 'escrow deposit', actor)
            contract_value = offer.design.failure * offer.repair_price_ticks if warranty else Fraction(0)
            sales.append(Sale(actor, choice.brand, parent, serial, offer.price_ticks,
                              Fraction(offer.price_ticks, self.resources.basket_ticks), contract_value))
            machines.append(Machine(serial, parent, None, REGION, offer.design.name, when, 2,
                                    (Component('bearing'),), parts_through=self.claim_period, warranty=warranty,
                                    energy_wh_per_cycle=offer.design.energy_wh))
            offered.append(SaleOffer(serial, offer.price_ticks, when))
            plans.append(Plan(actor, REGION, buyer.cycles, 'buy', serial))
            self.resources = replace(self.resources, goods=self.resources.goods - offer.design.goods,
                                     production_slots=self.resources.production_slots - 1)
        cleared = clear_quarter(when, tuple(machines), cash.balances, tuple(plans), Market(sales=tuple(offered)))
        cash.settle(cleared)
        if {event.serial for event in cleared.events if event.kind == 'first_sale'} != {s.serial for s in sales}:
            raise ValueError('product allocation did not settle every selected sale')
        return tuple(sales), cleared

    def choose_shop(self, offer):
        resources = self.resources
        if offer.independent_access and resources.independent_hours >= offer.design.repair_hours:
            return self.cash.independent, 'independent repair'
        if resources.authorized_hours >= offer.design.repair_hours:
            return self.cash.authorized, 'authorized repair'
        return self.cash.authorized, None

    def claim(self, sale, machine, failed):
        cash, when, actor = self.cash, self.claim_period, sale.buyer
        offer = self.listings[sale.brand].offer
        parent, reserve = sale.parent, cash.escrow[actor]
        rules = self.fixture.rules
        buyer = self.buyers[actor]
        if not failed:
            cleared = clear_quarter(when, (machine,), cash.balances, (Plan(actor, REGION, buyer.cycles, 'keep'),))
            cash.settle(cleared)
            cash.move(when, reserve, parent, cash.balances[reserve], 'escrow release', actor)
            return cleared.machines[0], cleared.outcomes[0], None

        machine = replace(machine, components=(replace(machine.components[0], failed=True),))
        provider, shop = self.choose_shop(offer)
        price = offer.repair_price_ticks
        promise = price if offer.warranty else 0
        physical = shop is not None and self.resources.parts > 0
        makers_cash = cash.balances[parent] if parent not in self.fixture.failed_parents else 0
        guarantor_cash = cash.balances[cash.guarantor] if not rules.guarantor_insolvent else 0
        denied = offer.evade and not rules.enforce
        honor = offer.warranty and not denied
        reserved = maker = guaranteed = 0
        if honor and physical:
            reserved = min(price, cash.balances[reserve])
            maker = min(price - reserved, makers_cash)
            guaranteed = min(price - reserved - maker, guarantor_cash)
            if reserved + maker + guaranteed == price:
                cash.move(when, reserve, cash.clearing, reserved, 'escrow repair funding', actor)
                cash.move(when, parent, cash.clearing, maker, 'manufacturer repair funding', actor)
                cash.move(when, cash.guarantor, cash.clearing, guaranteed, 'guarantee repair funding', actor)
            else:
                # One full repair needs the complete funding vector. Keep partial cash in its source.
                reserved = maker = guaranteed = 0
        warranty = Warranty(cash.clearing, when) if honor else None
        machine = replace(machine, warranty=warranty)
        market = Market(repairs=(RepairOffer(REGION, 'bearing', provider, price, self.resources.parts,
                                            when, manufacturer_supply=shop != 'independent repair'),),
                        technician_slots=((REGION, int(shop is not None)),))
        cleared = clear_quarter(when, (machine,), cash.balances,
                                (Plan(actor, REGION, buyer.cycles, 'repair', sale.serial),), market)
        cash.settle(cleared)
        delivery = cleared.outcomes[0]
        repaired = delivery.action_result == 'repaired'
        household = sum(row.ticks for row in cleared.payments if row.payer == actor)
        if repaired:
            cash.move(when, provider, parent, offer.parts_margin_ticks, 'parts markup', actor)
            hours = offer.design.repair_hours
            wages = hours * REPAIR_WAGE_PER_HOUR
            cash.move(when, provider, cash.technician, wages, 'repair wages', actor)
            cash.move(when, provider, cash.supplier, offer.design.repair_ticks - wages, 'repair inputs', actor)
            self.resources = replace(self.resources, parts=self.resources.parts - 1,
                                     independent_hours=self.resources.independent_hours - (
                                         hours if shop == 'independent repair' else 0),
                                     authorized_hours=self.resources.authorized_hours - (
                                         hours if shop == 'authorized repair' else 0))
        elif reserved or maker or guaranteed:
            raise ValueError('booked warranty funding did not purchase repair')
        covered = repaired and reserved + maker + guaranteed == promise and bool(promise)
        remedy_due = rules.penalty_ticks if offer.evade and rules.enforce else 0
        remedy_paid = min(remedy_due, cash.balances[parent]) if parent not in self.fixture.failed_parents else 0
        cash.move(when, parent, actor, remedy_paid, 'enforcement award', actor)
        if covered or not offer.warranty:
            cash.move(when, reserve, parent, cash.balances[reserve], 'escrow release', actor)
        if not offer.warranty:
            status = 'uncovered'
        elif denied:
            status = 'strategic_denial'
        elif covered:
            status = 'covered_after_enforcement' if offer.evade else 'covered'
        elif not physical:
            status = delivery.action_result
        elif rules.guarantor_insolvent:
            status = 'insolvent_guarantor'
        else:
            status = 'unfunded_promise'
        closing_machine = replace(cleared.machines[0], warranty=Warranty(parent, when) if offer.warranty else None)
        return closing_machine, delivery, Service(
            actor, machine.serial, parent, cash.guarantor, promise, 0 if covered else promise,
            reserved, maker, guaranteed, household, remedy_due, remedy_paid, shop if repaired else None,
            status, delivery)

    def report(self, *, sales=(), claims=(), sales_service=None, machines=(), outcomes=()):
        opening = self.fixture.resources
        closing = self.resources
        used = replace(opening, goods=opening.goods - closing.goods,
                       production_slots=opening.production_slots - closing.production_slots,
                       parts=opening.parts - closing.parts,
                       independent_hours=opening.independent_hours - closing.independent_hours,
                       authorized_hours=opening.authorized_hours - closing.authorized_hours)
        cash = self.cash
        return Result(UNIT, self.solution, sales, claims, sales_service, machines, outcomes,
                      tuple(sorted(cash.names.items())), tuple(sorted(cash.opening.items())),
                      tuple(sorted(cash.balances.items())), tuple(cash.journal), used, closing, cash.reconcile())

    def run(self):
        if self.solution.status != 'converged':
            return self.report()
        sales, sales_service = self.sell()
        machines = {row.user: row for row in sales_service.machines}
        sale_by_buyer = {row.buyer: row for row in sales}
        claims, outcomes, closing = [], [], []
        for actor, buyer in sorted(self.buyers.items()):
            if actor in sale_by_buyer:
                machine, outcome, claim = self.claim(sale_by_buyer[actor], machines[actor], actor in self.fixture.faults)
                closing.append(machine)
                outcomes.append(outcome)
                if claim:
                    claims.append(claim)
            else:
                quarter = clear_quarter(self.claim_period, (), self.cash.balances,
                                        (Plan(actor, REGION, buyer.cycles, 'forgo'),))
                outcomes.extend(quarter.outcomes)
        return self.report(sales=sales, claims=tuple(claims), sales_service=sales_service,
                           machines=tuple(closing), outcomes=tuple(outcomes))


def run(fixture: Fixture, *, max_sweeps=30, start='inactive'):
    """Choose a synthetic menu and clear new sales followed by a separate fault tape."""
    return _Run(fixture, solve(fixture, max_sweeps=max_sweeps, start=start)).run()


def example(*, failure=Fraction(1, 10), consolidated=False):
    """Two listed brands, two buyers and one observed bearing fault in the next quarter."""
    sealed = Design('sealed', 600, failure, 240, 2, 2, 600)
    modular = Design('modular', 600 + BEARING_PREMIUM, failure, 240 - BEARING_SAVING, 1, 2, 550)
    reinforced = Design('reinforced', 650, failure / 2, 180, 1, 3, 450, tooling_ticks=5)
    menu = tuple(Offer(design, price) for price in (700, 760) for design in (sealed, modular, reinforced))
    parents = ((10, 4_000),) if consolidated else ((10, 2_000), (20, 2_000))
    return Fixture((Brand(1, 10, menu, 2), Brand(2, 10 if consolidated else 20, menu, 2)),
                   (Buyer(1, 1300, 900, likes_brand=1, preference_ticks=20),
                    Buyer(2, 1300, 900, likes_brand=2, preference_ticks=20)),
                   parents, Resources(6, 3, 2, 4, 4), faults=(1,))
