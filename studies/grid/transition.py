"""Matched transition, exit, rationing and inheritance using the J03 accounts."""
from dataclasses import replace
from itertools import product

from checks.test_J03 import stress_case
from lab.adoption import Debt, replay


def cases():
    for exit_rule, iou, reserves, debt in product(
        ('vote', 'continue'), ('enabled', 'off'), ('thin', 'ample'), ('legacy', 'converted', 'indexed')
    ):
        yield dict(exit_rule=exit_rule, iou=iou, reserves=reserves, debt=debt)


def run(exit_rule, iou, reserves, debt):
    sample = stress_case()
    wallets = tuple(replace(w, legacy=18) if w.account == 'reserve' else w
                    for w in sample.wallets)
    experiment = replace(sample, wallets=wallets, policy=replace(sample.policy, exit_rule=exit_rule,
                                                        reserve_floor=14 if reserves == 'thin' else 0),
                         iou=sample.iou if iou == 'enabled' else None,
                         debts=(Debt('prior', 'owner', 'provider', debt, 1 if debt == 'indexed' else 2, 2, 3),))
    outcome = replay(experiment)
    people = [person for q in outcome.quarters for person in q.welfare]
    return dict(requested=sum(p.needed for p in people), delivered=sum(p.delivered for p in people),
                delivered_on_iou=sum(p.delivered_on_iou for p in people),
                entrant_delivery=sum(p.delivered for p in people if p.account == 'entrant'),
                unmet_redemptions=sum(q.reserve.eligible - q.reserve.filled for q in outcome.quarters),
                exit_quarter=outcome.exited_at if outcome.exited_at is not None else 'none',
                switch_cost=sum(q.exit.cost_paid for q in outcome.quarters),
                writeoff_baskets=float(sum(e.written_down_baskets for q in outcome.quarters for e in q.claim_events)),
                ending_top_share=float(outcome.quarters[-1].ownership.top_share))
