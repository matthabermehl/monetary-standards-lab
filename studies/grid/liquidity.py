"""One-period synthetic re-lending and prefunded stabilization ledger."""

from decimal import Decimal
from fractions import Fraction
from itertools import product


REGIMES = ("fiat", "btc", "fixed_conventional", "btc_backed_fractional")
RULES = ("none", "net_money", "net_credit", "gross_credit", "cpi")
INTERVENTIONS = ("none", "recap", "mortgage", "sme_guarantee", "household", "pension")
FUNDING_SOURCES = ("earmarked", "premium")

TICKS = 100
OPEN_DEPOSITS = 100 * TICKS
OPEN_LOANS = 80 * TICKS
OPEN_RESERVES = 30 * TICKS
OPEN_EQUITY = 10 * TICKS
REPAYMENT = 10 * TICKS
MONEY_CAP = OPEN_DEPOSITS // 40
CREDIT_CAP = OPEN_LOANS // 40
PRICE_TARGET = Fraction(5, 2)
FUND_REQUEST = {
    "none": 0,
    "recap": 600,
    "mortgage": 600,
    "sme_guarantee": 400,
    "household": 1500,
    "pension": 600,
}


def cases():
    """Yield deterministic baseline, policy-interaction and forecast-error cells."""
    def cell(regime, rule, defaults, demand, redemption=0, intervention="none",
             fund_budget=0, funding_source="earmarked", price_shock=0):
        return dict(regime=regime, rule=rule, defaults=defaults, demand=demand,
                    redemption=redemption, intervention=intervention,
                    fund_budget=fund_budget, funding_source=funding_source,
                    price_shock=price_shock)

    for settings in product(REGIMES, RULES, (0, 3), (7, 10, 12.5, 18, 40)):
        yield cell(*settings)
    for regime, rule, defaults, redemption in product(REGIMES, RULES, (0, 3), (12, 22, 34, 48)):
        yield cell(regime, rule, defaults, 18, redemption)
    for regime, rule, defaults, redemption, intervention, budget in product(
        REGIMES, RULES, (0, 3), (0, 34), INTERVENTIONS, (2, 8, 15)
    ):
        yield cell(regime, rule, defaults, 18, redemption, intervention, budget, "premium")
    for regime, rule, price_shock in product(REGIMES, RULES, (-1, 1)):
        yield cell(regime, rule, 0, 18, price_shock=price_shock)


def _ticks(value):
    quantity = Decimal(str(value)) * TICKS
    if not quantity.is_finite() or quantity != quantity.to_integral_value() or quantity < 0:
        raise ValueError("Cash and loan inputs must be nonnegative multiples of 0.01")
    return int(quantity)


