"""Finite, separate training and private reporting calculations."""
from dataclasses import replace
from fractions import Fraction

from lab.contracts import advance, originate
from lab.quotes import price_menu

from .model import Report


def _payments(application, product, coupon_bps, path):
    if product.design == "one_year_bullet":
        due = round(application.principal_ticks * (1 + Fraction(coupon_bps, 10_000)))
        return min(due, path.available_ticks[3])
    state = originate(product.schedule(application, coupon_bps))
    paid = 0
    for age, (earnings, cash) in enumerate(zip(path.earnings_ticks, path.available_ticks), 1):
        row = advance(state, age, earnings, cash)
        paid += row.payment_ticks
        state = row.state
        if state.closure is not None:
            break
    return paid


def report_choice(application, product, coupon_bps, path, reporting):
    """Evaluate the disclosed tick-equivalent utility and corrected cash cap."""
    baseline = Fraction(application.principal_ticks * (path.coupon_limit_bps - coupon_bps), 10_000)
    choice = Report(Fraction(0), 0, Fraction(0), Fraction(0), Fraction(0), baseline)
    selected = path
    if len(reporting.hidden_shares) == 1 or product.design not in ("cap", "share"):
        return choice, selected
    truthful_paid = _payments(application, product, coupon_bps, path)
    collectibility = sum(path.available_ticks[:product.expiry_quarters]) - truthful_paid
    for share in reporting.hidden_shares[1:]:
        earnings = tuple(int(ticks * (1 - share)) for ticks in path.earnings_ticks)
        concealed = sum(path.earnings_ticks[:product.expiry_quarters]) - sum(earnings[:product.expiry_quarters])
        reported = replace(path, earnings_ticks=earnings)
        savings = truthful_paid - _payments(application, product, coupon_bps, reported)
        cost = reporting.concealment_cost_per_tick * concealed
        correction = reporting.audit_probability * savings
        penalty = reporting.audit_probability * min(collectibility, reporting.penalty_per_tick * concealed)
        trial = Report(share, savings, cost, correction, penalty, baseline + savings - cost - correction - penalty)
        if trial.surplus_ticks > choice.surplus_ticks:
            choice, selected = trial, reported
    return choice, selected


def quote_value(application, segmenter, product, lender, training, coupon_bps, reporting, hurdle_per_tick):
    """Reweight training only, then value the incremental loan through E01."""
    cases = []
    for scenario in training.scenarios:
        truth = scenario.borrower
        report, reported = report_choice(application, product, coupon_bps, truth, reporting)
        limit = coupon_bps + int(report.surplus_ticks > 0)
        audit = reporting.audit_probability if report.hidden_share else Fraction(0)
        for tag, share, branch in (("reported", 1 - audit, reported), ("corrected", audit, truth)):
            if share:
                cases.append(replace(scenario, draw_id=f"{tag}:{scenario.draw_id}", weight=scenario.weight * share,
                                     borrower=replace(branch, coupon_limit_bps=limit)))
    tape = replace(training, scenarios=tuple(cases))
    # Whole-portfolio fixed costs, custody and participation are assessed at clearing.
    funding = replace(lender.funding, subscription_ticks=application.principal_ticks + lender.funding.loan_cost_ticks,
                      fixed_cost_ticks=0, custody_fee_ticks=0, liquid_premium_baskets=Fraction(0))
    menu = price_menu(application, segmenter, product, funding, tape, (coupon_bps,),
                      hurdle_baskets=hurdle_per_tick * application.principal_ticks)
    row = menu.rows[0]
    return row.marginal_baskets, row.take_up
