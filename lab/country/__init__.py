"""A small synthetic country with dated decisions and one settlement ledger."""

from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil, isclose

from lab.bank import BankPolicy, Entry, Payment
from lab.households import (Basket, Budget, Hardship, Household, Housing, Need as ServiceNeed,
                            Outcome, Plan, RentalOffer, Work, aggregate_hardship, clear_quarter)
from lab.ledger import Claim
from lab.market import Lender, Market, Need, Post
from lab.money import Inventory, MoneyEvent, SettlementLedger
from lab.policy import BondBid, FiscalRule, PublicBill, WageTax
from lab.policy.fiscal import Auction, Bond, FiscalEntry, FiscalPosition
from lab.production import Firm, Fixture, Quarter, TraceRow, python_trace
from lab.quotes import Application, BorrowerPath, Ensemble, Funding, Product, Scenario, Segmenter
from lab.state import Account, Actor, Amount, Event, Period, Reservation, Stamp, Unit

from .accounts import (BASE_ASSEMBLY_WAGE, BASE_GOODS_PRICE, BASE_MATERIAL_PRICE, NationalAccounts,
                       national_accounts)


REGION = 'country'
UNIT = Unit('LAB', 'currency', 1)
START = Stamp(Period(0), 0, 0)
HOUSEHOLDS = (1, 2, 3)
FIRM, BANK, TREASURY, BUYER = 4, 5, 6, 7
RESERVE = 'bank-reserve'
FACTORY = 'factory'
TAX_RULE = FiscalRule(Fraction(1, 4), Fraction(1, 2))
PRODUCT = Product('one_year_bullet', 4, 4)
COUPON_BPS = 500
KIT = 2
MATERIAL_LOTS = BASE_GOODS_PRICE // BASE_MATERIAL_PRICE
NEED_GOODS = 3
OPENING_UNITS = 1
BASKET_GOODS = NEED_GOODS + 1  # the housing unit has the same posted price as a good


def _whole(value, lower=0):
    return type(value) is int and value >= lower


@dataclass(frozen=True, slots=True)
class Config:
    regime: str = 'B'
    scale: int = 1
    factory_cash: int = 240
    bank_cash: int = 2_000
    treasury_cash: int = 100
    buyer_cash: int = 400
    initial_materials: int = 100
    initial_goods: int = 4
    price_response: Fraction = Fraction(1, 10)
    wage_response: Fraction = Fraction(1, 5)
    expectation_response: Fraction = Fraction(1, 4)

    def __post_init__(self):
        opening = (self.factory_cash, self.bank_cash, self.treasury_cash, self.buyer_cash,
                   self.initial_materials, self.initial_goods)
        feedback = (self.price_response, self.wage_response, self.expectation_response)
        if (self.regime not in ('B', 'K') or not _whole(self.scale, 1)
                or not all(_whole(value) for value in opening)
                or not all(type(value) in (Fraction, int) and 0 <= value <= 1 for value in feedback)):
            raise ValueError('invalid country configuration')


@dataclass(frozen=True, slots=True)
class Shock:
    productivity: int = 1
    demand: int | None = None
    workers: int = len(HOUSEHOLDS)
    credit_open: bool = True
    bond_target: int = 0
    bond_bid: int = 0
    public_goods: int = 1

    def __post_init__(self):
        if (not _whole(self.productivity, 1) or (self.demand is not None and not _whole(self.demand))
                or not _whole(self.workers) or self.workers > len(HOUSEHOLDS)
                or type(self.credit_open) is not bool
                or not _whole(self.bond_target) or not _whole(self.bond_bid) or not _whole(self.public_goods)):
            raise ValueError('invalid dated country input')


DEFAULT_SHOCKS = (Shock(bond_target=200, bond_bid=200),) + (Shock(),) * 5


@dataclass(frozen=True, slots=True)
class Production:
    capital_open: int
    capital_close: int
    materials_open: int
    materials_close: int
    materials_used: int
    inventory_open: int
    inventory_close: int
    demand: int
    output: int
    desired_workers: int
    employed: tuple[int, ...]
    hired: tuple[int, ...]
    separated: tuple[int, ...]
    binding: str
    real_wage: float
    wage_ticks: int