def run(*, regime="btc", rule="none", defaults=0, demand=18, redemption=0,
        intervention="none", fund_budget=0, funding_source="earmarked", price_shock=0):
    """Return flat balance, flow and constraint fields, in nominal units or percent."""
    if (regime not in REGIMES or rule not in RULES or intervention not in INTERVENTIONS
            or funding_source not in FUNDING_SOURCES):
        raise ValueError("Unknown institutional, lending-rule, intervention or funding input")
    loss, wanted, requested, budget = map(_ticks, (defaults, demand, redemption, fund_budget))
    if loss > OPEN_LOANS - REPAYMENT or requested > OPEN_DEPOSITS - REPAYMENT:
        raise ValueError("Defaults and redemption cannot exceed surviving opening claims")
    surprise = Fraction(str(price_shock))

    # A principal repayment destroys a deposit, while a default writes down equity.
    reserves = OPEN_RESERVES
    deposits = OPEN_DEPOSITS - REPAYMENT
    legacy_credit = OPEN_LOANS - REPAYMENT - loss
    equity = OPEN_EQUITY - loss

    # The ring-fenced fund existed at opening. Each scenario chooses one use.
    assignment = min(FUND_REQUEST[intervention], budget)
    guarantee_payout = 0
    guarantee_claim = 0
    committed = 0
    direct_transfer = 0
    if intervention == "sme_guarantee":
        # Cover half of the eligible default, rounded down to the nearest tick.
        guarantee_claim = min(loss // 2, FUND_REQUEST[intervention])
        guarantee_payout = min(guarantee_claim, assignment)
        committed = assignment - guarantee_payout
        spent = guarantee_payout
        reserves += spent
        equity += spent
    elif intervention == "recap":
        spent = assignment
        reserves += spent
        equity += spent
    elif intervention == "mortgage":
        spent = min(assignment, legacy_credit)
        reserves += spent
        legacy_credit -= spent
    else:
        spent = assignment
        direct_transfer = spent

    fund_cash = budget - spent
    fund_available = fund_cash - committed
    fund_need = FUND_REQUEST[intervention] - (assignment if intervention == "sme_guarantee" else spent)

    # Fiat's reserve advance is collateralized, limited and triggered by a
    # withdrawal. It funds redemption and may restore its surviving reserve floor.
    advance = 0
    if regime == "fiat" and requested:
        collateral = min(24 * TICKS, legacy_credit)
        required_reserves = (deposits - requested + 4) // 5
        needed = max(0, requested + required_reserves - reserves)
        advance = min(collateral // 2, needed)
        reserves += advance

    paid = min(requested, reserves)
    reserves -= paid
    deposits -= paid
    frozen = requested - paid
    public_cash = direct_transfer + paid
    transaction_money = deposits - frozen + public_cash
    transfer_orders = Fraction(3 * direct_transfer, 5 * TICKS)
    cpi_before_lending = Fraction(1, 2) + transfer_orders / 2

    headroom = [("redemption", 0)] if frozen else []
    headroom.extend([("capital", 10 * equity - legacy_credit),
                     ("reserves", 5 * reserves - deposits)])
    if rule == "net_money":
        headroom.append((rule, OPEN_DEPOSITS + MONEY_CAP - transaction_money))
    elif rule == "net_credit":
        headroom.append((rule, OPEN_LOANS + CREDIT_CAP - legacy_credit))
    elif rule == "gross_credit":
        headroom.append((rule, CREDIT_CAP))
    elif rule == "cpi":
        headroom.append((rule, ((PRICE_TARGET - cpi_before_lending) * 500) // 1))
    limit, capacity = min(headroom, key=lambda entry: max(0, entry[1]))
    capacity = max(0, capacity)
    lending = min(wanted, capacity)
    first_limit = limit if lending < wanted else "demand"

    # A new advance creates exactly one spendable deposit. All new proceeds
    # remain on the issuer's books during the modeled window.
    deposits += lending
    credit = legacy_credit + lending
    transaction_money += lending
    base_open = OPEN_RESERVES + budget
    base_close = reserves + fund_cash + public_cash
    bank_residual = reserves + credit - deposits - equity - advance
    base_residual = base_close - base_open - advance
    if bank_residual or base_residual or fund_available < 0:
        raise ArithmeticError("Balance sheet or settlement stock failed to reconcile")
    additional_orders = transfer_orders + Fraction(2 * lending, 5 * TICKS)
    forecast_cpi = Fraction(1, 2) + additional_orders / 2
    cpi = forecast_cpi + surprise
    money_change = transaction_money - OPEN_DEPOSITS
    credit_change = credit - OPEN_LOANS
    if rule == "cpi":
        rule_excess = max(0, cpi - PRICE_TARGET)
    else:
        excess_ticks = {
            "net_money": money_change - MONEY_CAP,
            "net_credit": credit_change - CREDIT_CAP,
            "gross_credit": lending - CREDIT_CAP,
            "none": 0,
        }
        rule_excess = Fraction(max(0, excess_ticks[rule]), TICKS)

    cash_fields = dict(
        opening_deposits=OPEN_DEPOSITS, opening_loans=OPEN_LOANS,
        opening_reserves=OPEN_RESERVES, opening_equity=OPEN_EQUITY,
        principal_repaid=REPAYMENT, gross_lending=lending, denied_lending=wanted - lending,
        net_transaction_money=money_change, net_credit=credit_change,
        closing_transaction_money=transaction_money, closing_deposits=deposits,
        closing_loans=credit, closing_reserves=reserves, closing_equity=equity,
        closing_public_cash=public_cash, closing_bank_advance=advance,
        redemption_paid=paid, redemption_failed=frozen, base_issued=advance,
        base_open=base_open, base_close=base_close,
        fund_requested=FUND_REQUEST[intervention], fund_spent=spent,
        fund_unmet=fund_need, fund_committed=committed, fund_available=fund_available,
        fund_cash_close=fund_cash, unfunded_guarantee_claim=guarantee_claim - guarantee_payout,
        capital_shortfall=max(0, (credit + 9) // 10 - equity),
        reserve_shortfall=max(0, (deposits + 4) // 5 - reserves),
        direct_transfer=direct_transfer, bank_residual=bank_residual, base_residual=base_residual,
    )
    return {
        **{key: value / TICKS for key, value in cash_fields.items()},
        "first_limit": first_limit,
        "fund_payer": "prior premium payers" if funding_source == "premium" else "prior fiscal contributors",
        "additional_consumption_orders": float(additional_orders),
        "forecast_cpi_pct": float(forecast_cpi),
        "cpi_pct": float(cpi),
        "cpi_gap_pp": float(cpi - PRICE_TARGET),
        "rule_excess": float(rule_excess),
    }


def funded_transfer(*, demand, method="direct"):
    """Recycle a repaid private loan using existing settlement balances."""
    if method not in ("direct", "term_pool"):
        raise ValueError("Transfer lender must be direct or a nonredeemable term pool")
    wanted = _ticks(demand)
    # The old borrower opens with the settlement cash. Repayment moves it to
    # the private lender, which then transfers up to that cash to a new borrower.
    old_borrower_open = REPAYMENT
    repaid = old_borrower_open
    old_borrower_close = old_borrower_open - repaid
    new_borrower_close = min(repaid, wanted)
    lender_cash_close = repaid - new_borrower_close
    cash_close = old_borrower_close + new_borrower_close + lender_cash_close
    term_claim = REPAYMENT if method == "term_pool" else 0
    return {
        "principal_repaid": repaid / TICKS,
        "gross_lending": new_borrower_close / TICKS,
        "denied_lending": (wanted - new_borrower_close) / TICKS,
        "lender_cash_close": lender_cash_close / TICKS,
        "old_borrower_cash_close": old_borrower_close / TICKS,
        "new_borrower_cash_close": new_borrower_close / TICKS,
        "net_credit": (new_borrower_close - repaid) / TICKS,
        "nonredeemable_term_claim": term_claim / TICKS,
        "net_transaction_money": (cash_close - old_borrower_open) / TICKS,
        "base_open": old_borrower_open / TICKS,
        "base_close": cash_close / TICKS,
        "base_issued": 0,
    }
