"""One deposit bank, with separate household and working-capital loan books."""
from dataclasses import dataclass, replace

from studies.fit.growing.model import NOMINAL, coupon_ticks, FundingError
from . import mortgage


@dataclass(frozen=True, slots=True)
class Bank:
    firm: int = 12 * NOMINAL // 10
    low: int = 32 * NOMINAL // 100
    high: int = 48 * NOMINAL // 100
    retired: int = 0
    loan: int = 2 * NOMINAL
    reserves: int = NOMINAL // 2
    advance: int = 0
    household: int = 0

    def __post_init__(self):
        fields = (self.firm, *self.wallets, self.loan, self.household, self.reserves, self.advance)
        if any(type(v) is not int or v < 0 for v in fields):
            raise ArithmeticError("negative or fractional posting")
        if self.advance > min(self.reserves, self.loan // 2):
            raise ArithmeticError("advance lacks collateral")

    @property
    def wallets(self):
        return self.low, self.high, self.retired

    @property
    def deposits(self):
        return self.firm + sum(self.wallets)

    @property
    def equity(self):
        return self.loan + self.household + self.reserves - self.deposits - self.advance

    @property
    def room(self):
        # Origination gates only. Never shrink an existing claim to create headroom.
        return max(0, min(10 * self.equity - self.loan - self.household,
                          8 * self.reserves - self.deposits))


@dataclass(frozen=True, slots=True)
class Finance:
    book: Bank
    draw: int
    interest: int
    coupon: int
    rationed: int


def fund(bank, regime, target, collateral, old_rate):
    """Clear coupons and renew producer credit after any household advance."""
    if regime not in ("F", "B", "K") or (regime != "F" and bank.advance):
        raise ValueError("invalid funding regime or advance")
    if min(target, collateral) < 0:
        raise ValueError("negative financing request")
    interest = coupon_ticks(bank.loan, old_rate, .015)
    coupon = coupon_ticks(bank.advance, old_rate)
    if interest > bank.firm or coupon > bank.reserves:
        raise FundingError("unsettled coupon")
    firm = bank.firm - interest
    if target <= bank.loan:
        draw = -min(bank.loan - target, firm)
    else:
        room = min(10 * bank.equity - bank.loan - bank.household, collateral // 2 - bank.loan)
        if regime != "F":
            room = min(room, bank.room)
        draw = min(target - bank.loan, max(0, room))
    loan = bank.loan + draw
    base = bank.reserves - bank.advance
    advance = max(0, (loan + 3) // 4 - base) if regime == "F" else 0
    # The issuer remits its coupon to low earners in this bank.
    book = replace(bank, firm=firm + draw, low=bank.low + coupon, loan=loan,
                   advance=advance, reserves=base + advance)
    if book.equity != bank.equity + interest - coupon:
        raise ArithmeticError("producer settlement")
    return Finance(book, draw, interest, coupon, max(0, target - loan))


def buy(bank, principal):
    """Existing asset sale. The seller receives the buyer's new deposit."""
    if bank.household or not 0 < principal <= bank.room:
        raise ValueError("invalid home advance")
    return replace(bank, high=bank.high + principal, household=principal)


def close_credit(bank, receipt, earnings, *, buffer=False):
    """Collect, write down, then distribute net income subject to a capital target."""
    interest = loss = paid = 0
    if receipt is not None:
        interest, loss, paid = receipt.interest, receipt.loss, receipt.paid
        if bank.household + interest - paid - loss != mortgage.balance(receipt.account):
            raise ArithmeticError("mortgage roll-forward")
    elif bank.household:
        raise ArithmeticError("unserviced mortgage")
    equity = bank.equity + interest - loss
    mortgage_end = bank.household + interest - paid - loss
    divisor = 8 if buffer else 10
    target = (bank.loan + mortgage_end + divisor - 1) // divisor
    payout = min(max(0, equity - target), max(0, earnings + min(interest, paid) - loss))
    return replace(bank, low=bank.low - paid, high=bank.high + payout, household=mortgage_end), payout
