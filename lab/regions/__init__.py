"""J02 synthetic regions in national fiat, a fiat union, or a fixed-base union."""

from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.contracts import quarterly_coupon
from lab.ledger import Claim, require
from lab.policy import RateRule
from lab.state import Account, Actor, Amount, Event, Period, Stamp, Unit

from .book import RegionalLedger
from .fx import FXResult, clear_orders
from .policy import decide
from .vintage import Recipe, Vintage

START = Stamp(Period(0), 0, 0)


def _name(value):
    return type(value) is str and bool(value.strip())


def _whole(value, minimum=0):
    return type(value) is int and value >= minimum


@dataclass(frozen=True, slots=True)
class Region:
    name: str
    home: Unit
    cash: tuple[Amount, ...]
    goods: tuple[Amount, ...]
    reserves: tuple[Amount, ...] = ()
    policy_weight: int = 1


@dataclass(frozen=True, slots=True)
class TradeOrder:
    order_id: str
    seller: str
    buyer: str
    good: Unit
    quantity: int
    price: Amount


@dataclass(frozen=True, slots=True)
class Delivery:
    order: TradeOrder
    quantity: int
    reason: str

    @property
    def unpaid_quantity(self):
        return self.order.quantity - self.quantity

    @property
    def paid_ticks(self):
        return self.quantity * self.order.price.ticks


@dataclass(frozen=True, slots=True)
class Production:
    region: str
    recipe: Recipe
    requested_batches: int
    batches: int
    inputs: tuple[Amount, ...]
    output: Amount


@dataclass(frozen=True, slots=True)
class Debt:
    debt_id: str
    lender: str
    borrower: str
    principal: Amount
    due: Period
    spread: Fraction = Fraction(0)


@dataclass(frozen=True, slots=True)
class DebtPayment:
    terms: Debt
    principal_paid: int
    coupon_paid: int
    principal_due: int
    coupon_due: int

    @property
    def arrears(self):
        return self.principal_due + self.coupon_due - self.principal_paid - self.coupon_paid


@dataclass(frozen=True, slots=True)
class DebtMark:
    terms: Debt
    ticks: int
    quote_value: Fraction
    currency_revaluation: Fraction
    annual_rate: Fraction | None
    principal_arrears_ticks: int
    coupon_arrears_ticks: int

    @property
    def arrears_ticks(self):
        return self.principal_arrears_ticks + self.coupon_arrears_ticks


@dataclass(frozen=True, slots=True)
class _Advance:
    last_accrued: int
    draw_rate: Fraction
    coupon_due: int = 0
    remainder: Fraction = Fraction(0)


@dataclass(frozen=True, slots=True)
class Record:
    event: Event
    detail: object


@dataclass(frozen=True, slots=True)
class Position:
    region: str
    cash: tuple[Amount, ...]
    reserves: tuple[Amount, ...]
    inventory: tuple[Amount, ...]
    net_foreign_claims: tuple[Amount, ...]
    net_coupon_claims: tuple[Amount, ...]
    trade_balance: tuple[Amount, ...]
    current_account: tuple[Amount, ...]
    net_foreign_claims_quote: Fraction


@dataclass(frozen=True, slots=True)
class Snapshot:
    when: Stamp
    regime: str
    vintage: str
    regions: tuple[Position, ...]
    stocks: tuple[Amount, ...]
    issuer_liabilities: tuple[Amount, ...]
    debt: tuple[DebtMark, ...]
    rate: Fraction
    stale: bool


