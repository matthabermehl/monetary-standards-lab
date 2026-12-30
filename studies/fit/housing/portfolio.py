"""Secondary property trades settled in the existing high-household deposit book."""

from dataclasses import dataclass, replace
from math import isfinite


Lots = tuple[int, int, int]
EMPTY: Lots = (0, 0, 0)
MODES = ("unchanged", "responsive", "partial", "zero", "off", "no_premium")
DOMESTIC_WEIGHTS = (28, 32, 40)
FOREIGN_WEIGHTS = (42, 43, 15)


@dataclass(frozen=True)
class Account:
    cash: int
    titles: Lots = EMPTY

    @property
    def owned(self) -> int:
        return sum(self.titles)


@dataclass(frozen=True)
class Portfolio:
    domestic: Account
    foreign: Account
    last_prices: Lots | None = None
    stocks: Lots | None = None

    @property
    def cash(self) -> int:
        return self.domestic.cash + self.foreign.cash

    @property
    def owned(self) -> int:
        return self.domestic.owned + self.foreign.owned


@dataclass(frozen=True)
class Trade:
    portfolio: Portfolio
    bids: tuple[float, float, float]
    domestic_flow: int
    foreign_flow: int
    domestic_lots: Lots
    foreign_lots: Lots

    @property
    def domestic_buys(self) -> int:
        return sum(self.domestic_lots)

    @property
    def foreign_buys(self) -> int:
        return sum(self.foreign_lots)


def opening(domestic: int, foreign: int) -> Portfolio:
    """Ringfence funded deposits. Every investor opens without a housing title."""
    if any(type(amount) is not int or amount < 0 for amount in (domestic, foreign)):
        raise ValueError("opening investor deposits must be nonnegative integer ticks")
    return Portfolio(Account(domestic), Account(foreign))


def _regional(values, minimum: int) -> Lots:
    values = tuple(values)
    if len(values) != 3 or any(type(value) is not int or value < minimum for value in values):
        raise ValueError(f"three regional integer quantities of at least {minimum} required")
    return values


