"""Reserve remuneration, secured standing facilities and issuer remittances."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.bank import BankLedger, CreditLine, require
from lab.contracts import quarterly_coupon
from lab.ledger import BASE, BalanceSheet
from lab.policy._settlement import CashFlow, CashOrder, amount_ticks, clear, reserves
from lab.policy.fiscal import FiscalBook, FiscalEntry, FiscalPosition
from lab.policy.rates import RateDecision, RateRule, Release, rate
from lab.state import Amount, Event, Period


@dataclass(frozen=True, slots=True)
class Advance:
    claim_id: str
    maturity: Period
    annual_coupon: Fraction
    borrower: int | None = None
    principal_ticks: int = 0
    last_accrual: Period | None = None
    coupon_arrears_ticks: int = 0
    remainder: Fraction = Fraction(0)
    allowance_ticks: int = 0
    closed: bool = False


@dataclass(frozen=True, slots=True)
class IssuerEntry:
    event: Event
    category: str
    stock_change: int = 0
    claim_id: str | None = None
    principal_ticks: int = 0
    coupon_ticks: int = 0
    reserve_expense_ticks: int = 0
    loss_ticks: int = 0
    flows: tuple[CashFlow, ...] = ()
    rounding: Fraction = Fraction(0)
    decision: RateDecision | None = None


@dataclass(frozen=True, slots=True)
class IssuerPosition:
    balances: BalanceSheet
    advance_principal_ticks: int
    coupon_income_ticks: int
    reserve_expense_ticks: int
    reserve_arrears_ticks: int
    losses_ticks: int
    remittances_ticks: int

    @property
    def adjusted_equity_ticks(self):
        return self.balances.equity - self.losses_ticks - self.reserve_arrears_ticks

    @property
    def retained_income_ticks(self):
        return (self.coupon_income_ticks - self.reserve_expense_ticks
                - self.losses_ticks - self.remittances_ticks)


@dataclass(frozen=True, slots=True)
class PublicPosition:
    treasury: FiscalPosition
    issuer: IssuerPosition
    internal_cash_eliminated_ticks: int
    consolidated_assets_ticks: int
    consolidated_liabilities_ticks: int

    @property
    def consolidated_net_ticks(self):
        return self.consolidated_assets_ticks - self.consolidated_liabilities_ticks


class IssuerBook:
    """E03 alone can create or retire base. Reserve payouts use existing cash."""

    def __init__(self, ledger: BankLedger, *, issuer: int, remittance_source: str,
                 reserve_funding: dict[str, str], initial_rate=Fraction(3, 100)):
        require(type(issuer) is int and issuer > 0, 'invalid issuer identity')
        base_issuers = {a.issuer_or_outside for a in ledger.accounts if a.instrument in BASE}
        require(not base_issuers or base_issuers <= {None, issuer}, 'policy issuer differs from E03 base issuer')
        self.ledger = ledger
        self.issuer = issuer
        self.remittance_source = remittance_source
        self._funding(remittance_source)
        self._reserve_funding = dict(reserve_funding)
        for destination, source in self._reserve_funding.items():
            reserve = ledger.account(destination)
            funding = self._funding(source)
            require(reserve.instrument == 'reserve' and reserve.holder != issuer
                    and funding.issuer_or_outside != reserve.holder, 'invalid reserve payment route')
        self._rate = rate(initial_rate, lower=0)
        self._decision = None
        self._reserve_basis = {}
        self._reserve_due = Counter()
        self._reserve_remainders = Counter()
        self._reserve_accrued = None
        self._opening_equity = ledger.balance_sheet(issuer).equity
        self._advances = {}
        self._journal = []

    def _funding(self, account_id):
        account = self.ledger.account(account_id)
        require(account.holder == self.issuer and account.instrument in {'cash', 'deposit'},
                'issuer funding must be an issuer-owned cash or deposit account')
        return account

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def advances(self):
        return tuple(self._advances[key] for key in sorted(self._advances))

    @property
    def decision(self):
        return self._decision

    @property
    def reserve_remainders(self):
        return tuple(sorted(self._reserve_remainders.items()))

    def open_quarter(self, event: Event, rule: RateRule, releases: tuple[Release, ...]):
        if self._decision is not None:
            previous = self._decision.when.period
            require(self._reserve_accrued == previous and event.when.period.quarter == previous.quarter + 1,
                    'advance by one quarter after accruing reserve interest')
        decision = rule.decide(event.when, self._rate, releases)
        basis = {account: self.ledger.account(account).balance.ticks for account in self._reserve_funding}
        self.ledger.clear_wave(event, ())
        self._decision = decision
        self._rate = decision.annual_rate
        self._reserve_basis = basis
        self._journal.append(IssuerEntry(event, 'rate', decision=decision))
        return decision

    def pay_reserve_interest(self, event: Event):
        require(self._decision is not None and self._decision.when.period == event.when.period,
                'reserve interest requires the current quarter policy')
        due = self._reserve_due.copy()
        fractions = self._reserve_remainders.copy()
        expense = 0
        if self._reserve_accrued != event.when.period:
            coupon = quarterly_coupon(self._rate)
            for account, opening_balance in self._reserve_basis.items():
                exact = opening_balance * coupon + fractions[account]
                whole = int(exact)
                fractions[account] = exact - whole
                due[account] += whole
                expense += whole
        flows = clear(self.ledger, event, tuple(
            CashOrder(account, self._reserve_funding[account], account, due[account])
            for account in sorted(self._reserve_basis)
        ))
        for flow in flows:
            due[flow.reference] -= flow.paid_ticks
        self._reserve_due = due
        self._reserve_remainders = fractions
        self._reserve_accrued = event.when.period
        row = IssuerEntry(event, 'reserve_interest', reserve_expense_ticks=expense, flows=flows)
        self._journal.append(row)
        return row

    def open_advance(self, event: Event, line: CreditLine, maturity: Period, *, spread: Fraction):
        require(event.actor_id == self.issuer, 'issuer must authorize the facility')
        require(self._decision is not None and self._decision.when.period == event.when.period,
                'advance requires a current policy rate')
        require(type(maturity) is Period and maturity > event.when.period, 'advance maturity must follow opening')
        coupon = self._rate + rate(spread, lower=0)
        entry = self.ledger.open_line(event, line)
        self._advances[line.claim_id] = Advance(line.claim_id, maturity, coupon)
        self._journal.append(IssuerEntry(event, 'facility_open', claim_id=line.claim_id))
        return entry

    def draw_advance(self, event: Event, claim_id: str, amount: Amount):
        advance = self._advance(claim_id)
        require(advance.borrower is None and event.when.period < advance.maturity,
                'facility can be drawn once before maturity')
        ticks = amount_ticks(self.ledger, amount, positive=True)
        entry = self.ledger.draw_line(event, claim_id, amount)
        self._advances[claim_id] = replace(advance, borrower=event.actor_id, principal_ticks=ticks,
                                          last_accrual=event.when.period)
        self._journal.append(IssuerEntry(event, 'advance_draw', entry.stock_change, claim_id, ticks))
        return entry

    def _advance(self, claim_id):
        require(claim_id in self._advances and not self._advances[claim_id].closed, 'unknown open advance')
        return self._advances[claim_id]

    def service_advance(self, event: Event, claim_id: str, principal: Amount | None = None):
        advance = self._advance(claim_id)
        require(event.when > self.ledger.as_of, 'event must advance the ledger stamp')
        require(advance.principal_ticks > 0 and event.actor_id == advance.borrower,
                'advance service requires the funded borrower')
        requested = amount_ticks(self.ledger, principal) if principal is not None else 0
        require(requested <= advance.principal_ticks, 'repayment exceeds advance balance')
        if event.when.period >= advance.maturity:
            requested = advance.principal_ticks
        through = min(event.when.period, advance.maturity)
        elapsed = through.quarter - advance.last_accrual.quarter
        exact = advance.remainder + advance.principal_ticks * quarterly_coupon(advance.annual_coupon) * elapsed
        reserve = reserves(self.ledger)[advance.borrower]
        funds = self.ledger.spendable_ticks(reserve.account_id, event.when)
        # Settle the final fractional coupon only if the advance matures or can be retired now.
        final = through == advance.maturity or (
            requested == advance.principal_ticks
            and funds >= requested + advance.coupon_arrears_ticks + round(exact)
        )
        whole = round(exact) if final else int(exact)
        coupon_due = advance.coupon_arrears_ticks + whole
        paid_coupon = min(coupon_due, funds)
        paid_principal = min(requested, funds - paid_coupon)
        # Leave a live claim if liquidating it would require another rounded coupon tick.
        if not final and paid_principal == advance.principal_ticks:
            paid_principal -= 1
        if paid_coupon or paid_principal:
            entry = self.ledger.repay_line(event, claim_id, Amount(paid_principal, self.ledger.unit),
                                           interest=Amount(paid_coupon, self.ledger.unit))
        else:
            entry = self.ledger.clear_wave(replace(event, actor_id=0), ())
        closing = advance.principal_ticks - paid_principal
        allowance = min(advance.allowance_ticks, closing)
        self._advances[claim_id] = replace(
            advance, principal_ticks=closing, allowance_ticks=allowance,
            last_accrual=through, coupon_arrears_ticks=coupon_due - paid_coupon,
            remainder=Fraction(0) if final else exact - whole,
        )
        flows = (
            self._advance_flow(claim_id, reserve.account_id, 'coupon', coupon_due, paid_coupon),
            self._advance_flow(claim_id, reserve.account_id, 'principal', requested, paid_principal),
        )
        row = IssuerEntry(event, 'advance_service', entry.stock_change, claim_id, paid_principal,
                          coupon_ticks=paid_coupon, loss_ticks=allowance - advance.allowance_ticks,
                          flows=flows, rounding=whole - exact if final else Fraction(0))
        self._journal.append(row)
        return row

    @staticmethod
    def _advance_flow(claim_id, source, category, requested, paid):
        return CashFlow(f'{claim_id}:{category}', source, claim_id, requested, paid,
                        'settled' if paid == requested else 'insufficient_reserves')

    def set_advance_allowance(self, event: Event, claim_id: str, amount: Amount):
        """Mark an economic loss without discharging the E03 facility principal."""
        advance = self._advance(claim_id)
        ticks = amount_ticks(self.ledger, amount)
        require(event.actor_id == self.issuer and ticks <= advance.principal_ticks,
                'invalid issuer allowance authority or amount')
        self.ledger.clear_wave(replace(event, actor_id=0), ())
        self._advances[claim_id] = replace(advance, allowance_ticks=ticks)
        row = IssuerEntry(event, 'advance_allowance', claim_id=claim_id,
                          loss_ticks=ticks - advance.allowance_ticks)
        self._journal.append(row)
        return row

    def close_advance(self, event: Event, claim_id: str):
        advance = self._advance(claim_id)
        require(not advance.coupon_arrears_ticks and not advance.remainder, 'advance has unresolved coupon')
        entry = self.ledger.close_line(event, claim_id)
        self._advances[claim_id] = replace(advance, closed=True)
        self._journal.append(IssuerEntry(event, 'facility_close', claim_id=claim_id))
        return entry

    def remit(self, event: Event, fiscal: FiscalBook, amount: Amount):
        require(fiscal.ledger is self.ledger and fiscal.treasury != self.issuer,
                'treasury and issuer must be distinct actors on the same ledger')
        require(self._decision is not None and self._reserve_accrued == event.when.period,
                'remittance requires current reserve interest accrual')
        fiscal.reconcile()
        issuer = self.reconcile()
        requested = amount_ticks(self.ledger, amount)
        budget = 0 if issuer.reserve_arrears_ticks else max(0, issuer.retained_income_ticks)
        offered = min(requested, budget)
        actual, = clear(self.ledger, event, (CashOrder(
            event.event_id, self.remittance_source, fiscal.cash, offered
        ),))
        reason = actual.reason
        if actual.paid_ticks == offered and offered < requested:
            reason = 'unpaid_reserve_interest' if issuer.reserve_arrears_ticks else 'retained_income_limit'
        flow = replace(actual, requested_ticks=requested, reason=reason)
        self._journal.append(IssuerEntry(event, 'remittance', flows=(flow,)))
        fiscal._journal.append(FiscalEntry(event, 'remittance', (flow,)))
        return flow

    def reconcile(self):
        claims = self.ledger.reconcile()
        balances = self.ledger.balance_sheet(self.issuer)
        coupon = sum(row.coupon_ticks for row in self._journal)
        expense = sum(row.reserve_expense_ticks for row in self._journal)
        losses = sum(row.loss_ticks for row in self._journal)
        reserve_paid = sum(flow.paid_ticks for row in self._journal if row.category == 'reserve_interest'
                           for flow in row.flows)
        remittances = sum(flow.paid_ticks for row in self._journal if row.category == 'remittance'
                          for flow in row.flows)
        arrears = expense - reserve_paid
        require(arrears == sum(self._reserve_due.values()), 'reserve interest arrears do not reconcile')
        require(losses == sum(advance.allowance_ticks for advance in self.advances),
                'advance allowances do not reconcile')
        require(balances.equity == self._opening_equity + coupon - reserve_paid - remittances,
                'issuer equity does not reconcile to E03')
        require(all(claims[advance.claim_id] == advance.principal_ticks for advance in self.advances),
                'issuer advances do not reconcile to E03')
        principal = sum(advance.principal_ticks for advance in self.advances)
        return IssuerPosition(balances, principal, coupon, expense, arrears, losses, remittances)

    def public_position(self, fiscal: FiscalBook):
        """Combine the two books, eliminating treasury cash issued by this issuer."""
        require(fiscal.ledger is self.ledger and fiscal.treasury != self.issuer,
                'treasury and issuer must be distinct actors on the same ledger')
        treasury = fiscal.reconcile()
        issuer = self.reconcile()
        internal = (treasury.closing_cash_ticks
                    if self.ledger.account(fiscal.cash).issuer_or_outside == self.issuer else 0)
        assets = (issuer.balances.assets - issuer.losses_ticks + treasury.closing_cash_ticks
                  + treasury.tax_arrears_ticks - internal)
        other_arrears = treasury.public_arrears_ticks - treasury.principal_in_arrears_ticks
        liabilities = (issuer.balances.liabilities + issuer.reserve_arrears_ticks + treasury.bond_principal_ticks
                       + other_arrears - internal)
        return PublicPosition(treasury, issuer, internal, assets, liabilities)
