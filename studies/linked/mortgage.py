"""Quarterly fixed nominal household debt for the linked development study."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from lab.contracts import LoanState, LoanTerms, PilotChargeOff, advance, originate, quarterly_coupon


TERM = 40
CHARGE_OFF = PilotChargeOff(3)
FIXED_RATE = .045
BASE_SPREAD = .015
LOSS_PASS_THROUGH = .25


@dataclass(frozen=True, slots=True)
class Offer:
    account: LoanState | None
    reason: str
    annual_rate: float
    instalment: int


@dataclass(frozen=True, slots=True)
class Receipt:
    account: LoanState | None
    paid: int
    interest: int
    loss: int
    due: int
    defaulted: bool


def quote(*, principal: int, wages: int, room: int, annual_rate: float,
          loss_rate: float, pricing: str) -> Offer:
    """Evaluate one indivisible loan application from lagged observations."""
    if (type(principal) is not int or principal <= 0
            or any(type(value) is not int or value < 0 for value in (wages, room))):
        raise ValueError("invalid application ticks")
    if (pricing not in ("risk", "fixed")
            or any(not isfinite(value) or value < 0 for value in (annual_rate, loss_rate))):
        raise ValueError("invalid pricing inputs")

    rate = (round(annual_rate + BASE_SPREAD + LOSS_PASS_THROUGH * loss_rate, 12)
            if pricing == "risk" else FIXED_RATE)
    coupon = quarterly_coupon(Fraction(str(rate)))
    account = originate(LoanTerms(principal, TERM, TERM, "level", coupon, max(wages, 1)))
    instalment = round(account.base_instalment)
    if wages == 0 or 100 * instalment > 35 * wages:
        return Offer(None, "affordability", rate, instalment)
    if principal > room:
        return Offer(None, "capacity", rate, instalment)
    return Offer(account, "accepted", rate, instalment)


def balance(account: LoanState | None) -> int:
    """Return the posted nominal ticks outstanding."""
    return account.balance_ticks if account is not None else 0


def service(account: LoanState | None, cash: int) -> Receipt:
    """Advance one quarter using the budget left after cash protection."""
    if type(cash) is not int or cash < 0:
        raise ValueError("cash budget must be nonnegative integer ticks")
    if account is None:
        return Receipt(None, 0, 0, 0, 0, False)
    result = advance(account, account.quarter + 1, 0, cash, pilot=CHARGE_OFF)
    next_account = None if result.state.closure else result.state
    due = result.payment_ticks + result.arrears_memo_ticks
    return Receipt(next_account, result.payment_ticks, result.interest_ticks,
                   result.loss_ticks, due, result.loss_ticks > 0)
