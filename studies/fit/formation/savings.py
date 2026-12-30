"""Renew existing term deposits with the prior purchase and settlement ledger."""

from studies.fit.continuity import savings as prior


def rule(report):
    """Use chartered-bank term share and chequable expenditure coverage."""
    summary = report['training_summary']
    return prior.SavingsRule(summary['term_share']['median'],
                             summary['chequable_to_expenditure']['median'])


def _addition(closing_balance, surviving_term, released, net_flows, dividend, spending, rule):
    fresh_savings = max(0, net_flows) + dividend
    room = max(0, rule.target(closing_balance, spending) - surviving_term)
    return min(released + fresh_savings, room)


def close_savings(funds, spending, dividend, quarterly_spending, rule):
    """Renew after purchases, using matured principal and fresh savings."""
    prior._amounts(spending, dividend)
    if spending > funds.liquid:
        raise ValueError('household spending exceeds purchase authority')
    if len(funds.savings.due) != rule.maturity:
        raise ValueError('changed savings maturity calendar')
    locked = funds.savings.locked
    balance = funds.liquid + locked - spending + dividend
    addition = _addition(balance, locked, funds.released, funds.income - spending, dividend,
                         quarterly_spending, rule)
    return prior.Savings(funds.savings.due[:-1] + (addition,))


def validate_settlement(before, after, balance, opening_balance, dividend, quarterly_spending, rule):
    """Reconcile the classification with opening and settled bank deposits."""
    prior._amounts(balance, opening_balance, dividend)
    released = before.due[0]
    surviving_term = before.locked - released
    if (len(before.due) != rule.maturity or before.locked > opening_balance
            or balance - dividend < surviving_term):
        raise ArithmeticError('invalid renewed savings settlement')
    net_flows = balance - opening_balance - dividend
    addition = _addition(balance, surviving_term, released, net_flows, dividend,
                         quarterly_spending, rule)
    if after.due != before.due[1:] + (addition,):
        raise ArithmeticError('invalid renewed savings settlement')


def coverage(balance, locked, spending, report):
    """Compare modeled and historical deposit coverage in quarters of spending."""
    prior._amounts(balance, locked, spending)
    if locked > balance:
        raise ValueError('restricted savings exceed household deposits')
    modeled = {
        'total': balance / spending if spending else None,
        'accessible': (balance - locked) / spending if spending else None,
        'term': locked / spending if spending else None,
        'term_share': locked / balance if balance else None,
    }
    summary = report['training_summary']
    historical = {
        'total': summary['personal_deposits_to_expenditure']['median'],
        'accessible': summary['nonterm_to_expenditure']['median'],
        'term': summary['term_to_expenditure']['median'],
        'term_share': summary['term_share']['median'],
    }
    return dict(model=modeled, historical=historical,
                gap={key: None if value is None else value - historical[key]
                     for key, value in modeled.items()})
