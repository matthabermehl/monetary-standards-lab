"""Funding menus and physical innovation with the I04 dated venture accounts."""
from dataclasses import replace
from fractions import Fraction
from itertools import product

from checks.test_I04 import BALANCES, UNIT, research_supply, single_case
from lab.venture import Bid, Deployment, Forecast, Supply, replay


def cases():
    for finance, capital, technology, forecast in product(
        ('founder', 'loan', 'common', 'preferred', 'menu'),
        ('available', 'dry'), ('success', 'failure'), (50, 150)
    ):
        yield dict(finance=finance, capital=capital, technology=technology, forecast=forecast)


def run(finance, capital, technology, forecast):
    kinds = ('founder', 'loan', 'common', 'preferred') if finance == 'menu' else (finance,)
    offers = tuple(replace(single_case(k)[1], offer_id=i) for i, k in enumerate(kinds, 1))
    project, _ = single_case('founder')
    balances = BALANCES.copy()
    if capital == 'dry':
        for payer in ('investor', 'bank', 'founder'):
            balances[payer] = 10
    test_draw = Fraction(1, 2) if technology == 'success' else Fraction(9, 10)
    result = replay(
        UNIT, balances, (project,), {(17, 0): test_draw}, through=4, offers=offers,
        forecasts=(Forecast(17, 0, 0, 4, ((1, forecast),)),),
        supply=(*research_supply(0), Supply(4, 2, 'inputs', 'operation', 2, 2)),
        deployments=(Deployment(1, 17, 2, 'customer', 2, 0),),
        bids=(Bid(1, 17, 3, 'bidder', 50 if technology == 'success' else 7, liquidation=technology == 'failure'),),
    )
    venture, = result.projects
    if sum(dict(result.closing_cash).values()) != sum(balances.values()):
        raise ArithmeticError('unbalanced venture')
    chosen = next((e.detail for e in result.events if e.kind == 'funding_accepted'), 'none')
    return dict(chosen=chosen, funded=int(venture.funded_at is not None), outcome=venture.status,
                milestone=int(venture.technical_at is not None),
                commercial=int(venture.commercial_at is not None),
                delivered_units=sum(row.delivered_units for row in result.services),
                creditor_loss_ticks=sum(loss for e in result.exits for _, loss in e.payout.creditor_loss),
                founder_net_ticks=dict(result.closing_cash)['founder'] - balances['founder'],
                remaining_claims_ticks=sum(c.face_ticks for c in venture.open_claims))
