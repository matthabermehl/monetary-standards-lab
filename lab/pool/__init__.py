"""Committed term funding in exact ticks, with dated cash movements."""
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.contracts import LoanState, LoanTerms, Payment, advance, originate
from lab.state import Period, Stamp, Unit


class PoolError(ValueError):
    """An invalid instruction or inconsistent fund/custody state."""


def require(condition, reason):
    if not condition:
        raise PoolError(reason)


def ticks(value, *, positive=False):
    require(type(value) is int and value >= int(positive), "expected integer settlement ticks")


@dataclass(frozen=True, slots=True)
class CashMove:
    source: str
    destination: str
    ticks: int


@dataclass(frozen=True, slots=True)
class Entry:
    when: Stamp
    kind: str
    subject: str
    moves: tuple[CashMove, ...]
    detail: str = ""
    terms: LoanTerms | None = None
    payment: Payment | None = None


@dataclass(frozen=True, slots=True)
class Decision:
    accepted: bool
    reason: str


@dataclass(frozen=True, slots=True)
class Obligation:
    obligation_id: str
    kind: str
    payee: str
    due: Period
    face: int
    unpaid: int


@dataclass(frozen=True, slots=True)
class Breach:
    obligation_id: str
    kind: str
    due: Period
    detected_at: Stamp
    shortfall: int


@dataclass(frozen=True, slots=True)
class Loan:
    borrower: str
    drawn_at: Period
    schedule: LoanState


@dataclass(frozen=True, slots=True)
class Sale:
    claim_id: str
    buyer: str
    proceeds: int


@dataclass(frozen=True, slots=True)
class ClaimExit:
    claim_id: str
    face: int
    proceeds: int
    buyer: str | None
    accrual_carry_ticks: Fraction

    @property
    def unrecovered(self):
        return self.face - self.proceeds


@dataclass(frozen=True, slots=True)
class Liquidation:
    when: Stamp
    claims: tuple[ClaimExit, ...]
    investor_cash: tuple[tuple[str, int], ...]
    unpaid_costs: int

    @property
    def payout(self):
        return dict(self.investor_cash)


@dataclass(frozen=True, slots=True)
class _FundState:
    cash: dict[str, int]
    units: dict[str, int]
    obligations: dict[str, Obligation]
    loans: dict[str, Loan]
    terms: dict[str, LoanTerms]
    ids: frozenset[str] = frozenset()
    journal: tuple[Entry, ...] = ()
    breaches: tuple[Breach, ...] = ()
    reserve: int = 0
    collected: int = 0
    costs: int = 0
    distributed: int = 0
    closed_through: int = -1
    liquidation: Liquidation | None = None


def opening_cash(unit, clearing_account, balances):
    require(unit.dimension == "currency", "cash requires a currency unit")
    for account, balance in balances.items():
        require(isinstance(account, str) and account.strip(), "cash account needs an ID")
        ticks(balance)
    require(clearing_account in balances and balances[clearing_account] == 0,
            "clearing account must open at zero")
    return dict(balances)


def apply_cash(balances, moves):
    after = balances.copy()
    for move in moves:
        ticks(move.ticks, positive=True)
        require(move.source != move.destination, "cash movement requires different accounts")
        require(move.source in after and move.destination in after, "unknown cash account")
        require(after[move.source] >= move.ticks, f"insufficient cash: {move.source}")
        after[move.source] -= move.ticks
        after[move.destination] += move.ticks
    require(sum(after.values()) == sum(balances.values()), "cash stock changed")
    return after


def prorate(total, weights):
    """Allocate every tick by largest remainder, then by immutable account ID."""
    if not total:
        return {}
    denominator = sum(weights.values())
    require(denominator > 0, "no subscriptions can receive a payout")
    parts = {account: divmod(total * units, denominator) for account, units in weights.items()}
    shares = {account: whole for account, (whole, _) in parts.items()}
    leftover = total - sum(shares.values())
    order = sorted(shares, key=lambda account: (-parts[account][1], account))
    for account in order[:leftover]:
        shares[account] += 1
    return {account: amount for account, amount in sorted(shares.items()) if amount}


