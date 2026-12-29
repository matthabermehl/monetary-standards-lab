"""Deterministic partial-equilibrium credit screen for a single synthetic cohort."""

from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cache
from itertools import product

from lab.contracts import LoanTerms, PilotChargeOff, advance, originate, quarterly_coupon

PRINCIPAL = 4800
HORIZON = 60
PRICE_SCALE = 100_000
PROTECTED = 1350
NEEDS = 1760
STANDARDS = {"fiat": 50, "btc": -50, "fixed_twin": -50}
CAPS = {"cap_no_extension": (27, 40), "cap_extension": (27, HORIZON),
        "cap8_no_extension": (8, 40), "cap8_extension": (8, HORIZON)}
DEBT = ("fixed", *CAPS, "income_share", "uf",
        "declining_2pct", "long_fixed")
CONTINGENT = ("revenue_share", "equity_share")
MENUS = {
    "bank": DEBT,
    "term_pool": DEBT,
    "direct": DEBT,
    "defi": DEBT,
    "revenue_equity": CONTINGENT,
}
# Up-front servicing ticks, liquidity disutility in bps per year, and weight
# on expected downside to matched cash. These are institutional assumptions.
FUNDING = {
    "bank": (95, 35, 12),
    "term_pool": (115, 60, 15),
    "direct": (155, 85, 25),
    "defi": (135, 65, 10),
    "revenue_equity": (195, 95, 28),
}
CAPACITY = {"term_pool": 20_000, "direct": 10_000, "defi": 10_000,
            "revenue_equity": 15_000}
SHOCKS = ("normal", "temporary", "permanent", "drought")
BELIEFS = (("normal", 70), ("temporary", 20), ("permanent", 10))
PRICING = ("posted", "grid")
COUPONS = (0, 200, 400, 600, 900, 1200, 1600, 2000)
SHARES = (1500, 2500, 3500, 4500, 5500, 6500, 7500, 8500, 9500)
DECLINE_FACTOR = (1 + quarterly_coupon(Fraction(-2, 100))).limit_denominator(10**8)
DECLINE_WEIGHTS = tuple(DECLINE_FACTOR ** quarter for quarter in range(40))


@dataclass(frozen=True)
class Borrower:
    index: int
    wage: int
    cash: int
    collateral: int


# Exogenous application order. Cash is already net of the transaction reserve.
BORROWERS = (
    Borrower(0, 1690, 400, 0),
    Borrower(1, 1890, 1100, 5520),
    Borrower(2, 1510, 100, 0),
    Borrower(3, 2200, 1500, 3500),
    Borrower(4, 1770, 700, 0),
    Borrower(5, 2040, 1300, 5600),
    Borrower(6, 1560, 350, 0),
    Borrower(7, 2280, 5200, 0),
)


@dataclass(frozen=True)
class Claim:
    payments: int
    interest: int
    recovered: int
    loss: int
    collateral_sale: int
    cash_shortfall: int
    close_quarter: int
    need_gap: int
    hardship_quarters: int
    protected_gap: int
    project_income: int
    service_quarters: int
    cash_paid_real: int
    collateral_lost_real: int
    closure: str
    permitted_deferral: int


@dataclass(frozen=True)
class Offer:
    institution: str
    contract: str
    rate_bps: int
    cost: int
    margin: Fraction
    borrower_value: int


def cases():
    """Yield the declared scenario lattice. Shares use a separate bps scale."""
    policies = [(institution, contract) for institution, contracts in MENUS.items()
                for contract in contracts] + [("competition", "menu")]
    for standard, (institution, contract), shock, pricing in product(
            STANDARDS, policies, SHOCKS, PRICING):
        yield dict(standard=standard, institution=institution, contract=contract,
                   shock=shock, pricing=pricing)


def scale(ticks, numerator, denominator):
    return round(Fraction(ticks * numerator, denominator))


@cache
def prices(standard):
    factor = Fraction(10000 + STANDARDS[standard], 10000)
    return tuple(round(PRICE_SCALE * factor ** quarter) for quarter in range(HORIZON + 1))


def cashflows(borrower, quarter, shock, has_project):
    affected = shock == "permanent" and quarter >= 6
    temporary = shock == "temporary" and 6 <= quarter <= 12
    if affected:
        wage = scale(borrower.wage, 69, 100)
        business = 95
    elif temporary:
        wage = scale(borrower.wage, 52, 100)
        business = 45
    else:
        rebound = shock == "temporary" and 13 <= quarter <= 17
        wage = scale(borrower.wage, 118, 100) if rebound else borrower.wage
        business = 245 if rebound else 205
    business = business if has_project else 0
    return wage + business, business