def _proportional(total: int, weights: tuple[int, ...]) -> tuple[int, ...]:
    if not total:
        return (0,) * len(weights)
    denominator = sum(weights)
    assigned = [total * weight // denominator for weight in weights]
    remainders = [total * weight % denominator for weight in weights]
    priority = sorted(range(len(weights)), key=remainders.__getitem__, reverse=True)
    for i in priority[:total - sum(assigned)]:
        assigned[i] += 1
    return tuple(assigned)


def attrition(portfolio: Portfolio, stocks: Lots) -> Portfolio:
    """Carry titles through a net regional stock change before taking new bids."""
    stocks = _regional(stocks, 0)
    if portfolio.stocks is None or stocks == portfolio.stocks:
        return replace(portfolio, stocks=stocks)
    domestic = list(portfolio.domestic.titles)
    foreign = list(portfolio.foreign.titles)
    for i, (old, new) in enumerate(zip(portfolio.stocks, stocks)):
        if new < old:
            households = old - domestic[i] - foreign[i]
            domestic[i], foreign[i], _ = _proportional(new, (domestic[i], foreign[i], households))
    return replace(portfolio, stocks=stocks,
                   domestic=replace(portfolio.domestic, titles=tuple(domestic)),
                   foreign=replace(portfolio.foreign, titles=tuple(foreign)))


def receive_rent(portfolio: Portfolio, rents: Lots, paid: int) -> Portfolio:
    """Credit the realized investor portion of rent already collected by the caller."""
    rents = _regional(rents, 0)
    accounts = (portfolio.domestic, portfolio.foreign)
    weights = tuple(sum(n * rent for n, rent in zip(account.titles, rents)) for account in accounts)
    if type(paid) is not int or not 0 <= paid <= sum(weights):
        raise ValueError("paid investor rent must be integer ticks within the rent on investor titles")
    domestic, foreign = _proportional(paid, weights)
    return replace(portfolio, domestic=replace(portfolio.domestic, cash=portfolio.domestic.cash + domestic),
                   foreign=replace(portfolio.foreign, cash=portfolio.foreign.cash + foreign))


def _shares(prices: Lots, rents: Lots, trend, inflation: float, rate: float, haven: float):
    # Annual nominal yield with an expected vacancy and operating-cost haircut.
    # Cash can be held at zero nominal return if the competing nominal rate is negative.
    return tuple(
        min(0.8, max(0.0, 3 * (0.4 * growth + 2.4 * rent / price + 0.35 * inflation
                               - max(rate, 0.0) + haven)))
        for price, rent, growth in zip(prices, rents, trend)
    )


def _target(account: Account, prices: Lots, weights, shares) -> Lots:
    wealth = account.cash + sum(n * p for n, p in zip(account.titles, prices))
    target_bps = (round(100 * weight * share) for weight, share in zip(weights, shares))
    return tuple(wealth * bps // (10_000 * p) for bps, p in zip(target_bps, prices))


def _ration(wanted: tuple[int, ...], prices: tuple[int, ...], budget: int) -> tuple[int, ...]:
    """Scale requests together, then use the remaining budget on whole lots."""
    cost = sum(n * p for n, p in zip(wanted, prices))
    if cost <= budget:
        return wanted
    filled = [n * budget // cost for n in wanted]
    available = budget - sum(n * p for n, p in zip(filled, prices))
    remainders = [n * budget % cost for n in wanted]
    priority = sorted(range(len(wanted)), key=remainders.__getitem__, reverse=True)
    for i in priority:
        if filled[i] < wanted[i] and prices[i] <= available:
            filled[i] += 1
            available -= prices[i]
    # An expensive unfilled lot can leave enough for several less expensive lots.
    for i in priority:
        extra = min(wanted[i] - filled[i], available // prices[i])
        filled[i] += extra
        available -= extra * prices[i]
    return tuple(filled)


def adjust(held, desired, quarters):
    """Move at most the specified fraction of the gap, in whole lots."""
    if type(quarters) is not int or quarters < 1:
        raise ValueError("invalid portfolio adjustment horizon")
    if quarters == 1:
        return desired
    return tuple(n + (1 if goal > n else -1)*(abs(goal-n)//quarters)
                 for n, goal in zip(held, desired, strict=True))


def step(prior: Portfolio, *, prices: Lots, rents: Lots, stocks: Lots,
         available: int, liquid: int, expected: float, foreign_expected: float,
         rate: float, mode: str, adjustment_quarters: int = 1) -> Trade:
    """Clear sellbacks against unlocked household cash and bids against existing titles."""
    prices, rents, stocks = _regional(prices, 1), _regional(rents, 0), _regional(stocks, 0)
    if any(type(amount) is not int or amount < 0 for amount in (available, liquid)):
        raise ValueError("available titles and unlocked seller cash must be nonnegative integers")
    if mode not in MODES or not all(isfinite(x) for x in (expected, foreign_expected, rate)):
        raise ValueError("unknown portfolio mode or nonfinite expectations or rate")

    prior = attrition(prior, stocks)
    accounts = (prior.domestic, prior.foreign)
    if mode == "off":
        targets = (EMPTY, EMPTY)
    else:
        lagged = prior.last_prices or prices
        trend = tuple(min(0.2, max(-0.2, 4 * (price / old - 1))) for price, old in zip(prices, lagged))
        domestic_shares = _shares(prices, rents, trend, expected, rate, 0.04)
        if mode == "unchanged":
            foreign_shares = (0.35,) * 3
        elif mode == "zero":
            foreign_shares = EMPTY
        else:
            foreign_shares = _shares(prices, rents, trend, foreign_expected, rate,
                                     0. if mode == "no_premium" else .07)
            if mode == "partial":
                foreign_shares = tuple(share / 2 for share in foreign_shares)
        targets = (_target(prior.domestic, prices, DOMESTIC_WEIGHTS, domestic_shares),
                   _target(prior.foreign, prices, FOREIGN_WEIGHTS, foreign_shares))

    targets = tuple(adjust(account.titles, desired, adjustment_quarters)
                    for account, desired in zip(accounts, targets, strict=True))
    sale_requests = tuple(max(0, held - target) for account, desired in zip(accounts, targets)
                          for held, target in zip(account.titles, desired))
    sales = _ration(sale_requests, prices * 2, liquid)
    sale_credit = tuple(sum(n * p for n, p in zip(sales[i:i + 3], prices)) for i in (0, 3))
    supply = tuple(stock - a - b for stock, a, b in zip(stocks, prior.domestic.titles, prior.foreign.titles))
    funded = []
    for account, desired, proceeds in zip(accounts, targets, sale_credit):
        request = tuple(min(free, max(0, target - held))
                        for free, target, held in zip(supply, desired, account.titles))
        funded.append(_ration(request, prices, account.cash + proceeds))
    regional = tuple(_ration(demand, (1, 1), free) for demand, free in zip(zip(*funded), supply))
    allowed = tuple(n for group in zip(*regional) for n in group)
    purchases = _ration(allowed, (1,) * 6, available)
    movements = tuple(bought - sold for bought, sold in zip(purchases, sales))
    legs = movements[:3], movements[3:]
    domestic_flow, foreign_flow = (sum(n * p for n, p in zip(lots, prices)) for lots in legs)
    domestic, foreign = (
        Account(account.cash - flow, tuple(held + n for held, n in zip(account.titles, lots)))
        for account, flow, lots in zip(accounts, (domestic_flow, foreign_flow), legs)
    )
    portfolio = Portfolio(domestic, foreign, prices, stocks)
    high_cash = liquid + domestic_flow + foreign_flow
    if (min(high_cash, domestic.cash, foreign.cash) < 0 or portfolio.cash + high_cash != prior.cash + liquid
            or sum(purchases) > available
            or any(min(a, b) < 0 or a + b > stock for a, b, stock in zip(domestic.titles, foreign.titles, stocks))):
        raise AssertionError("portfolio trade exceeds supplied cash or titles")
    bids = tuple((a + b) / stock if stock else 0.0 for a, b, stock in zip(*legs, stocks))
    return Trade(portfolio, bids, domestic_flow, foreign_flow, *legs)