class TermFund:
    """Own the cash and commitments of one serial reference fund."""

    def __init__(self, unit: Unit, account: str, opening: dict[str, int], *,
                 cost_reserve: int, horizon: int = 60):
        ticks(cost_reserve)
        require(type(horizon) is int and 0 < horizon < 2**32, "invalid liquidation horizon")
        self.unit = unit
        self.account = account
        self.horizon = horizon
        self._opening = opening_cash(unit, account, opening)
        self._state = _FundState(dict(self._opening), {}, {}, {}, {}, reserve=cost_reserve)

    @property
    def opening(self):
        return dict(self._opening)

    @property
    def cash(self):
        return dict(self._state.cash)

    @property
    def units(self):
        return dict(self._state.units)

    @property
    def obligations(self):
        return tuple(self._state.obligations.values())

    @property
    def loans(self):
        return dict(self._state.loans)

    @property
    def journal(self):
        return self._state.journal

    @property
    def breaches(self):
        return self._state.breaches

    @property
    def terminal(self):
        return self._state.liquidation

    @property
    def cost_reserve(self):
        return self._state.reserve

    @property
    def unencumbered_cash(self):
        current = self.journal[-1].when.period if self.journal else Period(0)
        return self._available(current)

    def _available(self, period):
        state = self._state
        invoices = sum(row.unpaid for row in self.obligations if row.kind == "invoice")
        return max(0, state.cash[self.account] - self._earmarked(period) - max(state.reserve, invoices))

    def subscribe(self, when: Stamp, subscription_id: str, investor: str, amount: int,
                  offered_value: Fraction, alternative_value: Fraction):
        self._check(when, subscription_id, new=True)
        self._opening_quarter(when)
        self._counterparty(investor)
        ticks(amount, positive=True)
        require(type(offered_value) in {int, Fraction} and type(alternative_value) in {int, Fraction},
                "investor values must be exact")
        if offered_value <= alternative_value:
            decision = Decision(False, "alternative_preferred")
        elif self._state.terms:
            decision = Decision(False, "subscription_window_closed")
        elif min(self._state.cash[investor], self._opening[investor] - self._state.units.get(investor, 0)) < amount:
            decision = Decision(False, "insufficient_investor_cash")
        else:
            decision = Decision(True, "subscribed")
        moves = ()
        units = self._state.units.copy()
        if decision.accepted:
            moves = (CashMove(investor, self.account, amount),)
            units[investor] = units.get(investor, 0) + amount
        self._post(when, "subscription", subscription_id, moves, decision.reason, new=True, units=units)
        return decision

    def commit_draw(self, when: Stamp, claim_id: str, borrower: str, terms: LoanTerms, *, due: Period):
        self._check(when, claim_id, new=True)
        self._opening_quarter(when)
        self._deadline(when, due)
        self._counterparty(borrower)
        if not self.units:
            decision = Decision(False, "no_subscriptions")
        elif terms.principal_ticks > self._available(when.period):
            decision = Decision(False, "insufficient_unencumbered_cash")
        else:
            decision = Decision(True, "committed")
        obligations, accepted = self._state.obligations.copy(), self._state.terms.copy()
        if decision.accepted:
            face = terms.principal_ticks
            obligations[claim_id] = Obligation(claim_id, "draw", borrower, due, face, face)
            accepted[claim_id] = terms
        self._post(when, "draw_decision", claim_id, (), decision.reason, new=True,
                   obligations=obligations, terms=accepted,
                   decision_terms=terms if decision.accepted else None)
        return decision

    def draw(self, when: Stamp, claim_id: str):
        self._check(when, claim_id)
        obligation = self._unpaid(claim_id, "draw")
        require(when.period <= obligation.due, "draw missed its deadline")
        schedule = originate(self._state.terms[claim_id])
        loans = {**self._state.loans, claim_id: Loan(obligation.payee, when.period, schedule)}
        updated = replace(obligation, unpaid=0)
        moves = (CashMove(self.account, obligation.payee, obligation.face),)
        self._post(when, "draw", claim_id, moves, loans=loans, obligations=self._replace_due(updated))

    def service(self, when: Stamp, claim_id: str, *, earnings: int, protected: int) -> Payment:
        self._check(when, claim_id)
        ticks(protected)
        require(claim_id in self._state.loans, "unknown funded loan")
        loan = self._state.loans[claim_id]
        age = when.period.quarter - loan.drawn_at.quarter
        available = max(0, self._state.cash[loan.borrower] - protected)
        payment = advance(loan.schedule, age, earnings, available)
        moves = (CashMove(loan.borrower, self.account, payment.payment_ticks),) if payment.payment_ticks else ()
        loans = {**self._state.loans, claim_id: replace(loan, schedule=payment.state)}
        self._post(when, "collection", claim_id, moves, loans=loans,
                   collected=self._state.collected + payment.payment_ticks, payment=payment)
        return payment

    def invoice(self, when: Stamp, invoice_id: str, provider: str, amount: int, *, due: Period):
        self._check(when, invoice_id, new=True)
        self._deadline(when, due)
        self._counterparty(provider)
        ticks(amount, positive=True)
        return self._pay_cost(when, Obligation(invoice_id, "invoice", provider, due, amount, amount), new=True)

    def pay_invoice(self, when: Stamp, invoice_id: str):
        self._check(when, invoice_id)
        return self._pay_cost(when, self._unpaid(invoice_id, "invoice"))

    def _pay_cost(self, when, invoice, *, new=False):
        available = self._state.cash[self.account] - self._earmarked(when.period)
        paid = min(invoice.unpaid, max(0, available))
        due = replace(invoice, unpaid=invoice.unpaid - paid)
        moves = (CashMove(self.account, due.payee, paid),) if paid else ()
        self._post(when, "invoice", due.obligation_id, moves, new=new, obligations=self._replace_due(due),
                   reserve=max(0, self.cost_reserve - paid), costs=self._state.costs + paid)
        return due

    def distribute(self, when: Stamp, payout_id: str, target: int):
        self._check(when, payout_id, new=True)
        ticks(target)
        available = min(self._available(when.period), self._net_collections())
        actual = min(target, available)
        shares = prorate(actual, self._state.units)
        self._post(when, "pass_through", payout_id, self._payout_moves(shares), new=True,
                   distributed=self._state.distributed + actual)
        return shares

    def declare_payout(self, when: Stamp, payout_id: str, amount: int, *, due: Period):
        self._check(when, payout_id, new=True)
        self._deadline(when, due)
        ticks(amount, positive=True)
        require(amount <= min(self._available(when.period), self._net_collections()),
                "unfunded payout declaration")
        row = Obligation(payout_id, "declared_payout", "subscribers", due, amount, amount)
        self._post(when, "payout_declaration", payout_id, (), new=True, obligations=self._replace_due(row))
        return row

    def pay_declared(self, when: Stamp, payout_id: str):
        self._check(when, payout_id)
        row = self._unpaid(payout_id, "declared_payout")
        shares = prorate(row.unpaid, self._state.units)
        self._post(when, "declared_payout", payout_id, self._payout_moves(shares),
                   distributed=self._state.distributed + row.unpaid,
                   obligations=self._replace_due(replace(row, unpaid=0)))
        return shares

    def close_quarter(self, when: Stamp):
        self._check(when, "close")
        require(when.period.quarter < self.horizon, "terminal close requires liquidation")
        self._post(when, "close", "close", (), inclusive=True, closed_through=when.period.quarter)

    def liquidate(self, when: Stamp, sales: tuple[Sale, ...] = ()):
        self._check(when, "liquidation")
        require(when.period.quarter == self.horizon, "liquidation must occur at the horizon")
        state = self._state
        plans = {sale.claim_id: sale for sale in sales}
        require(len(plans) == len(sales), "duplicate terminal sale")
        moves, exits = [], []
        for claim_id, loan in sorted(state.loans.items()):
            schedule = loan.schedule
            require(schedule.closure is not None or schedule.quarter == self.horizon - loan.drawn_at.quarter,
                    "loan service must be current at liquidation")
            if schedule.balance_ticks == 0:
                continue
            sale = plans.pop(claim_id, None)
            if sale is not None:
                self._counterparty(sale.buyer)
                ticks(sale.proceeds, positive=True)
                require(sale.proceeds <= schedule.balance_ticks, "sale exceeds claim face")
                moves.append(CashMove(sale.buyer, self.account, sale.proceeds))
            exits.append(ClaimExit(claim_id, schedule.balance_ticks, sale.proceeds if sale else 0,
                                   sale.buyer if sale else None, schedule.accrual_carry_ticks))
        require(not plans, "sale references no outstanding claim")
        available = apply_cash(state.cash, moves)[self.account]
        obligations = state.obligations.copy()
        paid_costs = 0
        allocations = {}
        ordering = {"declared_payout": 0, "invoice": 1, "draw": 2}
        for row in sorted(self.obligations, key=lambda row: (ordering[row.kind], row.due, row.obligation_id)):
            if not row.unpaid or row.kind == "draw":
                continue
            paid = min(row.unpaid, available)
            if paid:
                if row.kind == "invoice":
                    moves.append(CashMove(self.account, row.payee, paid))
                    paid_costs += paid
                else:
                    shares = prorate(paid, state.units)
                    moves.extend(self._payout_moves(shares))
                    for investor, amount in shares.items():
                        allocations[investor] = allocations.get(investor, 0) + amount
                available -= paid
                obligations[row.obligation_id] = replace(row, unpaid=row.unpaid - paid)
        residual = prorate(available, state.units)
        moves.extend(self._payout_moves(residual))
        for investor, amount in residual.items():
            allocations[investor] = allocations.get(investor, 0) + amount
        unpaid_costs = sum(row.unpaid for row in obligations.values() if row.kind == "invoice")
        report = Liquidation(when, tuple(exits), tuple(sorted(allocations.items())), unpaid_costs)
        self._post(when, "liquidation", "liquidation", tuple(moves), inclusive=True, reserve=0, loans={},
                   obligations=obligations, liquidation=report, costs=state.costs + paid_costs,
                   distributed=state.distributed + sum(allocations.values()))
        return report

    def _check(self, when, key, *, new=False):
        state = self._state
        require(state.liquidation is None, "fund already liquidated")
        require(when.period.quarter <= self.horizon, "event after liquidation horizon")
        require(when.period.quarter > state.closed_through
                and (not state.journal or when > state.journal[-1].when), "event stamp is not advancing")
        require(isinstance(key, str) and key.strip(), "obligation or payment ID required")
        require(not new or key not in state.ids, "reused obligation or payment ID")

    @staticmethod
    def _opening_quarter(when):
        require(when.period.quarter == 0, "subscriptions and new commitments occur in quarter zero")

    def _deadline(self, when, due):
        require(when.period <= due <= Period(self.horizon), "invalid commitment deadline")

    def _counterparty(self, account):
        require(account in self._opening and account != self.account, "invalid counterparty account")

    def _earmarked(self, period):
        return self._hard_reserve(self.obligations, period, self._state.closed_through)

    @staticmethod
    def _hard_reserve(obligations, period, closed_through):
        return sum(row.unpaid for row in obligations
                   if row.kind == "declared_payout" or
                   (row.kind == "draw" and row.due >= period and row.due.quarter > closed_through))

    def _net_collections(self):
        state = self._state
        declared = sum(row.unpaid for row in self.obligations if row.kind == "declared_payout")
        return max(0, state.collected - state.costs - state.distributed - declared)

    def _unpaid(self, key, kind):
        row = self._state.obligations.get(key)
        require(row is not None and row.kind == kind and row.unpaid > 0, f"no unpaid {kind} obligation")
        return row

    def _replace_due(self, row):
        return {**self._state.obligations, row.obligation_id: row}

    def _payout_moves(self, shares):
        return tuple(CashMove(self.account, investor, amount) for investor, amount in shares.items())

    def _post(self, when, kind, key, moves, detail="", *, new=False, inclusive=False,
              decision_terms=None, payment=None, **changes):
        state = self._state
        cash = apply_cash(state.cash, moves)
        obligations = changes.get("obligations", state.obligations)
        if changes.get("liquidation") is None:
            closed_through = changes.get("closed_through", state.closed_through)
            require(cash[self.account] >= self._hard_reserve(obligations.values(), when.period, closed_through),
                    "binding draw or declared payout is not prefunded")
        breaches = list(state.breaches)
        known = {row.obligation_id for row in breaches}
        for rows, cutoff in ((state.obligations, when.period.quarter - 1),
                             (obligations, when.period.quarter if inclusive else -1)):
            for row in sorted(rows.values(), key=lambda row: (row.due, row.obligation_id)):
                if row.due.quarter <= cutoff and row.unpaid and row.obligation_id not in known:
                    breaches.append(Breach(row.obligation_id, row.kind, row.due, when, row.unpaid))
                    known.add(row.obligation_id)
        entry = Entry(when, kind, key, tuple(moves), detail, decision_terms, payment)
        self._state = replace(
            state, cash=cash, breaches=tuple(breaches), ids=state.ids | {key} if new else state.ids,
            journal=(*state.journal, entry), **changes,
        )
