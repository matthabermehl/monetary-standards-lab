"""One-bank credit and settlement for the growth model, in nominal ticks."""

from dataclasses import dataclass, replace


class FundingError(ValueError):
    """A required debt payment or bank funding position is infeasible."""


def _check_ticks(*amounts: int) -> None:
    if any(type(amount) is not int or amount < 0 for amount in amounts):
        raise ValueError("expected nonnegative integer ticks")


@dataclass(frozen=True, slots=True)
class Book:
    """Deposits and the producer's debt match their bank counterparts.

    Opening reserve endowment and accumulated retained earnings fund equity.
    The bank's only liabilities are deposits and issuer advances.
    """

    firm: int
    low: int
    high: int
    loan: int
    reserves: int
    advance: int = 0

    def __post_init__(self) -> None:
        _check_ticks(self.firm, self.low, self.high, self.loan, self.reserves, self.advance)
        if self.deposits > self.loan:
            raise ValueError("deposits exceed outstanding producer principal")
        if self.reserves < self.advance:
            raise FundingError("negative bank reserve endowment")
        if self.advance > self.loan // 2:
            raise FundingError("advance exceeds eligible bank loan collateral")

    @property
    def deposits(self) -> int:
        return self.firm + self.low + self.high

    @property
    def equity(self) -> int:
        return (self.reserves - self.advance) + (self.loan - self.deposits)

    def fund(self, regime: str, target: int, collateral: int, interest: int,
             repo_interest: int, *, retain: bool = False) -> "Funding":
        """Settle interest, adjust principal, fund reserves and allocate profit."""
        _check_ticks(target, collateral, interest, repo_interest)
        if type(retain) is not bool:
            raise ValueError("retain must be boolean")
        if regime not in ("F", "B", "K"):
            raise ValueError("unknown credit regime")
        if regime != "F" and self.advance:
            raise FundingError("advance in a fixed-stock regime")
        if interest > self.firm or (interest and not self.loan):
            raise FundingError("producer interest cannot be settled")
        if repo_interest > self.reserves or (repo_interest and not self.advance):
            raise FundingError("repo interest cannot be settled")
        profit = interest - repo_interest
        if profit < 0:
            raise FundingError("negative net interest breaches the equity rule")

        opening_equity = self.equity
        firm = self.firm - interest
        if target <= self.loan:
            draw = -min(self.loan - target, firm)
        else:
            capacity = min(collateral // 2, 20 * opening_equity)
            if regime != "F":
                # Origination creates a deposit per tick. The reserve ceiling
                # is at most eight times equity, within the 8% capital target.
                capacity = min(capacity, 8 * self.reserves + self.loan - self.deposits)
            draw = min(target - self.loan, max(0, capacity - self.loan))

        loan = self.loan + draw
        base = self.reserves - self.advance
        advance = max(0, (loan + 3) // 4 - base) if regime == "F" else 0
        retained = min(profit, max(0, (2 * loan + 24) // 25 - opening_equity)) if retain else 0
        # The issuer coupon leaves reserves, then returns as a deposit for low
        # households. The high household receives the distributable profit.
        book = Book(firm + draw, self.low + repo_interest, self.high + profit - retained,
                    loan, base + advance, advance)
        return Funding(book, draw, loan != target, interest, repo_interest, retained)

    def pay(self, wages_low: int, wages_high: int, dividend: int) -> "Book":
        """Settle wages and the producer's dividend to deposit holders."""
        _check_ticks(wages_low, wages_high, dividend)
        cost = wages_low + wages_high + dividend
        if cost > self.firm:
            raise ValueError("unfunded producer wages or dividend")
        return replace(self, firm=self.firm - cost, low=self.low + wages_low,
                       high=self.high + wages_high + dividend)

    def sell(self, low: int, high: int) -> "Book":
        """Settle household purchases without changing total deposits."""
        _check_ticks(low, high)
        if low > self.low or high > self.high:
            raise ValueError("unfunded household purchase")
        return replace(self, firm=self.firm + low + high, low=self.low - low,
                       high=self.high - high)


@dataclass(frozen=True, slots=True)
class Funding:
    book: Book
    draw: int
    rationed: bool
    interest: int
    repo_interest: int
    retained: int
