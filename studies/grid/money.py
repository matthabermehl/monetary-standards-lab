"""Synthetic one-year currency, reserve and payment-choice comparisons."""
from fractions import Fraction
from math import ceil, floor

BPS = 10_000
OPENING = (3_000, 12_000, 25_000, 0, 0, 0)
PARTIES = ("borrower", "saver", "wealthy", "bank", "treasury", "insurer")
SUPPLY = sum(OPENING)
TREASURY_BTC = 4_000
INITIAL_BASKET_COST = BPS
FIAT_PRICE = 10_200
CEILING_PRICE = 10_250
ORDER_BASKETS = (334, 333, 333)
BASKETS = {
    "flat": (10_000, 10_000),
    "appreciation": (8_000, 10_000),
    "depreciation": (10_800, 10_000),
    "credit_stress": (10_000, 7_500),
    "import_shock": (13_500, 7_500),
}
ISSUE_RATES = {"crawl_200": 200, "crawl_250": 250}
ISSUE_WEIGHTS = {
    "holders": OPENING,
    "equal": (1, 1, 1, 0, 0, 0),
    "borrowers": (1, 0, 0, 0, 0, 0),
    "banks": (0, 0, 0, 1, 0, 0),
    "treasury": (0, 0, 0, 0, 1, 0),
    "insurance": (0, 0, 0, 0, 0, 1),
}
LOAN = 1_000
LOAN_PROMISE = 1_050
REGIMES = ("fiat", "direct_btc", "fixed", "fractional",
           "crawl_200", "crawl_250", "cpi_redemption", "cpi_posted")
REDEEMABLE = tuple(regime for regime in REGIMES if regime not in ("fiat", "direct_btc"))


def cases():
    for basket in BASKETS:
        for regime in REGIMES:
            issuance = "holders" if regime in ISSUE_RATES else "none"
            run_bps = 8_000 if regime in REDEEMABLE else 0
            yield dict(regime=regime, basket=basket, issuance=issuance,
                       run_bps=run_bps, market="sole")
        for regime in ISSUE_RATES:
            for issuance in ISSUE_WEIGHTS:
                if issuance != "holders":
                    yield dict(regime=regime, basket=basket, issuance=issuance,
                               run_bps=8_000, market="sole")
        for regime in ("fixed", "fractional"):
            for run_bps in (1_000, 10_000):
                yield dict(regime=regime, basket=basket, issuance="none",
                           run_bps=run_bps, market="sole")
        for market in ("competitive_low_cost", "competitive_high_cost"):
            for regime in REGIMES:
                issuance = "holders" if regime in ISSUE_RATES else "none"
                run_bps = 8_000 if regime in REDEEMABLE else 0
                yield dict(regime=regime, basket=basket, issuance=issuance,
                           run_bps=run_bps, market=market)


def _allocate(total, weights):
    """Allocate integer ticks by largest remainder, ties in party order."""
    if not total:
        return (0,) * len(weights)
    denominator = sum(weights)
    shares = [divmod(total * weight, denominator) for weight in weights]
    order = sorted(range(len(weights)), key=lambda i: (-shares[i][1], i))
    awarded = set(order[:total - sum(share for share, _ in shares)])
    return tuple(share + (i in awarded) for i, (share, _) in enumerate(shares))


def _choice(regime, market, price, coverage, offer_share):
    if regime == "fiat":
        return (False,) * len(ORDER_BASKETS)
    if market == "sole":
        return (True,) * len(ORDER_BASKETS)
    switching = {"competitive_low_cost": (50, 30, 20),
                 "competitive_high_cost": (300, 150, 80)}[market]
    payment_benefits = (10, 60, 120)
    access = (regime != "direct_btc", True, True)
    # Scores are basis points of annual payment cost, observed at the quote.
    price_advantage = (FIAT_PRICE - price) * BPS / INITIAL_BASKET_COST
    liquidity_cost = (1 - coverage) * 1_000
    shortage_cost = (1 - offer_share) * 1_000
    return tuple(
        permitted and price_advantage + benefit > cost + liquidity_cost + shortage_cost
        for permitted, benefit, cost in zip(access, payment_benefits, switching)
    )