@cache
def declining_opening_instalment(rate):
    discounted_weights = sum(weight / (1 + rate) ** quarter
                             for quarter, weight in enumerate(DECLINE_WEIGHTS, 1))
    return PRINCIPAL / discounted_weights


@cache
def project(borrower, standard, contract, rate_bps, shock, institution):
    path = prices(standard)
    is_debt = contract in DEBT
    funded = contract != "none"
    haircut = 85
    if is_debt:
        amortization = HORIZON if contract == "long_fixed" else 40
        expiry = HORIZON if contract == "income_share" else amortization
        design = "share" if contract == "income_share" else "level"
        cap_pct = 27
        if contract in CAPS:
            cap_pct, expiry = CAPS[contract]
            design = "cap"
        state = originate(LoanTerms(PRINCIPAL, amortization, expiry, design,
                                   Fraction(rate_bps, 40_000), borrower.wage + 205, Fraction(cap_pct, 100)))
    else:
        state = None
    revenue_remaining = 2 * PRINCIPAL
    payments = interest = recovered = loss = sale = paid_real = seized_real = 0
    need_gap = hardship = protected_gap = project_income = deferral = 0
    closure = ""
    close = 0
    for quarter, index in enumerate(path[1:], 1):
        income, business = cashflows(borrower, quarter, shock, funded)
        project_income += business
        nominal_income = scale(income, index, PRICE_SCALE)
        nominal_free = max(0, nominal_income - scale(PROTECTED, index, PRICE_SCALE))
        payment = 0
        if state is not None and not closure:
            if contract == "declining_2pct":
                scheduled = declining_opening_instalment(state.terms.rate) * DECLINE_WEIGHTS[quarter - 1]
                state = replace(state, base_instalment=scheduled)
            if contract == "uf":
                released = path[quarter - 1]
                local_free = nominal_free * PRICE_SCALE // released
                local_income = scale(nominal_income, PRICE_SCALE, released)
            else:
                released = PRICE_SCALE
                local_free = nominal_free
                local_income = nominal_income
            entry = advance(state, quarter, local_income, local_free, pilot=PilotChargeOff(3))
            state = entry.state
            payment = scale(entry.payment_ticks, released, PRICE_SCALE)
            interest += entry.interest_ticks
            deferral += entry.forgone_service_ticks
            if state.closure:
                closure = state.closure
                close = quarter
                loss = scale(entry.loss_ticks, released, PRICE_SCALE)
                if loss and institution == "defi":
                    # A funded external buyer pays for the seized security.
                    # An equivalent partial position can be sold at the haircut.
                    possible = scale(borrower.collateral, haircut, 100)
                    recovered = sale = min(loss, possible)
                    seized_real = scale(sale, 100 * PRICE_SCALE, haircut * index)
                    loss -= recovered
        elif contract in CONTINGENT and not closure:
            # Revenue investors share receipts before the 70-tick operating
            # expense. Equity investors receive a share of net operating cash.
            base = business + 70 if contract == "revenue_share" else business
            payment = min(nominal_free, scale(base, rate_bps * index, 10000 * PRICE_SCALE))
            if contract == "revenue_share":
                payment = min(revenue_remaining, payment)
                revenue_remaining -= payment
            if quarter == HORIZON or (contract == "revenue_share" and not revenue_remaining):
                close = quarter
                closure = "contingent_end"
        if not 0 <= payment <= nominal_free:
            raise ValueError("payment exceeds cleared funds")
        payments += payment
        # The nominal payment is the ledger amount. For the needs measure
        # avoid a reverse-conversion tick breaching the real protected tier.
        paid_real += scale(payment, PRICE_SCALE, index)
        spent_real = min(max(0, income - PROTECTED), scale(payment, PRICE_SCALE, index))
        remaining = income - spent_real
        gap = max(0, NEEDS - remaining)
        need_gap += gap
        hardship += bool(gap)
        protected_gap += max(0, PROTECTED - remaining)
    if is_debt and not closure:
        raise ValueError("unclosed debt at horizon")
    return Claim(payments, interest, recovered, loss, sale, max(0, PRINCIPAL - payments - recovered)
                 if contract in DEBT + CONTINGENT else 0, close, need_gap, hardship,
                 protected_gap, project_income, HORIZON if funded else 0, paid_real,
                 seized_real, closure, deferral)


def bank_waterfall(pnl, equity, deposits):
    """Close the isolated book with no insurance or external recapitalization."""
    closing_equity = max(0, equity + pnl)
    impaired = max(0, -(equity + pnl))
    if impaired > deposits:
        raise ValueError("unfunded bank obligations beyond the modelled balance sheet")
    return closing_equity, deposits - impaired, impaired