@dataclass(frozen=True, slots=True)
class Credit:
    requested_ticks: int
    reason: str
    draw_ticks: int
    due_ticks: int
    principal_paid_ticks: int
    interest_paid_ticks: int
    outstanding_ticks: int
    overdue_ticks: int
    quoted_annual_bps: int | None
    incremental_baskets: Fraction | None

    @property
    def service_ticks(self):
        return self.principal_paid_ticks + self.interest_paid_ticks


@dataclass(frozen=True, slots=True)
class QuarterReport:
    quarter: int
    factory: Production
    housing_started: int
    housing_delivered: int
    housing_stock: int
    housing_goods: int
    housing_worker: int | None
    housing_start_reason: str
    work_in_progress_ticks: int
    structures_book_ticks: int
    price_ticks: int
    material_price_ticks: int
    wage_index_ticks: int
    wage_factor: Fraction
    expected_inflation: Fraction
    transaction_cpi_ticks: int | None
    realized_inflation: Fraction | None
    cash_expected_gross_real: Fraction
    cash_realized_gross_real: Fraction | None
    lender_cash_committed_baskets: Fraction
    bond_cash_committed_baskets: Fraction
    construction_cost_baskets: Fraction
    households: tuple[Outcome, ...]
    hardship: Hardship
    payroll_ticks: int
    labour_tax_ticks: int
    benefit_ticks: int
    public_goods_ordered: int
    public_goods_delivered: int
    public_goods_reason: str
    fiscal: FiscalPosition
    bond_auction: Auction | None
    bonds: tuple[Bond, ...]
    public_bills: tuple[PublicBill, ...]
    credit: Credit
    money: Inventory
    close_cash: tuple[tuple[str, int], ...]
    cash_gap_ticks: int
    velocity: Fraction | None
    accounts: NationalAccounts


@dataclass(frozen=True, slots=True)
class CountryRun:
    regime: str
    quarters: tuple[QuarterReport, ...]
    journal: tuple[Entry, ...]
    money_events: tuple[MoneyEvent, ...]
    fiscal_journal: tuple[FiscalEntry, ...]


@dataclass(frozen=True, slots=True)
class _Advance:
    claim: str
    maturity: int
    principal: int
    coupon: int


def run(config: Config = Config(), shocks: tuple[Shock, ...] = DEFAULT_SHOCKS) -> CountryRun:
    """Replay the dated tape from a new opening chart on each call."""
    if type(shocks) is not tuple or not shocks or not all(isinstance(row, Shock) for row in shocks):
        raise ValueError('country needs a nonempty tuple of dated quarter inputs')
    return _Country(config, len(shocks)).run(shocks)


