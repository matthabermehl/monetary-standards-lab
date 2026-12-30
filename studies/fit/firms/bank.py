"""Loss-bearing bank balance sheet in nominal integer ticks. Default width is five firms.

Retrospective diagnostic, not a calibrated insolvency or resolution model.
Loans reset quarterly at the supplied opening annual effective rate plus spread.
"""
from dataclasses import dataclass
import math

from studies.fit.growing.credit import FundingError
from studies.fit.growing.model import coupon_ticks


def _ticks(*values):
    if any(type(x) is not int or x < 0 for x in values):
        raise ValueError("expected nonnegative integer ticks")


def _vector(values, width):
    if type(values) is not tuple or len(values) != width:
        raise ValueError("expected immutable firm tuple matching the bank's width")
    _ticks(*values)


def _spread(book: "Book") -> float:
    """Annual decimal quote: 150bp plus up to 600bp below 25% capital.

    The continuous markup responds before the inherited 5% lending ceiling.
    These are imposed diagnostic rules, not estimated capital risk prices.
    """
    ratio = max(0., book.equity / book.loan) if book.loan else .25
    return .015 + .06 * max(0., 1 - ratio / .25)


spread = _spread


@dataclass(frozen=True, slots=True)
class Book:
    SIZE = 5
    cash: tuple[int, ...]
    low: int
    high: int
    debt: tuple[int, ...]
    reserves: int
    advance: int = 0

    def __post_init__(self):
        _vector(self.cash, self.SIZE)
        _vector(self.debt, self.SIZE)
        _ticks(self.low, self.high, self.reserves, self.advance)
        # Deposits may exceed loans after losses; never erase that liability.
        # Insolvent states can be inspected. Operational failure is in fund().

    @property
    def firm(self):
        return sum(self.cash)

    @property
    def loan(self):
        return sum(self.debt)

    @property
    def deposits(self):
        return self.firm + self.low + self.high

    @property
    def equity(self):
        return self.reserves + self.loan - self.deposits - self.advance

    def fund(self, regime: str, targets: tuple[int, ...], collateral: tuple[int, ...],
             rate: float, spread: float, *, retain: bool = False) -> "Funding":
        """Service first, recognize losses, ration originations, then distribute.

        Mandatory principal is ceil(1% opening debt), payable before refinancing.
        A shortfall defaults immediately: cash pays coupon then principal; all
        unrecovered principal is written off. No physical collateral recovery or
        same-quarter re-entry. Lower targets do not call extra working capital.

        Requests up to half collateral share aggregate capacity pari passu.
        Floors leave any indivisible residual unissued, avoiding index priority.
        New retained profit supports next quarter's capital, not this draw.
        """
        _vector(targets, self.SIZE)
        _vector(collateral, self.SIZE)
        if regime not in ("F", "B", "K"):
            raise ValueError("unknown credit regime")
        if type(retain) is not bool:
            raise ValueError("retain must be boolean")
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
               for x in (rate, spread)):
            raise ValueError("expected finite nonnegative annual rates")
        if self.equity < 0:
            raise FundingError("bank failure: negative opening equity")
        if self.reserves < self.advance:
            raise FundingError("bank failure: negative reserve endowment")
        if regime != "F" and self.advance:
            raise FundingError("bank failure: advance in fixed-stock regime")
        if self.advance > self.loan // 2:
            raise FundingError("bank failure: advance exceeds eligible collateral")

        due = tuple(coupon_ticks(d, rate, spread) for d in self.debt)
        paid, defaults, losses, principal, cash, debt = [], [], [], [], [], []
        for balance, opening, coupon in zip(self.cash, self.debt, due):
            amortization = (opening + 99) // 100
            default = balance < coupon + amortization
            interest = min(balance, coupon)
            repayment = min(opening, balance - interest) if default else amortization
            loss = opening - repayment if default else 0
            paid.append(interest)
            defaults.append(default)
            losses.append(loss)
            principal.append(repayment)
            cash.append(balance - interest - repayment)
            debt.append(opening - repayment - loss)

        post_loss_equity = self.equity - sum(losses)
        if post_loss_equity < 0:
            raise FundingError("bank failure: principal losses exhaust equity")
        repo_interest = coupon_ticks(self.advance, rate)
        if repo_interest > self.reserves:
            raise FundingError("bank failure: issuer coupon exceeds reserves")
        profit = sum(paid) - repo_interest
        if post_loss_equity + min(0, profit) < 0:
            raise FundingError("bank failure: issuer coupon exhausts equity")
        capital = post_loss_equity + min(0, profit)
        requests = tuple(0 if default else max(0, min(target, pledge // 2) - remaining)
                         for default, target, pledge, remaining in
                         zip(defaults, targets, collateral, debt))
        collateral_cut = tuple(0 if failed else max(0, target - balance) - request
                               for failed, target, balance, request in zip(defaults, targets, debt, requests))
        capacity = max(0, 20 * capital - sum(debt))
        base = self.reserves - self.advance
        if regime != "F":
            # Before retention, service destroys principal deposits only.
            deposits = self.deposits - sum(principal)
            capacity = min(capacity, max(0, 8 * base - deposits))
        total = sum(requests)
        available = min(total, capacity)
        issuance = tuple(request * available // total if total else 0 for request in requests)
        changes = tuple(new - repaid for new, repaid in zip(issuance, principal))
        cash = tuple(balance + new for balance, new in zip(cash, issuance))
        debt = tuple(balance + new for balance, new in zip(debt, issuance))
        loan = sum(debt)
        advance = max(0, (loan + 3) // 4 - base) if regime == "F" else 0
        if advance > loan // 2:
            raise FundingError("bank failure: closing advance exceeds eligible collateral")
        retained = (min(max(0, profit), max(0, (2 * loan + 24) // 25 - post_loss_equity))
                    if retain else 0)
        # Negative net interest is borne by capital, never charged to depositors.
        distribution = max(0, profit) - retained
        # Issuer interest returns as low-household deposits, as in growing.credit.
        book = type(self)(cash, self.low + repo_interest, self.high + distribution, debt,
                          base + advance, advance)
        if book.equity < 0 or book.reserves < advance:
            raise FundingError("bank failure: funding settlement exhausts capital or reserves")
        bank_cut = tuple(x - y for x, y in zip(requests, issuance))
        return Funding(book, sum(changes), sum(paid), repo_interest, retained,
                       any(collateral_cut) or any(bank_cut), tuple(defaults), tuple(losses), due,
                       tuple(paid), changes, _spread(book), collateral_cut, bank_cut)


@dataclass(frozen=True, slots=True)
class Funding:
    book: Book
    draw: int
    interest: int
    repo_interest: int
    retained: int
    rationed: bool
    defaults: tuple[bool, ...]
    losses: tuple[int, ...]
    due: tuple[int, ...]
    paid: tuple[int, ...]
    changes: tuple[int, ...]
    spread: float
    collateral_shortfall: tuple[int, ...]
    bank_shortfall: tuple[int, ...]
