"""A funded nonbank mortgage book for existing homes, in lots and ticks."""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from math import isfinite

from studies.fit.continuity.savings import _amounts
from studies.fit.transition import household


MAX_LTV = Fraction(4, 5)
MAX_SERVICE_SHARE = Fraction(7, 20)
DEFAULT_QUARTERS = 3


@dataclass(frozen=True, slots=True)
class Loan:
    owned: int
    principal: int
    principal_arrears: int = 0
    interest_arrears: int = 0
    delinquent_quarters: int = 0

    def __post_init__(self):
        _amounts(self.owned, self.principal, self.principal_arrears,
                 self.interest_arrears, self.delinquent_quarters)
        if (self.principal_arrears > self.principal
                or (self.liability > 0 and not self.owned)
                or bool(self.delinquent_quarters) != bool(self.arrears)):
            raise ValueError('invalid mortgage title, principal or arrears')

    @property
    def arrears(self):
        return self.principal_arrears + self.interest_arrears

    @property
    def liability(self):
        return self.principal + self.interest_arrears

    @property
    def fund_asset(self):
        return self.liability

    @property
    def fund_units(self):
        return self.principal


@dataclass(frozen=True, slots=True)
class Settlement:
    loan: Loan
    available: int
    interest_accrued: int
    interest: int
    principal_paid: int
    purchased: int = 0
    originated: int = 0
    down_payment: int = 0
    cash_out: int = 0
    foreclosed: int = 0
    recovery: int = 0
    surplus: int = 0
    loss: int = 0

    @property
    def payment(self):
        """Net cash from low to high, inclusive of the investor and seller."""
        return self.interest + self.principal_paid + self.down_payment - self.cash_out - self.surplus

    @property
    def defaulted(self):
        return self.foreclosed > 0


def opening(owned: int, principal: int) -> Loan:
    """Allocate inherited home title and an existing mortgage claim at face."""
    return Loan(owned, principal)


def _purchase(loan, price, demand, cash, capacity):
    """Clear the largest whole purchase with the smallest required advance."""
    # x is the purchase value. With q = 4/5, cash must cover at least
    # (1-q)*x on new lots, and debt plus x minus cash must fit q*(owned*price+x).
    part, whole = MAX_LTV.as_integer_ratio()
    equity_limit = (whole * (cash - loan.principal) + part * loan.owned * price) // (whole - part)
    financed_value = min(cash + capacity, whole * cash // (whole - part), equity_limit)
    purchased = min(demand, max(cash, financed_value) // price)
    value = purchased * price
    down_payment = min(cash, value)
    return purchased, value - down_payment, down_payment


def _reconcile(before, receipt, *, price, available, liquid_low, liquid_high, purchase_budget):
    paid = receipt.interest + receipt.principal_paid
    if (receipt.originated + receipt.cash_out + receipt.surplus > liquid_high + paid
            or paid + receipt.down_payment > liquid_low
            or (purchase_budget is not None and receipt.down_payment > purchase_budget)
            or not 0 <= receipt.purchased <= available
            or not 0 <= receipt.foreclosed <= before.owned
            or receipt.available != available - receipt.purchased + receipt.foreclosed
            or receipt.loan.owned != before.owned + receipt.purchased - receipt.foreclosed
            or receipt.purchased * price != receipt.down_payment + receipt.originated
            or receipt.foreclosed * price != receipt.recovery + receipt.surplus
            or (receipt.loan.liability + paid + receipt.recovery + receipt.loss
                != before.liability + receipt.interest_accrued + receipt.originated + receipt.cash_out)):
        raise ArithmeticError('mortgage cash, claim or title does not reconcile')
    # Compute each sector's cash independently from the gross legs so the
    # consolidated posting cannot omit a leg or count the purchase draw twice.
    low = liquid_low - paid - receipt.down_payment + receipt.cash_out + receipt.surplus
    high = (liquid_high + paid - receipt.originated - receipt.cash_out - receipt.surplus
            + receipt.purchased * price)
    if (min(low, high) < 0 or low + high != liquid_low + liquid_high
            or liquid_low - low != receipt.payment or high - liquid_high != receipt.payment):
        raise ArithmeticError('mortgage cash postings do not reconcile')
    return receipt


def step(loan: Loan, *, price: int, available: int, liquid_low: int, liquid_high: int,
         income: int, rate: float, rule: household.HouseholdRule, demand: int,
         refinance: bool = True, originate: bool = True,
         purchase_budget: int | None = None) -> Settlement:
    """Service, foreclose or fund an existing-home transfer in one quarter."""
    _amounts(price, available, liquid_low, liquid_high, income, demand)
    if purchase_budget is not None:
        _amounts(purchase_budget)
    if price == 0 or not isfinite(rate) or rate < 0:
        raise ValueError('expected a positive per-lot price and nonnegative annual rate')
    quarterly_rate = Fraction(str(rate)) / 4
    balance = household.Balance(loan.owned * price, loan.principal,
                                loan.principal_arrears, loan.interest_arrears)
    service = household.service(balance, liquid_low, replace(rule, interest_rate=quarterly_rate))
    serviced = service.balance
    arrears = serviced.principal_arrears + serviced.interest_arrears
    closing = Loan(loan.owned, serviced.principal, serviced.principal_arrears,
                   serviced.interest_arrears, loan.delinquent_quarters + 1 if arrears else 0)
    receipt = Settlement(closing, available, service.interest_accrued,
                         service.interest_paid, service.principal_paid)
    cash = liquid_low - service.paid
    funding = liquid_high + service.paid

    if closing.delinquent_quarters >= DEFAULT_QUARTERS:
        mark = price * closing.owned
        recovery = min(mark, closing.liability)
        surplus = mark - recovery
        if surplus <= funding:
            receipt = replace(receipt, loan=opening(0, 0), available=available + closing.owned,
                              foreclosed=closing.owned, recovery=recovery, surplus=surplus,
                              loss=closing.liability - recovery)
    elif not closing.arrears:
        service_budget = int(income * MAX_SERVICE_SHARE)
        service_rate = quarterly_rate + Fraction(str(rule.principal_rate))
        affordable = int(service_budget / service_rate)
        capacity = min(funding, max(0, affordable - closing.principal))
        purchase_cash = cash if purchase_budget is None else min(cash, purchase_budget)
        purchased, draw, down = _purchase(closing, price, min(demand, available), purchase_cash,
                                         capacity if originate else 0)
        if purchased:
            receipt = replace(receipt, loan=opening(closing.owned + purchased, closing.principal + draw),
                              available=available - purchased, purchased=purchased, originated=draw,
                              down_payment=down)
        elif refinance and closing.owned:
            secured = int(price * closing.owned * MAX_LTV)
            cash_out = min(capacity, max(0, secured - closing.principal), max(0, income - cash))
            receipt = replace(receipt, loan=opening(closing.owned, closing.principal + cash_out),
                              cash_out=cash_out)

    return _reconcile(loan, receipt, price=price, available=available,
                      liquid_low=liquid_low, liquid_high=liquid_high,
                      purchase_budget=purchase_budget)
