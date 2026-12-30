"""Industry project decisions and internal deliveries within one consolidated producer."""
from dataclasses import dataclass, replace
from math import exp, log, isfinite
from statistics import fmean, stdev

from studies.fit.growing.model import CAPITAL_RATIO, _open
from studies.fit.investment.response import signal
from studies.fit.labour import model
from .allocation import KEYS, orders, receipt_totals, split

N = len(KEYS)
ZERO = (0,) * N


@dataclass(frozen=True, slots=True)
class Policy:
    weights: tuple[int, ...]
    sensitivity: tuple[float, ...]
    matrix: tuple[tuple[int, ...], ...]
    slope: float
    suppliers: bool = True
    delay: bool = True
    credit: bool = True

    def __post_init__(self):
        if (len(self.weights) != N or len(self.sensitivity) != N
                or not all(type(w) is int and w > 0 for w in self.weights)
                or not all(isfinite(x) and x >= 0 for x in self.sensitivity)
                or not isfinite(self.slope)):
            raise ValueError("invalid industry inputs")
        orders((1,)*N, self.matrix)


def estimate(panel, purchases, slope):
    """Only the 1997–2013 investment levels determine shares and volatility."""
    years = tuple(str(y) for y in range(1997, 2014))
    series = tuple(tuple(panel[key][y] for y in years) for key in KEYS)
    totals = tuple(map(sum, zip(*series, strict=True)))

    def volatility(row):
        return stdev(log(b/a) for a, b in zip(row, row[1:]))

    aggregate = volatility(totals)
    if not aggregate:
        raise ValueError("no aggregate investment variation")
    weights = tuple(round(1e9 * fmean(v/t for v, t in zip(row, totals))) for row in series)
    sensitivity = tuple(volatility(row) / aggregate for row in series)
    matrix = tuple(tuple(purchases[i][j] for j in KEYS) for i in KEYS)
    return Policy(weights, sensitivity, matrix, slope)


@dataclass(frozen=True, slots=True)
class Oil:
    impulse: float
    collateral: float


def prepare(policy, prices, horizon):
    """Four-quarter signal ending at t−1. Compare to t−2 for plans and t−5 for liens."""
    values = {i: signal(prices, i) for i in range(-3, horizon+1)}
    return tuple(Oil(exp(policy.slope * (values[i] - values[i-1])),
                     min(1., exp(values[i] - values[i-4]))) for i in range(1, horizon+1))


@dataclass(frozen=True, slots=True)
class State:
    capital: tuple
    investment: tuple
    shipments: tuple
    sales: tuple
    confidence: tuple
    backlog: tuple = ZERO
    proposed: tuple = ZERO
    deferred: tuple = ZERO
    released: tuple = ZERO
    denied: tuple = ZERO
    unfilled: tuple = ZERO
    wear: tuple = ZERO


@dataclass(frozen=True, slots=True)
class History:
    rows: tuple
    failure: str | None
    states: tuple


def validate(old, current, row, policy):
    """Reconcile both physical ledgers and unapplied intentions."""
    if (sum(current.capital) != row.capital or sum(current.investment) != row.investment
            or sum(current.wear) != row.wear
            or sum(current.sales) != row.purchases + row.public + row.investment
            or tuple(map(sum, current.shipments)) != current.investment):
        raise ArithmeticError("aggregate reconciliation failed")
    receipts = receipt_totals(current.shipments)
    final = split(row.public + row.purchases, policy.weights)
    for i in range(N):
        if (current.sales[i] != receipts[i] + final[i] or current.capital[i] != old.capital[i] - current.wear[i] + current.investment[i]
                or current.backlog[i] != old.backlog[i] + current.deferred[i] - current.released[i]
                or current.released[i] > old.backlog[i] or current.deferred[i] > current.proposed[i]
                or current.investment[i] + current.unfilled[i] + current.denied[i] !=
                current.proposed[i] - current.deferred[i] + current.released[i]):
            raise ArithmeticError("industry reconciliation failed")