def eligible(borrower, institution):
    if institution == "defi":
        return borrower.collateral >= scale(PRINCIPAL, 115, 100)
    floor = {"bank": 1650, "term_pool": 1510, "direct": 1560, "revenue_equity": 1510}
    return borrower.wage >= floor[institution]


def outcomes_for(borrower, standard, institution, contract, rate):
    return [(shock, weight, project(borrower, standard, contract, rate, shock, institution))
            for shock, weight in BELIEFS]


def service_value(borrower):
    return HORIZON * (96 + borrower.index % 3 * 18)


@cache
def outside_value(borrower, standard):
    baseline = 0
    if borrower.cash >= PRINCIPAL:
        # The durable's service value is common across the ways to finance it.
        # Savings spent on it incur an explicit small precautionary cost.
        for shock, weight in BELIEFS:
            self_funded = project(borrower, standard, "self", 0, shock, "")
            unfunded = project(borrower, standard, "none", 0, shock, "")
            baseline += weight * (self_funded.project_income
                                  + (unfunded.need_gap - self_funded.need_gap) // 2)
        baseline = service_value(borrower) + scale(baseline, 1, 100) - PRINCIPAL - 120
    return max(0, baseline)


@cache
def offers(borrower, standard, institution, contract, pricing, alternative_index=None):
    cost, liquidity_bps, risk_pct = FUNDING[institution]
    horizon_index = prices(standard)[-1]
    # Express the best terminal cash alternative in local ticks *before*
    # assessing each outcome's downside. Opening exchange parity is one.
    outside = Fraction((PRINCIPAL + cost) * horizon_index,
                       horizon_index if alternative_index is None else alternative_index)
    receipts = []
    if contract in CONTINGENT:
        rates = SHARES if pricing == "grid" else (5500,)
    else:
        rates = COUPONS if pricing == "grid" else (600,)
    for rate in rates:
        outcomes = outcomes_for(borrower, standard, institution, contract, rate)
        expected = downside = locked = utility = 0
        for shock, weight, result in outcomes:
            net = result.payments + result.recovered - outside
            expected += weight * net
            downside += weight * max(0, -net)
            locked += weight * result.close_quarter
            unfunded = project(borrower, standard, "none", 0, shock, "")
            utility += weight * (result.project_income - result.cash_paid_real
                                 - result.collateral_lost_real
                                 + (unfunded.need_gap - result.need_gap) // 2
                                 - 400 * (result.closure == "default"))
        certainty = Fraction(expected, 100) - Fraction(downside * risk_pct, 10_000)
        # Cash is the terminal numeraire for the lender comparison. Liquidity
        # charges approximate lockup and are paid through no fictitious transfer.
        certainty -= Fraction(PRINCIPAL * liquidity_bps * locked, 4_000_000)
        margin = certainty * PRICE_SCALE / horizon_index
        borrower_value = service_value(borrower) + scale(utility, 1, 100)
        if institution == "defi":
            borrower_value -= scale(borrower.collateral * locked, 1, 24_000)
        receipts.append(Offer(institution, contract, rate, cost, margin, borrower_value))
    return tuple(receipts)


def run(standard, institution, contract, shock, pricing):
    if (standard not in STANDARDS or shock not in SHOCKS or pricing not in PRICING
            or (institution == "competition" and contract != "menu")
            or (institution != "competition" and contract not in MENUS.get(institution, ()))):
        raise ValueError("unknown credit case")
    policies = ([(name, design) for name, menu in MENUS.items() for design in menu]
                if institution == "competition" else [(institution, contract)])
    # A funding drought is public at origination. It changes opening capacity,
    # while the income paths used for quotation are unchanged.
    drought = shock == "drought"
    wallets = {name: cash // (2 if drought else 1) for name, cash in CAPACITY.items()}
    shared = 24_500 if drought else 36_000
    reserves = 16_000 if drought else 28_000
    deposits = 23_000 if drought else 35_000
    opening_equity = 13_000
    bank_loans = 20_000
    costs = bank_costs = bank_pnl = 0
    counts = Counter()
    totals = Counter()
    chosen_contracts = Counter()
    chosen_institutions = Counter()
    for borrower in BORROWERS:
        fallback = outside_value(borrower, standard)
        screened = [(name, design) for name, design in policies if eligible(borrower, name)]
        candidates = [quote for name, design in screened
                      for quote in offers(borrower, standard, name, design, pricing)]
        demanded = [quote for quote in candidates if quote.borrower_value > fallback]
        viable = [quote for quote in demanded if quote.margin >= 0]
        costs_by_channel = {
            name: wallets.get(name, reserves - scale(deposits, 20, 100))
            for name in MENUS
        }
        available = []
        for quote in viable:
            capital_ok = (opening_equity - bank_costs - quote.cost
                          >= scale(bank_loans + PRINCIPAL, 10, 100))
            if (PRINCIPAL + quote.cost <= min(shared, costs_by_channel[quote.institution])
                    and (quote.institution != "bank" or capital_ok)):
                available.append(quote)
        if not available:
            if fallback:
                reason = "self_funded"
            elif not screened:
                reason = "underwriting_denied"
            elif not demanded:
                reason = "borrower_declined"
            elif not viable:
                reason = "no_viable_offer"
            else:
                reason = "capacity_denied"
            counts[reason] += 1
            observed = project(borrower, standard, "self" if fallback else "none", 0, shock, "")
        else:
            choice = min(available, key=lambda quote: (-quote.borrower_value, -quote.margin,
                                                       quote.institution, quote.contract, quote.rate_bps))
            exposure = PRINCIPAL + choice.cost
            shared -= exposure
            costs += choice.cost
            if choice.institution == "bank":
                reserves -= exposure
                bank_loans += PRINCIPAL
                bank_costs += choice.cost
            else:
                wallets[choice.institution] -= exposure
            observed = project(borrower, standard, choice.contract, choice.rate_bps, shock, choice.institution)
            if choice.institution == "bank":
                bank_pnl += observed.payments + observed.recovered - exposure
            counts["funded"] += 1
            counts["lower_wage_funded"] += borrower.wage < 1700
            counts["defaulted"] += observed.closure == "default"
            counts["expired"] += observed.closure == "expiry"
            chosen_contracts[choice.contract] += 1
            chosen_institutions[choice.institution] += 1
            totals["expected_margin_real_ticks"] += choice.margin
            if choice.contract in CONTINGENT:
                totals["quoted_share_bps_sum"] += choice.rate_bps
            else:
                totals["quoted_rate_bps_sum"] += choice.rate_bps
            if choice.contract in CAPS:
                totals["permitted_cap_deferral_ticks"] += observed.permitted_deferral
        totals["received_ticks"] += observed.payments + observed.recovered
        totals["collateral_recovery_ticks"] += observed.recovered
        totals["debt_chargeoff_ticks"] += observed.loss
        totals["unrecovered_principal_ticks"] += observed.cash_shortfall
        totals["need_gap_real_ticks"] += observed.need_gap
        totals["protected_gap_real_ticks"] += observed.protected_gap
        totals["hardship_quarters"] += observed.hardship_quarters
        totals["service_quarters"] += observed.service_quarters
        totals["project_income_real_ticks"] += observed.project_income
        baseline = project(borrower, standard, "none", 0, shock, "")
        totals["unfinanced_need_gap_real_ticks"] += baseline.need_gap
    advanced = counts["funded"] * PRINCIPAL
    basis = advanced + costs
    end_price = prices(standard)[-1]
    equity, _, impairment = bank_waterfall(bank_pnl, opening_equity, deposits)
    return {
        "households": len(BORROWERS),
        "lower_wage_households": sum(borrower.wage < 1700 for borrower in BORROWERS),
        **{key: counts[key] for key in ("funded", "self_funded", "underwriting_denied",
            "borrower_declined", "no_viable_offer", "capacity_denied", "defaulted", "expired",
            "lower_wage_funded")},
        **{key: totals[key] for key in ("received_ticks", "collateral_recovery_ticks",
            "debt_chargeoff_ticks", "permitted_cap_deferral_ticks", "unrecovered_principal_ticks",
            "need_gap_real_ticks", "protected_gap_real_ticks",
            "hardship_quarters", "service_quarters", "project_income_real_ticks",
            "unfinanced_need_gap_real_ticks", "quoted_rate_bps_sum", "quoted_share_bps_sum")},
        **{f"funded_{name}": chosen_institutions[name] for name in MENUS},
        **{f"chosen_{name}": chosen_contracts[name] for name in DEBT + CONTINGENT},
        "advanced_ticks": advanced,
        "self_financed_ticks": counts["self_funded"] * PRINCIPAL,
        "origination_cost_ticks": costs,
        "expected_margin_real_ticks": round(totals["expected_margin_real_ticks"]),
        "saver_hold_real_ticks": scale(basis, PRICE_SCALE, end_price),
        "saver_fund_real_ticks": scale(totals["received_ticks"], PRICE_SCALE, end_price),
        "saver_excess_real_ticks": scale(totals["received_ticks"], PRICE_SCALE, end_price)
                                  - scale(basis, PRICE_SCALE, end_price),
        "bank_uninsured_loss_ticks": impairment,
        "bank_equity_change_ticks": equity - opening_equity,
        "bank_settlement_room_ticks": (reserves - scale(deposits, 20, 100)
                                      if institution in ("bank", "competition") else 0),
    }