def run(*, regime, basket, issuance, run_bps, market):
    btc_cost, recovery_bps = BASKETS[basket]
    redeemable = regime in REDEEMABLE
    reserve = (24_000 if regime == "fractional" else SUPPLY) if redeemable else 0
    illiquid = SUPPLY - reserve if regime == "fractional" else 0
    tokens = SUPPLY if redeemable else 0
    new_tokens = tokens * ISSUE_RATES.get(regime, 0) // BPS
    issued = _allocate(new_tokens, ISSUE_WEIGHTS[issuance]) if new_tokens else (0,) * len(OPENING)
    balances = tuple(a + b for a, b in zip(OPENING, issued))
    tokens += new_tokens
    quote = Fraction(SUPPLY, tokens) if regime in ISSUE_RATES else Fraction(1)
    required_quote = Fraction(btc_cost, CEILING_PRICE)
    capital = funding_gap = 0
    if regime == "cpi_redemption" and required_quote > quote:
        required_reserve = ceil(tokens * required_quote)
        capital = min(TREASURY_BTC, required_reserve - reserve)
        reserve += capital
        funding_gap = required_reserve - reserve
        quote = min(required_quote, Fraction(reserve, tokens))

    # Mark the issue's redistribution at its promise; isolated from later insurance.
    issue_marks = _allocate(floor(tokens * quote), balances) if redeemable else issued
    issue_deltas = tuple(mark - old if new_tokens else 0
                         for mark, old in zip(issue_marks, OPENING))

    loan_collected = LOAN_PROMISE * recovery_bps // BPS
    insurance = min(issued[-1], LOAN_PROMISE - loan_collected)
    borrower, saver, wealthy, bank, treasury, insurer = balances
    balances = (borrower - loan_collected, saver, wealthy,
                bank + loan_collected + insurance, treasury, insurer - insurance)

    liability = ceil(tokens * quote)
    coverage = min(Fraction(reserve, liability), 1) if redeemable else Fraction(1)
    requested = tokens * run_bps // BPS
    requested_by_party = _allocate(requested, balances)
    paid = min(requested, floor(reserve / quote))
    paid_by_party = _allocate(paid, requested_by_party)
    redeemed = floor(paid * quote)
    redeemed_by_party = _allocate(redeemed, paid_by_party)
    reserve_end = reserve - sum(redeemed_by_party)
    treasury_redeemed = redeemed_by_party[PARTIES.index("treasury")]
    local_end = tuple(balance - burned for balance, burned in zip(balances, paid_by_party))
    outstanding = sum(local_end) if redeemable else 0
    liability_end = ceil(outstanding * quote)

    # BTC price is the external numeraire. Fiat floats at its own basket quote.
    market_quote = Fraction(btc_cost, FIAT_PRICE) if regime == "fiat" else quote
    cost = Fraction(btc_cost, market_quote)
    price = min(cost, Fraction(CEILING_PRICE)) if regime == "cpi_posted" else cost
    offer_share = min(price / cost, 1)
    choose = _choice(regime, market, price, coverage, offer_share)
    candidate_orders = sum(order for order, selected in zip(ORDER_BASKETS, choose) if selected)
    unfilled = candidate_orders - floor(candidate_orders * offer_share)

    # Credit compensation is a promise-equivalent mark at the quoted conversion.
    # An outstanding promise can be more valuable than immediately available cash.
    loan_mark = floor((loan_collected + insurance) * market_quote)
    local_hold_award = 0
    if issuance == "holders":
        borrower, saver, wealthy, bank, treasury, insurer = OPENING
        hold_positions = (borrower - LOAN, saver, wealthy, bank + LOAN, treasury, insurer)
        local_hold_award = _allocate(new_tokens, hold_positions)[PARTIES.index("bank")]
    local_hold_mark = floor((LOAN + local_hold_award) * market_quote)
    breakeven_payment = ceil(Fraction(LOAN, market_quote))
    break_even_promise = max(
        breakeven_payment,
        ceil(Fraction((breakeven_payment - issued[-1]) * BPS, recovery_bps)),
    )
    results = {
        "new_tokens": new_tokens,
        "quote_btc_num": market_quote.numerator,
        "quote_token_den": market_quote.denominator,
        "btc_basket_cost_ticks": btc_cost,
        "price_basket_ticks": float(price),
        "quoted_cpi_bps": round((price / INITIAL_BASKET_COST - 1) * BPS),
        "ceiling_funding_gap_btc_ticks": funding_gap,
        "treasury_capital_used_btc_ticks": capital,
        "treasury_btc_end_ticks": TREASURY_BTC - capital + treasury_redeemed,
        "reserve_before_run_btc_ticks": reserve,
        "reserve_end_btc_ticks": reserve_end,
        "private_btc_end_ticks": SUPPLY - (reserve - capital) + redeemed - treasury_redeemed,
        "asset_end_btc_ticks": reserve_end + illiquid,
        "liability_before_run_btc_ticks": liability,
        "liability_end_btc_ticks": liability_end,
        "redemption_requested_tokens": requested,
        "redemption_paid_tokens": paid,
        "redemption_unmet_tokens": requested - paid,
        "redeemed_btc_ticks": redeemed,
        "outstanding_tokens": outstanding,
        "reserve_coverage_bps": floor(coverage * BPS),
        "end_asset_shortfall_btc_ticks": max(0, liability_end - reserve_end - illiquid),
        "candidate_users": sum(choose),
        "fiat_users": len(choose) - sum(choose),
        "candidate_orders": candidate_orders,
        "baskets_unfilled": unfilled,
        "baskets_delivered": sum(ORDER_BASKETS) - unfilled,
        "loan_repayment_local_ticks": loan_collected,
        "insurance_paid_tokens": insurance,
        "loan_payoff_btc_ticks": loan_mark,
        "loan_minus_btc_hold_ticks": loan_mark - LOAN,
        "loan_minus_btc_hold_basket_micro": floor(Fraction((loan_mark - LOAN) * 1_000_000, btc_cost)),
        "loan_minus_local_hold_btc_ticks": loan_mark - local_hold_mark,
        "local_hold_incremental_issue_tokens": local_hold_award,
        "loan_break_even_interest_bps": ceil(Fraction((break_even_promise - LOAN) * BPS, LOAN)),
    }
    for index, name in enumerate(PARTIES):
        results[f"issue_{name}_tokens"] = issued[index]
        results[f"new_issue_net_{name}_btc_ticks"] = issue_deltas[index]
        results[f"redemption_{name}_btc_ticks"] = redeemed_by_party[index]
        results[f"ending_{name}_local_ticks"] = local_end[index]
    return results
