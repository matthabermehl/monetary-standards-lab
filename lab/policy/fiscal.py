"""Treasury cash budget, funded bond issues and dated public claims."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.bank import BankLedger, require
from lab.contracts import quarterly_coupon
from lab.policy._settlement import CashFlow, CashOrder, amount_ticks, clear, funded_orders, reserves
from lab.policy.rates import FiscalRule, Release, rate
from lab.state import Amount, Event, Period, Unit


PRIORITY = ('interest', 'principal', 'benefit', 'purchases', 'rescue')


def valid_id(value):
    return type(value) is str and bool(value.strip())


@dataclass(frozen=True, slots=True)
class WageTax:
    wage_id: str
    source: str
    settled_wage: Amount


@dataclass(frozen=True, slots=True)
class PublicBill:
    bill_id: str
    category: str
    destination: str
    due: Period
    amount: Amount


@dataclass(frozen=True, slots=True)
class BondBid:
    bid_id: str
    buyer: int
    source: str
    amount: Amount
    annual_coupon: Fraction


@dataclass(frozen=True, slots=True)
class Bond:
    bond_id: str
    holder: int
    destination: str
    face_ticks: int
    principal_ticks: int
    annual_coupon: Fraction
    maturity: Period
    next_coupon: int
    coupon_remainder: Fraction = Fraction(0)


@dataclass(frozen=True, slots=True)
class FiscalEntry:
    event: Event
    category: str
    flows: tuple[CashFlow, ...]
    assessments: tuple[PublicBill, ...] = ()
    rounding: tuple[tuple[str, Fraction], ...] = ()


@dataclass(frozen=True, slots=True)
class Auction:
    target: Amount
    allocations: tuple[CashFlow, ...]
    bonds: tuple[Bond, ...]

    @property
    def unfunded_ticks(self):
        return self.target.ticks - sum(bond.face_ticks for bond in self.bonds)


@dataclass(frozen=True, slots=True)
class FiscalPosition:
    unit: Unit
    opening_cash_ticks: int
    closing_cash_ticks: int
    receipts: tuple[tuple[str, int], ...]
    expenditures: tuple[tuple[str, int], ...]
    bond_principal_ticks: int
    public_arrears_ticks: int
    tax_arrears_ticks: int
    principal_in_arrears_ticks: int


class FiscalBook:
    """Two-sided policy claim register. E03 remains the owner of all cash."""

    def __init__(self, ledger: BankLedger, *, treasury: int, cash: str, priority=PRIORITY):
        account = ledger.account(cash)
        require(type(treasury) is int and treasury == account.holder and account.instrument == 'cash'
                and account.issuer_or_outside != treasury, 'invalid treasury cash or identity')
        require(len(priority) == len(PRIORITY) and set(priority) == set(PRIORITY),
                'invalid fiscal shortfall priority')
        self.ledger = ledger
        self.treasury = treasury
        self.cash = cash
        self._issuer = account.issuer_or_outside
        self.priority = tuple(priority)
        self._opening = account.balance.ticks
        self._opening_journal_length = len(ledger.journal)
        self._journal = []
        self._bonds = {}
        self._bill_ids = set()
        self._public_bills = {}
        self._tax_ids = set()
        self._tax_due = {}
        self._tax_remainders = {}

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def bonds(self):
        return tuple(self._bonds[key] for key in sorted(self._bonds))

    @property
    def bills(self):
        return tuple(self._public_bills[key] for key in sorted(self._public_bills))

    @property
    def tax_remainders(self):
        return tuple(sorted(self._tax_remainders.items()))

    def _wallet(self, account_id):
        account = self.ledger.account(account_id)
        require(account.holder not in {self.treasury, self._issuer}
                and account.instrument in {'cash', 'deposit', 'reserve'},
                'invalid fiscal counterparty wallet')
        return account

    def collect_taxes(self, event: Event, wages: tuple[WageTax, ...], rule: FiscalRule,
                      releases: tuple[Release, ...] = ()):
        """Assess settled wages once, then collect from the named payer in wage-ID order."""
        tax_rate = rule.tax_rate(event.when, releases) if wages else Fraction(0)
        due = self._tax_due.copy()
        remainders = self._tax_remainders.copy()
        assessed = set()
        require(all(valid_id(wage.wage_id) for wage in wages), 'invalid taxable wage identity')
        for wage in sorted(wages, key=lambda wage: wage.wage_id):
            require(wage.wage_id not in self._tax_ids
                    and wage.wage_id not in assessed, 'duplicate or missing taxable wage')
            account = self._wallet(wage.source)
            exact = amount_ticks(self.ledger, wage.settled_wage) * tax_rate + remainders.get(account.holder, 0)
            ticks = int(exact)
            remainders[account.holder] = exact - ticks
            assessed.add(wage.wage_id)
            if ticks:
                due[wage.wage_id] = CashOrder(wage.wage_id, wage.source, self.cash, ticks)
        flows = clear(self.ledger, event, tuple(due[key] for key in sorted(due)))
        self._tax_due = {
            flow.reference: CashOrder(flow.reference, flow.source, flow.destination, flow.unpaid_ticks)
            for flow in flows if flow.unpaid_ticks
        }
        self._tax_ids.update(assessed)
        self._tax_remainders = remainders
        row = FiscalEntry(event, 'tax', flows)
        self._journal.append(row)
        return row

    def receive_transfer(self, event: Event, source: str, amount: Amount):
        """Collect a dated lawful transfer from the named funding source."""
        self._wallet(source)
        flows = clear(self.ledger, event, (CashOrder(event.event_id, source, self.cash,
                                                    amount_ticks(self.ledger, amount)),))
        row = FiscalEntry(event, 'lawful_transfer', flows)
        self._journal.append(row)
        return row

    def auction(self, event: Event, target: Amount, maturity: Period,
                bids: tuple[BondBid, ...], *, max_coupon: Fraction):
        """Sell at par to the lowest eligible coupon first, then by stable bid ID."""
        require(type(maturity) is Period and maturity > event.when.period, 'bond must mature after issue')
        target_ticks = amount_ticks(self.ledger, target)
        rate(max_coupon, lower=0)
        by_id = {}
        eligible = []
        rejected = {}
        banks = reserves(self.ledger)
        for bid in bids:
            require(valid_id(bid.bid_id) and bid.bid_id not in by_id, 'duplicate or invalid bid')
            require(type(bid.buyer) is int and self._wallet(bid.source).holder == bid.buyer,
                    'bond bid source ownership mismatch')
            require(bid.buyer not in banks, 'bond policy requires a nonbank investor')
            ticks = amount_ticks(self.ledger, bid.amount, positive=True)
            by_id[bid.bid_id] = bid
            if rate(bid.annual_coupon, lower=0) <= max_coupon:
                eligible.append(CashOrder(bid.bid_id, bid.source, self.cash, ticks))
            else:
                rejected[bid.bid_id] = 'coupon_above_limit'
        eligible.sort(key=lambda order: (by_id[order.reference].annual_coupon, order.reference))
        orders, limits = funded_orders(self.ledger, event, eligible, target_ticks)
        settled = {flow.reference: flow for flow in clear(self.ledger, event, orders)}
        flows = []
        bonds = []
        for bid_id, bid in sorted(by_id.items()):
            actual = settled.get(bid_id)
            paid = actual.paid_ticks if actual is not None else 0
            reason = actual.reason if actual is not None and actual.unpaid_ticks else (
                rejected.get(bid_id) or limits.get(bid_id) or 'settled'
            )
            flows.append(CashFlow(bid_id, bid.source, self.cash, bid.amount.ticks, paid, reason))
            if paid:
                # Length prefix keeps (event_id, bid_id) injective even with colons.
                key = f'{len(event.event_id)}:{event.event_id}:{bid_id}'
                bond = Bond(key, bid.buyer, bid.source, paid, paid, bid.annual_coupon,
                            maturity, event.when.period.quarter + 1)
                bonds.append(bond)
                self._bonds[key] = bond
        self._journal.append(FiscalEntry(event, 'bond_proceeds', tuple(flows)))
        return Auction(target, tuple(flows), tuple(bonds))

    def service(self, event: Event, bills: tuple[PublicBill, ...] = ()):
        """Declare new bills, accrue bond obligations and settle due public claims."""
        pending = self._public_bills.copy()
        issued = {}
        for bill in bills:
            require(valid_id(bill.bill_id) and not bill.bill_id.startswith('@') and bill.bill_id not in issued
                    and bill.bill_id not in self._bill_ids, 'duplicate or reserved bill identity')
            require(bill.category in {'benefit', 'purchases', 'rescue'} and type(bill.due) is Period,
                    'invalid public bill')
            self._wallet(bill.destination)
            amount_ticks(self.ledger, bill.amount, positive=True)
            issued[bill.bill_id] = bill
        updated_bonds, rounding = self._accrue_bonds(event.when.period, issued)
        pending.update(issued)
        due = sorted(
            (bill for bill in pending.values() if bill.due <= event.when.period),
            key=lambda bill: (self.priority.index(bill.category), bill.due, bill.bill_id),
        )
        flows = clear(self.ledger, event, tuple(
            CashOrder(bill.bill_id, self.cash, bill.destination, bill.amount.ticks) for bill in due
        ))
        for flow, bill in zip(flows, due, strict=True):
            if bill.category == 'principal':
                bond_id = bill.bill_id.removeprefix('@principal:')
                bond = updated_bonds[bond_id]
                updated_bonds[bond_id] = replace(bond, principal_ticks=bond.principal_ticks - flow.paid_ticks)
            if flow.unpaid_ticks:
                pending[bill.bill_id] = replace(bill, amount=Amount(flow.unpaid_ticks, self.ledger.unit))
            else:
                del pending[bill.bill_id]
        self._bonds = updated_bonds
        self._public_bills = pending
        self._bill_ids.update(issued)
        row = FiscalEntry(event, 'service', flows, tuple(issued[key] for key in sorted(issued)), tuple(rounding))
        self._journal.append(row)
        return row

    def _accrue_bonds(self, now, issued):
        bonds = self._bonds.copy()
        rounding = []
        for bond in self.bonds:
            due_through = min(now, bond.maturity).quarter
            if bond.next_coupon > due_through:
                continue
            remainder = bond.coupon_remainder
            quarterly = quarterly_coupon(bond.annual_coupon)
            for quarter in range(bond.next_coupon, due_through + 1):
                exact = bond.face_ticks * quarterly + remainder
                final = quarter == bond.maturity.quarter
                coupon = round(exact) if final else int(exact)
                remainder = exact - coupon
                if coupon:
                    key = f'@interest:{quarter}:{bond.bond_id}'
                    issued[key] = PublicBill(key, 'interest', bond.destination, Period(quarter),
                                             Amount(coupon, self.ledger.unit))
                if final:
                    key = f'@principal:{bond.bond_id}'
                    issued[key] = PublicBill(key, 'principal', bond.destination, Period(quarter),
                                             Amount(bond.principal_ticks, self.ledger.unit))
                    rounding.append((bond.bond_id, -remainder))
                    remainder = Fraction(0)
            bonds[bond.bond_id] = replace(bond, next_coupon=due_through + 1, coupon_remainder=remainder)
        return bonds, rounding

    def reconcile(self):
        """Rebuild treasury cash and bond and public claim positions from the journal."""
        self.ledger.reconcile()
        receipts = Counter()
        spending = Counter()
        obligations = {}
        expected = {}
        for row in self._journal:
            signed = -1 if row.category == 'service' else 1
            movement = signed * sum(flow.paid_ticks for flow in row.flows)
            if movement:
                expected[row.event.event_id] = movement
            for bill in row.assessments:
                obligations[bill.bill_id] = [bill.category, bill.amount.ticks, bill.due]
            for flow in row.flows:
                if row.category == 'service':
                    obligation = obligations[flow.reference]
                    obligation[1] -= flow.paid_ticks
                    spending[obligation[0]] += flow.paid_ticks
                else:
                    receipts[row.category] += flow.paid_ticks
        actual = {
            row.event.event_id: posting.debit_ticks - posting.credit_ticks
            for row in self.ledger.journal[self._opening_journal_length:]
            for posting in row.postings if posting.account_id == self.cash
        }
        require(actual == expected, 'treasury cash postings do not reconcile to E03')
        cash = self._opening + sum(receipts.values()) - sum(spending.values())
        require(cash == self.ledger.account(self.cash).balance.ticks, 'treasury cash does not reconcile to E03')
        principal = receipts['bond_proceeds'] - spending['principal']
        require(principal == sum(bond.principal_ticks for bond in self.bonds), 'bond principal does not reconcile')
        pending = {key: ticks for key, (_, ticks, _) in obligations.items() if ticks}
        require(pending == {bill.bill_id: bill.amount.ticks for bill in self.bills},
                'public claims do not reconcile')
        aged = [(kind, ticks) for kind, ticks, due in obligations.values() if due <= self.ledger.as_of.period]
        arrears = sum(ticks for _, ticks in aged)
        principal_arrears = sum(ticks for kind, ticks in aged if kind == 'principal')
        return FiscalPosition(self.ledger.unit, self._opening, cash, tuple(sorted(receipts.items())),
                              tuple(sorted(spending.items())), principal, arrears,
                              sum(order.ticks for order in self._tax_due.values()), principal_arrears)
