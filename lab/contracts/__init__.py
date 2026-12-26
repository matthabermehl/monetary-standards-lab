"""Pure quarterly loan schedules. A caller owns cash posting and workout law."""
from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction


def require(test, reason):
    if not test:
        raise ValueError(reason)


def quarterly_coupon(annual: int | Fraction) -> Fraction:
    """Convert an effective annual coupon at fixed decimal precision."""
    require(type(annual) in (int, Fraction) and annual > -1, "invalid annual coupon")
    gross = Fraction(1) + annual
    with localcontext(Context(prec=50, rounding=ROUND_HALF_EVEN)):
        factor = (Decimal(gross.numerator) / Decimal(gross.denominator)).sqrt().sqrt()
        if Fraction(1, 2) <= gross <= 2:
            # Factor x**4 - 1 to preserve the sign and magnitude near par.
            return annual / Fraction((factor + 1) * (factor * factor + 1))
        return Fraction(factor) - 1


@dataclass(frozen=True, slots=True)
class LoanTerms:
    principal_ticks: int
    amortization_quarters: int
    expiry_quarter: int
    design: str
    rate: Fraction
    reference_earnings_ticks: int
    cap_share: Fraction = Fraction(1, 4)

    def __post_init__(self):
        for amount in (self.principal_ticks, self.amortization_quarters,
                       self.expiry_quarter, self.reference_earnings_ticks):
            require(type(amount) is int and amount > 0, "terms require positive integer counts")
        require(self.design in ("level", "cap", "share"), "unknown loan design")
        require(type(self.rate) is Fraction and self.rate > -1, "invalid quarterly coupon")
        require(type(self.cap_share) is Fraction and 0 <= self.cap_share <= 1,
                "invalid cap share")
        require(self.expiry_quarter >= self.amortization_quarters and
                (self.design != "level" or self.expiry_quarter == self.amortization_quarters),
                "invalid expiry for loan design")


@dataclass(frozen=True, slots=True)
class LoanState:
    terms: LoanTerms
    base_instalment: Fraction
    quarter: int
    balance_ticks: int
    arrears_ticks: int = 0
    accrual_carry_ticks: Fraction = Fraction(0)
    closure: str | None = None
    arrears_carry_ticks: Fraction = Fraction(0)


@dataclass(frozen=True, slots=True)
class Payment:
    state: LoanState
    payment_ticks: int
    interest_ticks: int
    exact_interest_ticks: Fraction
    arrears_memo_ticks: int
    forgone_service_ticks: int
    loss_ticks: int
    terminal_rounding_ticks: Fraction
    negative_amortization: bool
    arrears_rounding_ticks: Fraction


@dataclass(frozen=True, slots=True)
class PilotChargeOff:
    """Opt-in zero-recovery rule for the synthetic fixture."""
    arrears_instalments: int

    def __post_init__(self):
        require(type(self.arrears_instalments) is int and self.arrears_instalments > 0,
                "arrears threshold must be a positive instalment count")


def originate(terms: LoanTerms) -> LoanState:
    """Calculate the unrounded level instalment in settlement ticks."""
    rate = terms.rate
    quarters = terms.amortization_quarters
    if rate:
        discount_sum = (1 - (1 + rate) ** -quarters) / rate
    else:
        discount_sum = Fraction(quarters)
    return LoanState(terms, terms.principal_ticks / discount_sum, 0, terms.principal_ticks)


def advance(state: LoanState, quarter: int, earnings_ticks: int, available_ticks: int,
            *, pilot: PilotChargeOff | None = None) -> Payment:
    """Service one quarter with verified earnings and cleared funds after protection."""
    require(state.closure is None, "payment after closure")
    require(type(quarter) is int and quarter == state.quarter + 1, "quarter must follow prior service")
    require(type(earnings_ticks) is int and earnings_ticks >= 0, "invalid earnings ticks")
    require(type(available_ticks) is int, "available funds must be integer ticks")
    require(pilot is None or type(pilot) is PilotChargeOff, "invalid pilot rule")
    terms = state.terms
    opening = state.balance_ticks + state.accrual_carry_ticks
    exact_interest = opening * terms.rate
    exact_due_balance = opening + exact_interest
    due_balance = round(exact_due_balance)
    residual = exact_due_balance - due_balance
    interest = due_balance - state.balance_ticks

    ceiling = None
    instalment = round(state.base_instalment)
    if terms.design == "cap":
        ceiling = int(terms.cap_share * earnings_ticks)
        required = min(instalment, ceiling)
    elif terms.design == "share":
        required = round(state.base_instalment * earnings_ticks / terms.reference_earnings_ticks)
    else:
        required = instalment
    opening_memo = state.arrears_ticks + state.arrears_carry_ticks
    exact_owed = min(exact_due_balance, required + opening_memo * (1 + terms.rate))
    if terms.design == "level" and quarter == terms.amortization_quarters:
        exact_owed = exact_due_balance
    owed = round(exact_owed)
    memo_residual = exact_owed - owed
    payment = min(max(available_ticks, 0), owed)
    if ceiling is not None:
        payment = min(payment, ceiling)
    arrears = owed - payment
    balance = due_balance - payment
    grew = balance + residual > opening

    closure = None
    loss = 0
    if balance == 0:
        closure = "repaid"
    elif pilot is not None and arrears >= pilot.arrears_instalments * state.base_instalment:
        closure = "default"
    elif quarter == terms.expiry_quarter:
        closure = "expiry"
    if closure and pilot is not None:
        loss, balance = balance, 0

    # At exit from servicing the sub-tick residual leaves the live accrual carry.
    remaining_carry = residual if closure is None else Fraction(0)
    terminal_rounding = residual - remaining_carry
    memo_carry = memo_residual if closure is None and arrears else Fraction(0)
    memo_rounding = memo_residual - memo_carry
    next_state = LoanState(terms=terms, base_instalment=state.base_instalment, quarter=quarter,
                           balance_ticks=balance, arrears_ticks=arrears if balance else 0,
                           accrual_carry_ticks=remaining_carry, closure=closure,
                           arrears_carry_ticks=memo_carry)
    forgone_service = max(0, min(due_balance, instalment) - min(due_balance, required))
    return Payment(next_state, payment, interest, exact_interest, arrears,
                   forgone_service, loss, terminal_rounding, grew, memo_rounding)
