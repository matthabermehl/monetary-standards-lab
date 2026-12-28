"""Deterministic prefunded call auction in whole settlement lots."""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby

from lab.ledger import require
from lab.pool import prorate


def _ticks(value):
    return type(value) is int and value >= 0


def _rate(value):
    return type(value) in (int, Fraction) and value > 0


@dataclass(frozen=True, slots=True)
class FXOrder:
    order_id: str
    owner: str
    side: str
    base_ticks: int
    limit: Fraction
    reserve: bool = False

    @property
    def wallet(self):
        return self.owner, self.reserve


@dataclass(frozen=True, slots=True)
class FXMatch:
    buy_id: str
    sell_id: str
    buyer: str
    seller: str
    buyer_reserve: bool
    seller_reserve: bool
    base_ticks: int
    quote_ticks: int


@dataclass(frozen=True, slots=True)
class FXFill:
    order: FXOrder
    base_ticks: int
    quote_ticks: int
    reason: str

    @property
    def unfilled_base_ticks(self):
        return self.order.base_ticks - self.base_ticks


@dataclass(frozen=True, slots=True)
class FXResult:
    rate: Fraction
    stale: bool
    fills: tuple[FXFill, ...]
    matches: tuple[FXMatch, ...]
    controls: tuple[tuple[tuple[str, bool], int], ...] = ()

    @property
    def volume_base_ticks(self):
        return sum(row.base_ticks for row in self.matches)


def _levels(orders, side):
    ranked = sorted(orders, key=lambda order: (order.limit, order.order_id))
    if side == 'buy':
        ranked.reverse()
    return groupby(ranked, key=lambda order: order.limit)


def _capacity(price, orders, funds, controls, side):
    """Reserve outgoing lot capacity once per wallet, in limit-price order."""
    buy = side == 'buy'
    debit = price.numerator if buy else price.denominator
    outgoing_leg = 1 if buy else 0
    budget = {key: min(amount[outgoing_leg], controls.get(key, amount[outgoing_leg])) // debit
              for key, amount in funds.items()}
    eligible = tuple(order for order in orders if order.side == side and
                     (order.limit >= price if buy else order.limit <= price))
    capacity = {}
    for _, tier in _levels(eligible, side):
        wallets = defaultdict(dict)
        for order in tier:
            wallets[order.wallet][order.order_id] = order.base_ticks // price.denominator
        for key, wanted in wallets.items():
            available = min(budget[key], sum(wanted.values()))
            capacity.update(prorate(available, wanted))
            budget[key] -= available
    return capacity


def _fills(orders, capacity, side, volume):
    fills = {}
    eligible = tuple(order for order in orders if order.side == side and capacity.get(order.order_id))
    for _, tier in _levels(eligible, side):
        weights = {order.order_id: capacity[order.order_id] for order in tier}
        remaining = min(sum(weights.values()), volume)
        fills.update(prorate(remaining, weights))
        volume -= remaining
        if not volume:
            break
    return fills


def _matches(orders, fills, price):
    buys = iter([(order, fills[order.order_id]) for order in orders
                 if order.side == 'buy' and fills.get(order.order_id)])
    sells = iter([(order, fills[order.order_id]) for order in orders
                  if order.side == 'sell' and fills.get(order.order_id)])
    buyer = next(buys, None)
    seller = next(sells, None)
    while buyer is not None and seller is not None:
        b, b_lots = buyer
        s, s_lots = seller
        lots = min(b_lots, s_lots)
        yield FXMatch(b.order_id, s.order_id, b.owner, s.owner, b.reserve, s.reserve,
                      lots * price.denominator, lots * price.numerator)
        buyer = (b, b_lots - lots) if b_lots > lots else next(buys, None)
        seller = (s, s_lots - lots) if s_lots > lots else next(sells, None)
    require(buyer is None and seller is None, 'FX allocations do not match')


def clear_orders(orders: tuple[FXOrder, ...], funds, prices, previous_rate, *, controls=None):
    """Plan an atomic window. Funds are (base, quote) ticks by (region, reserve flag)."""
    orders, prices = tuple(orders), tuple(prices)
    require(_rate(previous_rate) and all(_rate(price) for price in prices), 'invalid FX quote grid')
    prices = tuple(sorted({Fraction(price) for price in prices}))
    controls = {} if controls is None else controls
    require(all(type(key) is tuple and len(key) == 2 and type(key[0]) is str and type(key[1]) is bool
                and type(amount) is tuple and len(amount) == 2 and all(_ticks(n) for n in amount)
                for key, amount in funds.items())
            and all(key in funds and _ticks(cap) for key, cap in controls.items()), 'invalid FX funding or control')
    declared_controls = tuple(sorted(controls.items()))
    require(all(isinstance(order, FXOrder) and type(order.order_id) is str and order.order_id.strip()
                and type(order.owner) is str and type(order.reserve) is bool and order.wallet in funds
                and order.side in {'buy', 'sell'} and _rate(order.limit)
                and _ticks(order.base_ticks) and order.base_ticks > 0 for order in orders),
            'invalid or unfunded wallet identity for FX order')
    require(len({order.order_id for order in orders}) == len(orders), 'duplicate FX order')
    buys = {order.wallet for order in orders if order.side == 'buy'}
    sells = {order.wallet for order in orders if order.side == 'sell'}
    require(not buys.intersection(sells), 'FX wallet must choose one side per window')
    orders = tuple(sorted(orders, key=lambda order: order.order_id))
    if orders:
        require(bool(prices), 'FX orders require a declared price grid')

    choice = None
    for price in prices:
        buyers = _capacity(price, orders, funds, controls, 'buy')
        sellers = _capacity(price, orders, funds, controls, 'sell')
        lots = min(sum(buyers.values()), sum(sellers.values()))
        score = (lots * price.denominator, -abs(price - previous_rate), -price)
        if lots and (choice is None or score > choice[0]):
            choice = score, price, lots, buyers, sellers
    if choice is None:
        return FXResult(Fraction(previous_rate), True, tuple(
            FXFill(order, 0, 0, 'no_cross') for order in orders), (), declared_controls)

    _, price, volume, buyers, sellers = choice
    allocation = _fills(orders, buyers, 'buy', volume) | _fills(orders, sellers, 'sell', volume)
    capacity = buyers | sellers
    fills = []
    for order in orders:
        lots = allocation.get(order.order_id, 0)
        base = lots * price.denominator
        if base == order.base_ticks:
            reason = 'settled'
        elif (order.limit < price if order.side == 'buy' else order.limit > price):
            reason = 'limit'
        elif lots < capacity.get(order.order_id, 0):
            reason = 'market'
        elif base < (order.base_ticks // price.denominator) * price.denominator:
            reason = 'funding'
        else:
            reason = 'lot_size'
        fills.append(FXFill(order, base, lots * price.numerator, reason))
    matches = tuple(_matches(orders, allocation, price))
    require(sum(row.base_ticks for row in matches) == volume * price.denominator, 'FX volume does not reconcile')
    return FXResult(price, False, tuple(fills), matches, declared_controls)