class RegionalWorld:
    """A serial, explicitly funded three-region reference on the shared B03 ledger."""

    def __init__(self, regime: str, units: tuple[Unit, ...], regions: tuple[Region, ...], vintage: Vintage,
                 debts: tuple[Debt, ...] = (), *, price_grid=(), opening_rate=Fraction(1),
                 rule=RateRule(), as_of=START):
        require(regime in {'N', 'F', 'B'} and type(units) is tuple and len(units) == (2 if regime == 'N' else 1)
                and all(isinstance(unit, Unit) and unit.dimension == 'currency' for unit in units)
                and len({unit.code for unit in units}) == len(units)
                and isinstance(as_of, Stamp) and isinstance(rule, RateRule)
                and isinstance(vintage, Vintage) and isinstance(debts, tuple), 'invalid regional configuration')
        require(isinstance(regions, tuple) and all(isinstance(row, Region) and _name(row.name)
                    and row.home in units and _whole(row.policy_weight, 1) for row in regions)
                and len({row.name for row in regions}) == len(regions)
                and {row.home for row in regions} == set(units), 'invalid regional currency concordance')
        require(type(opening_rate) in (int, Fraction) and opening_rate > 0, 'invalid opening exchange rate')
        grid = tuple(price_grid)
        require((regime == 'N' and bool(grid) and all(type(x) in (int, Fraction) and x > 0 for x in grid))
                or (regime != 'N' and not grid and opening_rate == 1), 'invalid exchange price grid for regime')
        self._regime = regime
        self._units = units
        self._when = as_of
        self._rate = Fraction(opening_rate)
        self._stale = regime == 'N'
        self._grid = grid
        self._rule = rule
        self._regions = {row.name: row for row in sorted(regions, key=lambda row: row.name)}
        self._recipes = vintage.bind(self._regions)
        self._vintage = vintage.vintage_id
        self._authorities = {}
        self._wallets = {}
        self._owner_ids = {}
        self._inventory = Counter()
        self._goods = {}
        self._opening_money = Counter()
        self._debts = {}
        self._advances = {}
        self._policy = {}
        self._trade_ids = set()
        self._journal = []

        actors, accounts, claims, opening = [], [], [], {}

        def actor(kind, region):
            key = len(actors) + 1
            actors.append(Actor(key, kind, as_of.period, region))
            return key

        if regime in {'N', 'F'}:
            self._authorities = {unit: actor('issuer', unit.code) for unit in units}
        for row in self._regions.values():
            for reserve, balances in ((False, row.cash), (True, row.reserves)):
                owner = actor('reserve_manager' if reserve else 'region', row.name)
                self._owner_ids[row.name, reserve] = owner
                require(isinstance(balances, tuple) and all(isinstance(x, Amount) and x.unit in units and x.ticks >= 0
                                                           for x in balances)
                        and len({x.unit for x in balances}) == len(balances), 'invalid regional wallet allocation')
                allocation = {x.unit: x.ticks for x in balances}
                for index, unit in enumerate(units):
                    key = f'wallet:{owner}:{index}'
                    issuer = self._authorities.get(unit)
                    self._wallets[row.name, reserve, unit] = key
                    accounts.append(Account(key, owner, Amount(0, unit), issuer_or_outside=issuer,
                                            instrument='reserve' if reserve else 'cash'))
                    ticks = allocation.get(unit, 0)
                    if ticks:
                        opening[key] = ticks
                        self._opening_money[row.name, unit] += ticks
                    if issuer is not None:
                        liability = f'base-debt:{owner}:{index}'
                        accounts.append(Account(liability, issuer, Amount(0, unit), instrument='liability',
                                                issuer_or_outside=issuer))
                        claims.append(Claim(f'base:{owner}:{index}', key, liability))
            require(isinstance(row.goods, tuple), 'regional goods must be immutable opening rows')
            goods = set()
            for good in row.goods:
                self._register_good(good)
                require(good.unit not in goods, 'duplicate regional goods stock')
                goods.add(good.unit)
                self._inventory[row.name, good.unit] = good.ticks
        for recipe in self._recipes.values():
            for good in (*recipe.inputs, recipe.output):
                self._register_good(good)
        self._opening_goods = self._inventory.copy()
        for debt in debts:
            require(isinstance(debt, Debt) and _name(debt.debt_id) and debt.debt_id not in self._debts
                    and isinstance(debt.principal, Amount) and debt.principal.unit in units
                    and debt.principal.ticks > 0 and isinstance(debt.due, Period) and debt.due > as_of.period
                    and type(debt.spread) in (int, Fraction) and debt.spread >= 0, 'invalid regional debt')
            lender, borrower = self._parties(debt.lender, debt.borrower)
            key, unit = debt.debt_id, debt.principal.unit
            accounts.extend((Account(f'debt-asset:{key}', lender, Amount(0, unit), instrument='loan',
                                     issuer_or_outside=borrower),
                             Account(f'debt-liability:{key}', borrower, Amount(0, unit), instrument='liability',
                                     issuer_or_outside=borrower)))
            claims.append(Claim(self._claim_id(key), f'debt-asset:{key}', f'debt-liability:{key}'))
            self._debts[key] = debt
        self._book = RegionalLedger(actors=tuple(actors), accounts=tuple(accounts), claims=tuple(claims),
                                    opening=opening, as_of=as_of)

    def _register_good(self, row):
        require(isinstance(row, Amount) and row.unit.dimension == 'goods' and row.ticks >= 0
                and self._goods.setdefault(row.unit.code, row.unit) == row.unit,
                'invalid physical goods quantity or convention')

    def _parties(self, first, second):
        require(_name(first) and _name(second) and first in self._regions and second in self._regions
                and first != second, 'trade or credit requires two named, distinct regions')
        return self._owner_ids[first, False], self._owner_ids[second, False]

    @staticmethod
    def _claim_id(debt_id):
        return f'regional-debt:{debt_id}'

    def _event(self, when, kind, actor=0):
        require(isinstance(when, Stamp) and when > self._when, 'regional event must advance the stamp')
        if self._regime != 'B':
            for key, advance in self._advances.items():
                finish = min(when.period.quarter - 1, self._debts[key].due.quarter)
                needed = finish - advance.last_accrued
                if needed > 0 and self._ticks(f'debt-asset:{key}'):
                    posted = sum(advance.last_accrued < q <= finish for q in self._policy)
                    require(posted == needed, 'cannot skip an outstanding debt policy quarter')
        return Event(f'regions:{len(self._journal) + 1}', when, kind, actor, 'synthetic regional comparison')

    def _record(self, event, detail):
        self._journal.append(Record(event, detail))
        self._when = event.when
        return detail

    def _wallet(self, region, unit, reserve=False):
        return self._wallets[region, reserve, unit]

    def _ticks(self, key):
        return self._book.account(key).balance.ticks

    def _cash(self, region, unit, reserve=False):
        return self._ticks(self._wallet(region, unit, reserve))

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def settlement_journal(self):
        return self._book.journal

    def exchange(self, when: Stamp, orders=(), *, controls=None):
        """Submit funded private or reserve orders in a dated national-currency window."""
        require(self._regime == 'N', 'a currency union has no internal FX window')
        event = self._event(when, 'fx')
        funds = {(region, reserve): tuple(self._cash(region, unit, reserve) for unit in self._units)
                 for region, reserve in self._owner_ids}
        result = clear_orders(orders, funds, self._grid, self._rate, controls=controls)
        if result.matches:
            self._book.exchange(event, result.matches, self._wallets, self._units)
        self._rate, self._stale = result.rate, result.stale
        return self._record(event, result)

    def open_policy(self, when: Stamp, releases=()):
        event = self._event(when, 'policy')
        quarter = when.period.quarter
        require(quarter not in self._policy and (not self._policy or quarter > max(self._policy)),
                'policy already set for the quarter')
        preceding = self._policy[max(self._policy)] if self._policy else ()
        previous = {row.currency: row.decision.annual_rate for row in preceding}
        groups = {unit: tuple(name for name, row in self._regions.items() if row.home == unit)
                  for unit in self._units}
        weights = {name: row.policy_weight for name, row in self._regions.items()}
        decisions = () if self._regime == 'B' else decide(
            when, groups, tuple(releases), weights,
            {unit: previous.get(unit, Fraction(3, 100)) for unit in self._units}, self._rule)
        self._policy[quarter] = decisions
        return self._record(event, decisions)

    def produce(self, when: Stamp, region: str, industry: str, batches: int):
        recipe = self._recipes.get((region, industry))
        require(recipe is not None and _whole(batches, 1), 'unknown industry or invalid output order')
        event = self._event(when, 'production', self._owner_ids[region, False])
        made = min(batches, *(self._inventory[region, x.unit] // x.ticks for x in recipe.inputs))
        inputs = tuple(replace(x, ticks=x.ticks * made) for x in recipe.inputs)
        output = replace(recipe.output, ticks=recipe.output.ticks * made)
        for row in inputs:
            self._inventory[region, row.unit] -= row.ticks
        self._inventory[region, output.unit] += output.ticks
        return self._record(event, Production(region, recipe, batches, made, inputs, output))

    def trade(self, when: Stamp, order: TradeOrder, *, interrupted=False):
        """Deliver and pay together in the exporter's invoice currency, within available stocks."""
        require(isinstance(order, TradeOrder) and _name(order.order_id) and order.order_id not in self._trade_ids
                and isinstance(order.good, Unit) and self._goods.get(order.good.code) == order.good
                and _whole(order.quantity, 1) and isinstance(order.price, Amount)
                and order.price.ticks > 0 and type(interrupted) is bool, 'invalid or duplicate regional order')
        _, buyer = self._parties(order.seller, order.buyer)
        require(order.price.unit == self._regions[order.seller].home, 'invoice must use exporter home currency')
        event = self._event(when, 'delivery', buyer)
        unit = order.price.unit
        from_wallet = self._wallet(order.buyer, unit)
        source_goods = order.seller, order.good
        stock = self._inventory[source_goods]
        budget = self._ticks(from_wallet) // order.price.ticks
        qty = 0 if interrupted else min(order.quantity, stock, budget)
        if interrupted:
            reason = 'interruption'
        elif qty == order.quantity:
            reason = 'delivered'
        else:
            reason = 'cash' if budget <= stock else 'inventory'
        delivery = Delivery(order, qty, reason)
        if qty:
            self._book.transfer(event, event.event_id, from_wallet, self._wallet(order.seller, unit),
                                Amount(delivery.paid_ticks, unit))
            self._inventory[source_goods] -= qty
            self._inventory[order.buyer, order.good] += qty
        self._trade_ids.add(order.order_id)
        return self._record(event, delivery)

    def _debt(self, debt_id):
        debt = self._debts.get(debt_id)
        require(debt is not None, 'unknown regional debt')
        return debt

    def fund_debt(self, when: Stamp, debt_id: str):
        debt = self._debt(debt_id)
        event = self._event(when, 'debt_draw', self._owner_ids[debt.lender, False])
        require(debt_id not in self._advances and when.period < debt.due, 'debt must draw once before maturity')
        unit = debt.principal.unit
        self._book.originate(event, self._claim_id(debt_id), self._wallet(debt.borrower, unit),
                             debt.principal, funding=self._wallet(debt.lender, unit))
        self._advances[debt_id] = _Advance(when.period.quarter, self._rate)
        return self._record(event, debt)

    def _policy_rate(self, unit, quarter):
        if self._regime == 'B':
            return Fraction(0)
        batch = self._policy.get(quarter)
        require(batch is not None, 'debt coupon requires a dated policy decision')
        return next(row.decision.annual_rate for row in batch if row.currency == unit)

    def service_debt(self, when: Stamp, debt_id: str):
        debt = self._debt(debt_id)
        event = self._event(when, 'debt_service', self._owner_ids[debt.borrower, False])
        advance = self._advances.get(debt_id)
        require(advance is not None, 'debt has not been funded')
        face = self._ticks(f'debt-asset:{debt_id}')
        require(face or advance.coupon_due, 'no debt left to service')
        unit = debt.principal.unit
        through = min(when.period, debt.due).quarter
        exact = advance.remainder + sum(
            face * quarterly_coupon(self._policy_rate(unit, quarter) + debt.spread)
            for quarter in range(advance.last_accrued + 1, through + 1))
        matured = when.period >= debt.due
        whole = round(exact) if matured else int(exact)
        coupon_due = advance.coupon_due + whole
        principal_due = face if matured else 0
        wallet = self._wallet(debt.borrower, unit)
        cash = self._ticks(wallet)
        coupon = min(cash, coupon_due)
        principal = min(cash - coupon, principal_due)
        if coupon or principal:
            self._book.service_bullet(event, self._claim_id(debt_id), wallet, self._wallet(debt.lender, unit),
                                      principal, coupon)
        self._advances[debt_id] = replace(advance, last_accrued=through, coupon_due=coupon_due - coupon,
                                          remainder=Fraction(0) if matured else exact - whole)
        return self._record(event, DebtPayment(debt, principal, coupon, principal_due, coupon_due))

    def _quote_ticks(self, unit, ticks, rate):
        return ticks * rate if self._regime == 'N' and unit == self._units[0] else Fraction(ticks)

    def _mark_debt(self, key, debt, ticks):
        unit = debt.principal.unit
        value = self._quote_ticks(unit, ticks, self._rate)
        advance = self._advances.get(key)
        initial = self._quote_ticks(unit, ticks, advance.draw_rate) if advance is not None else value
        batch = self._policy.get(self._when.period.quarter)
        coupon = None
        if advance is not None and (self._regime == 'B' or batch is not None):
            coupon = self._policy_rate(unit, self._when.period.quarter) + debt.spread
        principal_due = 0
        if advance is not None and (self._when.period > debt.due or advance.last_accrued >= debt.due.quarter):
            principal_due = ticks
        return DebtMark(debt, ticks, value, value - initial, coupon, principal_due,
                        0 if advance is None else advance.coupon_due)

    def snapshot(self):
        """Close each material and nominal regional position without a residual counterparty."""
        material = self._opening_goods.copy()
        trade, interest, fx, net_claims, coupon_claims = (Counter() for _ in range(5))
        for row in self._journal:
            detail = row.detail
            if isinstance(detail, Production):
                for part in detail.inputs:
                    material[detail.region, part.unit] -= part.ticks
                material[detail.region, detail.output.unit] += detail.output.ticks
            elif isinstance(detail, Delivery):
                order = detail.order
                material[order.buyer, order.good] += detail.quantity
                material[order.seller, order.good] -= detail.quantity
                trade[order.buyer, order.price.unit] -= detail.paid_ticks
                trade[order.seller, order.price.unit] += detail.paid_ticks
            elif isinstance(detail, FXResult):
                base, quote = self._units
                for match in detail.matches:
                    fx[match.buyer, base] += match.base_ticks
                    fx[match.seller, base] -= match.base_ticks
                    fx[match.seller, quote] += match.quote_ticks
                    fx[match.buyer, quote] -= match.quote_ticks
            elif isinstance(detail, DebtPayment):
                debt = detail.terms
                interest[debt.borrower, debt.principal.unit] -= detail.coupon_paid
                interest[debt.lender, debt.principal.unit] += detail.coupon_paid
        require(material == self._inventory and all(qty >= 0 for qty in material.values()),
                'regional material movements do not reconcile')
        claims = self._book.reconcile()
        marks = []
        for key, debt in sorted(self._debts.items()):
            ticks = self._ticks(f'debt-asset:{key}')
            require(ticks == claims[self._claim_id(key)] == self._ticks(f'debt-liability:{key}'),
                    'unmatched regional debt sides')
            mark = self._mark_debt(key, debt, ticks)
            unit = debt.principal.unit
            for region, sign in ((debt.lender, 1), (debt.borrower, -1)):
                net_claims[region, unit] += sign * (ticks + mark.coupon_arrears_ticks)
                coupon_claims[region, unit] += sign * mark.coupon_arrears_ticks
            marks.append(mark)
        goods = tuple(self._goods[code] for code in sorted(self._goods))
        positions = []
        for name in self._regions:
            cash = tuple(Amount(self._cash(name, unit), unit) for unit in self._units)
            reserves = tuple(Amount(self._cash(name, unit, True), unit) for unit in self._units)
            current = tuple(Amount(trade[name, unit] + interest[name, unit] + coupon_claims[name, unit], unit)
                            for unit in self._units)
            for wallet, reserve, flow in zip(cash, reserves, current, strict=True):
                key = name, wallet.unit
                require(wallet.ticks + reserve.ticks + net_claims[key]
                        == self._opening_money[key] + flow.ticks + fx[key],
                        'regional nominal movements do not reconcile')
            positions.append(Position(
                name, cash, reserves, tuple(Amount(material[name, unit], unit) for unit in goods),
                tuple(Amount(net_claims[name, unit], unit) for unit in self._units),
                tuple(Amount(coupon_claims[name, unit], unit) for unit in self._units),
                tuple(Amount(trade[name, unit], unit) for unit in self._units), current,
                sum(self._quote_ticks(unit, net_claims[name, unit], self._rate) for unit in self._units)))
        stocks = tuple(Amount(self._book.stock(unit), unit) for unit in self._units)
        issuer_liabilities = tuple(Amount(self._book.balance_sheet(issuer, unit).liabilities, unit)
                                   for unit, issuer in self._authorities.items())
        require(all(stock.ticks == sum(self._opening_money[name, stock.unit] for name in self._regions)
                    and sum(net_claims[name, stock.unit] for name in self._regions) == 0
                    and sum(trade[name, stock.unit] for name in self._regions) == 0 for stock in stocks)
                and (not self._authorities or issuer_liabilities == stocks), 'world nominal balance does not close')
        return Snapshot(self._when, self._regime, self._vintage, tuple(positions), stocks,
                        issuer_liabilities, tuple(marks), self._rate, self._stale)