class Projects:
    """Owned by one history. No loan, settlement or price rule depends on its label."""

    def __init__(self, policy, oil, parameters, experiment):
        if experiment not in (None, "pause_releases", "exclude_releases", "episode_credit_off"):
            raise ValueError("unknown intervention")
        self.experiment = experiment
        self.policy, self.oil = policy, oil
        self.shares = tuple(w / sum(policy.weights) for w in policy.weights)
        self.base = parameters.opening_investment
        row = _open(parameters)
        self.last_potential = row.potential
        self.last_final = row.purchases + row.public
        bought = split(row.investment, policy.weights)
        flows, sales = self.deliver(row, bought)
        self.initial_sales = tuple(x / row.potential for x in sales)
        self.initial_final = self.last_final / row.potential
        self.states = [State(split(row.capital, policy.weights), bought, flows, sales, (0.,)*N)]

    def deliver(self, row, bought):
        flows = orders(bought, self.policy.matrix)
        final = split(row.purchases + row.public, self.policy.weights)
        sales = tuple(x+y for x, y in zip(final, receipt_totals(flows), strict=True))
        return flows, sales

    def plan(self, old, potential, normal, producer_gap, price):
        policy, state = self.policy, self.states[-1]
        oil = self.oil[old.period]
        # 2015 Q1 through 2016 Q4. A change in remembered deliveries
        # affects only the following plan, including the one in 2017 Q1.
        episode = 72 <= old.period + 1 <= 79
        credit = policy.credit and not (episode and self.experiment == "episode_credit_off")
        pause = episode and self.experiment == "pause_releases"
        exclude = 72 <= old.period <= 79 and self.experiment == "exclude_releases"
        proposed, deferred, released, denied, approved = [], [], [], [], []
        collateral = 0
        for i, w in enumerate(self.shares):
            stock = state.capital[i]
            remembered = state.investment[i]
            if exclude:
                # Give returning projects priority within the buyer's allocation.
                remembered -= min(remembered, state.released[i])
            share = (.95 * remembered / old.potential + .05 * w * normal
                     + .01 * (w - stock / (CAPITAL_RATIO * potential)) - .01 * w * producer_gap)
            desire = max(0, round(potential * share * (oil.impulse if i == 0 else 1.)))
            news = state.confidence[i]
            wait = round(desire * (1 - exp(policy.sensitivity[i] * news))) if policy.delay and news < 0 else 0
            # Release one quarter of a waiting queue on nonnegative news.
            resume = (state.backlog[i] + 3) // 4 if news >= 0 and not pause else 0
            request = desire - wait + resume
            value = stock * price
            if credit:
                if policy.suppliers:
                    sales_base = w * state.sales[i] / self.initial_sales[i]
                else:
                    sales_base = w * self.last_final / self.initial_final
                # A lower replacement valuation cuts the eligible lien. The
                # project line is also capped by the last realized sales volume.
                if i == 0:
                    value = round(value * oil.collateral)
                limit = int(1.5 * self.base * min(sales_base, value / price / CAPITAL_RATIO))
                allowed = min(request, limit)
            else:
                allowed = request
            collateral += value
            proposed.append(desire)
            deferred.append(wait)
            released.append(resume)
            denied.append(request - allowed)
            approved.append(allowed)
        self.pending = tuple(proposed), tuple(deferred), tuple(released), tuple(denied), tuple(approved)
        return sum(approved), collateral

    def settle(self, row):
        state = self.states[-1]
        proposed, deferred, released, denied, approved = self.pending
        bought = approved if row.investment == sum(approved) else split(row.investment, approved)
        flows, sales = self.deliver(row, bought)
        wear = split(row.wear, state.capital)
        final = row.purchases + row.public
        scale = self.last_potential / row.potential
        confidence, stock, backlog, unfilled = [], [], [], []
        for i in range(N):
            change = sales[i] / state.sales[i] if self.policy.suppliers else final / self.last_final
            confidence.append(.65 * state.confidence[i] + .35 * log(change * scale))
            stock.append(state.capital[i] - wear[i] + bought[i])
            backlog.append(state.backlog[i] + deferred[i] - released[i])
            unfilled.append(approved[i] - bought[i])
        current = State(tuple(stock), bought, flows, sales, tuple(confidence), tuple(backlog),
                        proposed, deferred, released, denied, tuple(unfilled), wear)
        validate(state, current, row, self.policy)
        self.states.append(current)
        self.last_potential, self.last_final = row.potential, final


def simulate(arm, shocks, p, labour, policy, oil, experiment=None):
    if len(oil) != len(labour)-1 or any(q.investment_factor != 1 for q in labour):
        raise ValueError("check calendar or duplicate oil response")
    projects = Projects(policy, oil, p, experiment)
    result = model.simulate(arm, shocks, p, labour, projects=projects)
    return History(result.rows, result.failure, tuple(projects.states))


def compare(shocks, p, labour, policy, oil, common=False, experiment=None):
    fixed = p if common else replace(p, expectation_anchor=-.02)
    tape = tuple(shocks)
    runs = {arm: simulate(arm, tape, p if arm == "F" else fixed, labour, policy, oil, experiment)
            for arm in ("F", "B", "K")}
    if runs["B"] != runs["K"]:
        raise ArithmeticError("fixed-base label changed outcomes")
    return runs