class _Country:
    def __init__(self, config, horizon):
        self.config = config
        self.cash = {f'household-{i}': ticks * config.scale for i, ticks in zip(HOUSEHOLDS, (100, 400, 100))}
        self.cash.update({
            FACTORY: config.factory_cash * config.scale,
            RESERVE: config.bank_cash * config.scale,
            'treasury': config.treasury_cash * config.scale,
            'bond-buyer': config.buyer_cash * config.scale,
        })
        actors = tuple(Actor(i, kind, Period(0), REGION) for i, kind in enumerate(
            ('household', 'household', 'household', 'firm', 'bank', 'treasury', 'investor'), 1))
        accounts = [Account(key, i, self.amount(ticks), instrument='reserve' if key == RESERVE else 'cash')
                    for i, (key, ticks) in enumerate(self.cash.items(), 1)]
        claims = []

        def pair(key, holder, debtor, instrument):
            accounts.extend((Account(key, holder, self.amount(0), instrument=instrument, issuer_or_outside=debtor),
                             Account(f'{key}-debt', debtor, self.amount(0), instrument='liability',
                                     issuer_or_outside=debtor)))
            claims.append(Claim(key, key, f'{key}-debt'))

        pair('settlement-deposit', FIRM, BANK, 'deposit')
        for quarter in range(1, horizon + 1):
            pair(f'working-capital-{quarter}', BANK, FIRM, 'loan')
        self.ledger = SettlementLedger(
            regime=config.regime, actors=actors, accounts=tuple(accounts), claims=tuple(claims),
            unit=UNIT, as_of=START, policies={BANK: BankPolicy()}, treasury_cash='treasury')
        self.fiscal = self.ledger.fiscal
        self.households = tuple(Household(i, people, REGION, self.cash[self.wallet(i)],
                                          Housing('rental', 1, BASE_GOODS_PRICE * config.scale) if i == 1 else None)
                                for i, people in zip(HOUSEHOLDS, (1, 2, 1)))
        self.firm = Firm(1, 1, 0, 4, 1, MATERIAL_LOTS, 2, 0, BASE_GOODS_PRICE, 24,
                         config.initial_materials / MATERIAL_LOTS, config.initial_goods)
        self.employed = ()
        self.demand = 9
        self.price_pressure = Fraction(0)
        self.wage_factor = Fraction(1)
        self.expectation = Fraction(0)
        self.wage_index = BASE_GOODS_PRICE
        self.last_cpi = None
        self.opening_money = self.ledger.inventory().transaction_money
        self.stock = OPENING_UNITS
        self.construction = None
        self.structures_book = 0
        self.advances = []

    @staticmethod
    def wallet(actor):
        return f'household-{actor}'

    @staticmethod
    def amount(ticks):
        return Amount(ticks, UNIT)

    def event(self, kind, actor=0):
        self.sequence += 1
        return Event(f'{self.quarter}:{self.sequence}', Stamp(Period(self.quarter), 0, self.sequence),
                     kind, actor, 'synthetic-country')

    def move(self, source, target, ticks):
        self.cash[source] -= ticks
        self.cash[target] += ticks

    def pay(self, kind, actor, source, target, ticks, *, reserve=False):
        if not ticks:
            return
        event = self.event(kind, actor)
        if reserve:
            hold = Reservation(f'hold:{event.event_id}', source, event.event_id, self.amount(ticks),
                               event.when, replace(event.when, sequence=event.when.sequence + 2))
            self.ledger.reserve(event, hold)
            self.ledger.settle_reserved(self.event(kind, actor), hold.reservation_id, target)
        else:
            self.ledger.transfer(event, Payment(event.event_id, actor, source, target, self.amount(ticks)))
        self.move(source, target, ticks)

    def service_advances(self):
        due = principal_paid = interest_paid = 0
        live = []
        for row in self.advances:
            if row.maturity <= self.quarter:
                cash = self.cash[FACTORY]
                due += row.principal + row.coupon
                interest = min(cash, row.coupon)
                principal = min(cash - interest, row.principal)
                if principal or interest:
                    self.ledger.repay(self.event('credit-service', FIRM), row.claim, FACTORY,
                                      self.amount(principal), interest=self.amount(interest))
                    self.move(FACTORY, RESERVE, principal + interest)
                principal_paid += principal
                interest_paid += interest
                row = replace(row, principal=row.principal - principal, coupon=row.coupon - interest)
            if row.principal:
                live.append(row)
        self.advances = live
        return due, principal_paid, interest_paid

    def lend(self, shock, required):
        scale = self.config.scale
        missing = max(0, required - self.cash[FACTORY])
        # Lot sizes make the fixed bullet quote and its actual coupon exact on the grid.
        principal = ceil(Fraction(missing, 20 * scale)) * 20 * scale
        if not principal:
            return 0, 'cash_sufficient', 0, None, None
        if any(row.maturity <= self.quarter for row in self.advances):
            return principal, 'prior_credit_arrears', 0, None, None
        event = self.event('credit-origination', BANK)
        app = Application(f'working-capital-{self.quarter}', event.when, START, 'working-capital', REGION,
                          principal, 600 * scale, Fraction(1, 4), Fraction(1, 4), Fraction(0))
        segmenter = Segmenter(START, (), (), ())
        segment = segmenter.classify(app)
        # Opening synthetic underwriting tape is separate from realized future sales.
        path = BorrowerPath(501, (800 * scale,) * 4, (0, 0, 0, 2_000 * scale))
        training = Ensemble('synthetic-standing-quote', 'training', START, segment, (
            Scenario('standing-repayment', Fraction(1), path, (400 * scale,) * 5),))
        lenders = ()
        posts = ()
        if shock.credit_open:
            available = self.ledger.spendable_ticks(RESERVE, event.when)
            if available != self.cash[RESERVE]:
                raise ValueError('named lending reserve does not reconcile')
            lenders = (Lender(BANK, RESERVE, Funding(UNIT, available, 4), (training,), (COUPON_BPS,)),)
            posts = (Post(BANK, segment, COUPON_BPS),)
        clear = Market(event.when, segmenter, PRODUCT, (Need(FIRM, 0, app, path),), lenders).clear(posts)
        reason = clear.decisions[0].reason
        if not clear.intents:
            return principal, reason, 0, None, None
        intent, = clear.intents
        offer = intent.offer
        if (intent.funding_account != RESERVE or intent.lender_id != BANK
                or offer.principal_ticks != principal or intent.loan_cost_reserve_ticks
                or principal > self.ledger.spendable_ticks(RESERVE, event.when)):
            raise ValueError('credit allocation does not have the named resources')
        # E02 values a prefunded investor. The actual bank books a loan and disburses to
        # outside cash in one event, draining its reserves and leaving no new deposit.
        self.ledger.originate(event, app.need_id, 'settlement-deposit', self.amount(principal), destination=FACTORY)
        self.move(RESERVE, FACTORY, principal)
        self.advances.append(_Advance(app.need_id, self.quarter + PRODUCT.expiry_quarters, principal,
                                      principal * offer.coupon_bps // 10_000))
        return principal, reason, principal, offer.coupon_bps, intent.expected_marginal_baskets

    def production(self, technology, demand, workers):
        opening = replace(technology, employment=min(len(self.employed), workers))
        tape = Quarter(1, (demand,), 0, float(self.expectation), self.wage_index, BASE_GOODS_PRICE,
                       (self.firm.price,), (0,), (0,), (0,))
        row, = python_trace(Fixture((opening,), (tape,), ((1,),), 0, workers))
        return row

    def wage(self, row: TraceRow):
        # F01 wage is real. Convert once using last observed CPI, then quote a four-tick
        # grid so the exact quarter tax remains homogeneous under scaling.
        return 4 * round(row.wage * self.wage_index / 4) * self.config.scale

    def choose_factory(self, tech, demand, workers, planned):
        if demand and self.firm.materials and self.firm.capital:
            for count in range(min(workers, planned.desired_workers), 0, -1):
                row = self.production(tech, demand, count)
                wage = self.wage(row)
                if wage and row.employment * wage <= self.cash[FACTORY]:
                    return row, wage
        return None, 0

    def public_service(self, bills=(), *, goods=False):
        entry = self.fiscal.service(self.event('public-goods' if goods else 'public-service'), bills)
        for row in entry.flows:
            self.move(row.source, row.destination, row.paid_ticks)
        return entry

    def issue_bonds(self, shock):
        if not shock.bond_target:
            return None
        # The dated financing target and the independently capped bid can diverge.
        target = self.amount(shock.bond_target * self.config.scale)
        bid = self.amount(shock.bond_bid * self.config.scale)
        bids = (BondBid('standing-bid', BUYER, 'bond-buyer', bid, Fraction(0)),) if bid.ticks else ()
        issue = self.fiscal.auction(self.event('bond-auction'), target, Period(self.quarter + 2),
                                    bids, max_coupon=Fraction(0))
        for row in issue.allocations:
            self.move(row.source, row.destination, row.paid_ticks)
        return issue

    def serve_households(self, earnings, benefits, price, goods):
        budget = {}
        for state in self.households:
            person = state.household_id
            state = replace(state, housing=Housing('rental', 1, price) if state.housing else None)
            needs = (ServiceNeed('housing', 1, price, Fraction(1, 2)),
                     ServiceNeed('goods', NEED_GOODS, price, Fraction(1, 2)))
            take_home = earnings[person]
            work = Work(1, take_home) if take_home else Work(0, 0)
            budget[person] = Budget(state, Basket(REGION, state.people, needs), work,
                                    transfers_ticks=benefits[person])
            if budget[person].cash_ticks != self.cash[self.wallet(person)]:
                raise ValueError('D04 budget does not match settled household cash')

        occupied = sum(row.state.housing is not None and row.cash_ticks >= price for row in budget.values())
        vacancies = self.stock - occupied
        outcomes = []
        attempted_goods = 0
        priority = sorted(budget, key=lambda i: (budget[i].state.rental_requested_at
                                                 if budget[i].state.rental_requested_at is not None
                                                 else self.quarter, i))
        for actor in priority:
            row = budget[actor]
            housing = Housing('rental', 1, price)
            offer = RentalOffer(REGION, housing, vacancies)
            row = replace(row, basket=replace(row.basket, needs=(row.basket.needs[0],
                                                                  replace(row.basket.needs[1], available=goods))))
            outcome, = clear_quarter(self.quarter, (Plan(row, seek_rental=True),), (offer,))
            rent, purchase = outcome.delivered
            attempted_goods += min(NEED_GOODS, (row.cash_ticks - rent.paid_ticks) // price)
            vacancies -= outcome.housing_reason == 'rehoused'
            goods -= purchase.quantity
            self.pay('rent', actor, self.wallet(actor), FACTORY, rent.paid_ticks, reserve=True)
            self.pay('household-goods', actor, self.wallet(actor), FACTORY, purchase.paid_ticks, reserve=True)
            if self.cash[self.wallet(actor)] != outcome.state.liquid_ticks:
                raise ValueError('D04 closing cash does not match purchases')
            outcomes.append(outcome)
        outcomes.sort(key=lambda row: row.state.household_id)
        if sum(row.state.housing is not None for row in outcomes) > self.stock:
            raise ValueError('housing allocation exceeds stock')
        return tuple(outcomes), goods, attempted_goods

    def run(self, shocks):
        reports = tuple(self.step(index, shock) for index, shock in enumerate(shocks, 1))
        return CountryRun(self.config.regime, reports, self.ledger.journal,
                          self.ledger.money_events, self.fiscal.journal)

    def step(self, quarter, shock):
        self.quarter, self.sequence = quarter, 0
        journal_start = len(self.ledger.journal)
        scale = self.config.scale
        period = Period(quarter)
        delivered = int(self.construction is not None)
        if delivered:
            self.stock += 1
            self.structures_book += self.construction
            self.construction = None

        debt_due, principal_paid, interest_paid = self.service_advances()
        first_service = self.public_service()
        demand = self.demand if shock.demand is None else shock.demand
        tech = replace(self.firm, base_productivity=4 * shock.productivity,
                       base_wage=2 * float(self.wage_factor))
        planned = self.production(tech, demand, len(HOUSEHOLDS))
        pressure = self.config.price_response * self.price_pressure
        posted = max(1, round(planned.posted_price * (1 + pressure)))
        price = posted * scale
        project_available = self.stock == OPENING_UNITS
        assembly_wage = BASE_ASSEMBLY_WAGE * scale
        desired = min(shock.workers, planned.desired_workers)
        quote = None
        if desired and demand and self.firm.materials and self.firm.capital:
            quote = self.production(tech, demand, desired)
        planned_wage = self.wage(quote) if quote else 0
        planned_employment = quote.employment if planned_wage else 0
        planned_output = _physical(quote.output) if planned_wage else 0
        payroll_plan = planned_wage * planned_employment
        if (project_available and planned_employment < shock.workers
                and self.firm.inventory + planned_output >= KIT):
            payroll_plan += assembly_wage
        requested, credit_reason, draw, coupon, marginal = self.lend(shock, payroll_plan)
        row, wage = self.choose_factory(tech, demand, shock.workers, planned)
        output = _physical(row.output) if row else 0
        materials_open = _physical(self.firm.materials * MATERIAL_LOTS)
        materials_close = _physical(row.materials_close * MATERIAL_LOTS) if row else materials_open
        capital_close = _physical(row.capital_close) if row else self.firm.capital
        opening_goods = self.firm.inventory
        goods = opening_goods + output
        retained = self.employed[:row.employment] if row else ()
        available = tuple(i for i in HOUSEHOLDS if i not in retained)
        hires = available[:row.employment - len(retained)] if row else ()
        employed = tuple(sorted(retained + hires))
        separated = tuple(i for i in self.employed if i not in employed)
        gross = Counter(dict.fromkeys(employed, wage))
        for actor in employed:
            self.pay('factory-wage', FIRM, FACTORY, self.wallet(actor), wage)

        assembly_worker = None
        assembly_goods = investment = 0
        if not project_available:
            housing_reason = 'project_complete'
        elif len(employed) >= shock.workers:
            housing_reason = 'no_assembly_worker'
        elif goods < KIT:
            housing_reason = 'no_assembly_kit'
        elif self.cash[FACTORY] < assembly_wage:
            housing_reason = 'unfunded_assembly'
        else:
            housing_reason = 'started'
            assembly_worker = next(i for i in HOUSEHOLDS if i not in employed)
            self.pay('assembly-wage', FIRM, FACTORY, self.wallet(assembly_worker), assembly_wage)
            gross[assembly_worker] = assembly_wage
            goods -= KIT
            assembly_goods = KIT
            investment = KIT * price + assembly_wage
            self.construction = investment

        taxes = self.fiscal.collect_taxes(self.event('labour-tax'), tuple(
            WageTax(f'wage:{quarter}:{actor}', self.wallet(actor), self.amount(amount))
            for actor, amount in gross.items()), TAX_RULE)
        tax_by_wallet = Counter()
        for flow in taxes.flows:
            self.move(flow.source, flow.destination, flow.paid_ticks)
            tax_by_wallet[flow.source] += flow.paid_ticks
        net = Counter({actor: amount - tax_by_wallet[self.wallet(actor)] for actor, amount in gross.items()})
        auction = self.issue_bonds(shock)
        promised = TAX_RULE.benefit_ticks(2 * self.wage_index * scale)
        benefits = tuple(PublicBill(f'benefit:{quarter}:{actor}', 'benefit', self.wallet(actor), period,
                                    self.amount(promised)) for actor in HOUSEHOLDS if not gross[actor])
        second_service = self.public_service(benefits)
        # Opening service can also clear a late benefit. Both windows precede D04 orders.
        benefit_income = Counter({actor: sum(flow.paid_ticks for entry in (first_service, second_service)
                                             for flow in entry.flows if flow.destination == self.wallet(actor))
                                  for actor in HOUSEHOLDS})

        public_goods = min(shock.public_goods, goods, self.cash['treasury'] // price)
        public_reason = 'settled'
        if not shock.public_goods:
            public_reason = 'not_ordered'
        elif public_goods < shock.public_goods:
            public_reason = 'stockout' if public_goods == goods else 'unfunded_order'
        public_ticks = 0
        if public_goods:
            bill = PublicBill(f'public-goods:{quarter}', 'purchases', FACTORY, period,
                              self.amount(public_goods * price))
            fiscal_goods = self.public_service((bill,), goods=True)
            public_ticks = next(flow.paid_ticks for flow in fiscal_goods.flows if flow.reference == bill.bill_id)
            if public_ticks != bill.amount.ticks:
                raise ValueError('public goods did not settle in full')
            goods -= public_goods

        households, goods, orders = self.serve_households(net, benefit_income, price, goods)
        if row:
            binding = row.binding
        elif not demand:
            binding = 'idle_no_demand'
        elif not materials_open:
            binding = 'idle_no_materials'
        elif not shock.workers:
            binding = 'idle_no_workers'
        else:
            binding = 'idle_unfunded_payroll'
        factory = Production(
            self.firm.capital, capital_close, materials_open, materials_close, output,
            opening_goods, goods, demand, output, planned.desired_workers, employed, hires, separated,
            binding, row.wage if row else 0.0, wage)
        if factory.materials_close != factory.materials_open - factory.materials_used:
            raise ValueError(f'quarter {quarter}: production material stock did not close')

        entries = self.ledger.journal[journal_start:]
        input_price = max(1, round(Fraction(posted * BASE_MATERIAL_PRICE, BASE_GOODS_PRICE))) * scale
        try:
            accounts = national_accounts(
                entries=entries, public_ticks=public_ticks, factory=factory, price=price,
                input_price=input_price, housing_goods=assembly_goods,
                housing_started=int(assembly_worker is not None), investment_ticks=investment,
                public_goods=public_goods, households=households)
        except ValueError as error:
            raise ValueError(f'quarter {quarter}: {error}') from error
        self.ledger.reconcile()
        position = self.fiscal.reconcile()
        portfolio = sum(row.principal for row in self.advances)
        if (any(self.ledger.account(row.claim).balance.ticks != row.principal for row in self.advances)
                or portfolio != self.ledger.bank_balance(BANK).loans
                or self.ledger.account('settlement-deposit').balance.ticks
                or self.ledger.reservations
                or any(entry.stock_change for entry in entries)):
            raise ValueError(f'quarter {quarter}: credit, reservations or settlement stock did not close')
        cash = tuple(sorted((key, self.ledger.account(key).balance.ticks) for key in self.cash))
        gap = sum(abs(ticks - self.cash[key]) for key, ticks in cash)
        if gap:
            raise ValueError(f'quarter {quarter}: unexplained cash movement of {gap} ticks')
        money = self.ledger.inventory()
        final_spending = accounts.household_goods_ticks + accounts.rental_services_ticks + public_ticks
        average_money = Fraction(self.opening_money + money.transaction_money, 2)
        self.opening_money = money.transaction_money

        rents = sum(outcome.delivered[0].quantity for outcome in households)
        purchases = sum(outcome.delivered[1].quantity for outcome in households)
        if (accounts.rental_services_ticks != rents * price or
                accounts.household_goods_ticks != purchases * price):
            raise ValueError(f'quarter {quarter}: paid household services differ from deliveries')
        observed = None
        if rents and purchases:
            observed = accounts.rental_services_ticks // rents
            observed += NEED_GOODS * (accounts.household_goods_ticks // purchases)
        change = Fraction(observed, self.last_cpi) - 1 if observed and self.last_cpi else None
        bond_funding = sum(row.face_ticks for row in auction.bonds) if auction else 0
        basket_ticks = BASKET_GOODS * price
        report = QuarterReport(
            quarter, factory, int(assembly_worker is not None), delivered, self.stock,
            assembly_goods, assembly_worker, housing_reason, self.construction or 0, self.structures_book,
            price, input_price, self.wage_index * scale, self.wage_factor, self.expectation, observed, change,
            1 / (1 + self.expectation), 1 / (1 + change) if change is not None else None,
            Fraction(draw, basket_ticks), Fraction(bond_funding, basket_ticks),
            Fraction(investment, basket_ticks), households, aggregate_hardship(households),
            sum(gross.values()), sum(tax_by_wallet.values()), sum(benefit_income.values()),
            shock.public_goods, public_goods, public_reason, position, auction, self.fiscal.bonds, self.fiscal.bills,
            Credit(requested, credit_reason, draw, debt_due, principal_paid, interest_paid, portfolio,
                   sum(row.principal + row.coupon for row in self.advances if row.maturity <= quarter),
                   coupon, marginal),
            money, cash, gap, final_spending / average_money if average_money else None, accounts)

        self.households = tuple(outcome.state for outcome in households)
        self.firm = replace(self.firm, capital=capital_close, materials=materials_close / MATERIAL_LOTS, inventory=goods,
                            price=posted, employment=len(employed))
        self.employed = employed
        self.demand = orders + shock.public_goods + (KIT if self.stock == OPENING_UNITS and not investment else 0)
        shortage = orders - sum(outcome.delivered[1].quantity for outcome in households)
        self.price_pressure = max(Fraction(-1), min(Fraction(1), Fraction(shortage - goods, max(1, orders))))
        tightness = Fraction(len(gross), len(HOUSEHOLDS)) - Fraction(2, 3)
        self.wage_factor *= 1 + self.config.wage_response * tightness
        if change is not None:
            self.expectation += self.config.expectation_response * (change - self.expectation)
        self.last_cpi = observed
        if observed is not None:
            self.wage_index = posted
        return report


def _physical(value):
    whole = round(value)
    if whole < 0 or not isclose(value, whole, rel_tol=0, abs_tol=1e-9):
        raise ValueError('production left the whole-good country fixture')
    return whole
