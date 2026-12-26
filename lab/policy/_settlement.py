"""Shape policy cash requests for E03's single clearing operation."""
from collections import Counter
from dataclasses import dataclass

from lab.bank import Payment, require
from lab.state import Amount


@dataclass(frozen=True, slots=True)
class CashOrder:
    reference: str
    source: str
    destination: str
    ticks: int


@dataclass(frozen=True, slots=True)
class CashFlow:
    reference: str
    source: str
    destination: str
    requested_ticks: int
    paid_ticks: int
    reason: str

    @property
    def unpaid_ticks(self):
        return self.requested_ticks - self.paid_ticks


def amount_ticks(ledger, amount, *, positive=False):
    require(type(amount) is Amount and amount.unit == ledger.unit
            and amount.ticks >= int(positive), 'invalid policy amount or currency')
    return amount.ticks


def available(account, when):
    if account.availability is not None and account.availability > when:
        return 0
    return account.balance.ticks - account.restricted_ticks


def reserves(ledger):
    return {account.holder: account for account in ledger.accounts if account.instrument == 'reserve'}


def funded_orders(ledger, event, orders, target):
    """Allocate bids to gross wallet and bank reserve capacity before E03 clears."""
    reserve_accounts = reserves(ledger)
    used = Counter()
    funded = []
    reasons = {}
    remaining = target
    for order in orders:
        source = ledger.account(order.source)
        keys = [source]
        if source.instrument == 'deposit':
            keys.append(reserve_accounts[source.issuer_or_outside])
        budget = min(available(account, event.when) - used[account.account_id] for account in keys)
        paid = min(order.ticks, remaining, budget)
        if paid:
            funded.append(CashOrder(order.reference, order.source, order.destination, paid))
            for account in keys:
                used[account.account_id] += paid
        if paid < order.ticks:
            reasons[order.reference] = 'capacity_filled' if remaining <= budget else 'unfunded_bid'
        remaining -= paid
    return funded, reasons


def clear(ledger, event, orders):
    """The caller supplies authenticated intents in its declared order."""
    by_payment = {
        f'{event.event_id}:{priority}': order for priority, order in enumerate(orders)
    }
    payments = tuple(
        Payment(payment_id, ledger.account(order.source).holder, order.source,
                order.destination, Amount(order.ticks, ledger.unit), priority)
        for priority, (payment_id, order) in enumerate(by_payment.items())
        if order.ticks > 0
    )
    entry = ledger.clear_wave(event, payments)
    settled = {row.payment.payment_id: row for row in entry.settlements}
    return tuple(
        CashFlow(order.reference, order.source, order.destination, order.ticks,
                 settled[key].paid_ticks if key in settled else 0,
                 settled[key].reason if key in settled else 'zero_amount')
        for key, order in by_payment.items()
    )
