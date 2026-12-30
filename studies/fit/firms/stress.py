"""Synthetic propagation test with a thin supplier, concentrated sales and a leveraged bank."""
from dataclasses import replace
import json

from studies.fit.growing.model import Parameters, Shock, NOMINAL
from studies.fit.labour.supply import Labour
from studies.fit.network.model import Policy, Oil
from . import model, bank


def stress(arm, adverse, experiment=None):
    """Only the large customer's opening outlook changes across these paired paths."""
    p = Parameters(expectation_anchor=.02 if arm == "F" else -.02)
    # Almost every construction order comes from a single customer.
    policy = Policy((700, 1, 50, 50, 199), (1.,)*5,
                    ((0, 1, 0, 0, 0),) + ((0, 0, 1, 0, 0),)*4, .55)
    row, state = model.opening(p, policy)
    # Move excess supplier cash to the residual firm. Separately assume an
    # earlier bank distribution credited to the high-wealth household.
    cash = list(row.book.cash)
    buffer = 70 * state.sales[1] * row.quote // 100
    cash[4] += cash[1] - buffer
    cash[1] = buffer
    b = replace(row.book, cash=tuple(cash), high=row.book.high + 145 * NOMINAL // 1000)
    row = replace(row, book=b)
    state = replace(state, spread=bank.spread(b), confidence=(-1.2 if adverse else 0., 0., 0., 0., 0.))
    initial = state
    supply = Labour(1., 1., 0.)
    rows, states = [row], [state]
    for t in range(1, 4):
        inflation = row.price / model.PRICE * (1 + p.expectation_anchor) ** ((5-t)/4) - 1
        row, state = model._step(arm, p, Shock(), row, state, initial, supply, supply,
                                 policy, Oil(1., 1.), inflation, experiment)
        rows.append(row)
        states.append(state)
    return rows, states


def trace(arm, adverse, experiment=None):
    rows, states = stress(arm, adverse, experiment)
    return [dict(quarter=i, customer_cancellations=s.cancelled[0], customer_deferrals=s.deferred[0],
                 supplier_receipts=s.receipts[1], supplier_payroll=s.payroll[1],
                 supplier_cash=q.book.cash[1], supplier_debt=q.book.debt[1],
                 supplier_interest_due=q.funding.due[1] if i else None,
                 supplier_interest_paid=q.funding.paid[1] if i else None,
                 supplier_default=s.defaults[1], supplier_loss=s.losses[1],
                 equity=q.book.equity, spread=s.spread,
                 other_bank_shortfall=q.funding.bank_shortfall[4] if i else None)
            for i, (q, s) in enumerate(zip(rows, states, strict=True))]


if __name__ == "__main__":
    print(json.dumps({arm: dict(base=trace(arm, False), adverse=trace(arm, True),
                                deferred=trace(arm, True, "keep_waiting"))
                      for arm in ("F", "B", "K")}, indent=2, allow_nan=False))
