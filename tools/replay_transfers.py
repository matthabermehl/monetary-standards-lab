"""Reconstruct a 1,000-request synthetic cash ledger from the B03 fixture."""

from collections import Counter

from checks.test_B03 import MONEY, event, example
from lab.draws import CHANNELS, PARTITIONS, DrawAddress, draw_batch
from lab.ledger import LedgerError
from lab.state import Amount


def trace(reverse):
    book = example()
    ledger = {"direct": 40, "channel": 20, "cash-2": 0, "firm-cash": 0}
    actors = {"direct": 1, "channel": 1, "cash-2": 2, "firm-cash": 5}
    steps = range(1, 1001)
    # Borrow a deterministic test stream for varied payments, without any behavioural interpretation.
    addresses = [
        DrawAddress(PARTITIONS["development"], 17, 42, 0, i, CHANNELS["earnings"], 0) for i in steps
    ]
    if reverse:
        addresses.reverse()
    words = {a.period: raw for a, (raw, _) in zip(addresses, draw_batch(addresses), strict=True)}
    completed = 0
    names = tuple(ledger)
    for i in steps:
        word = words[i]
        src, dst = names[word % 4], names[(word % 4 + 1 + word // 4 % 3) % 4]
        qty = 1 + word // 12 % 19
        prior = (book.accounts, book.journal, book.as_of)
        try:
            book.transfer(event(i, "transfer", actors[src]), f"t{i}", src, dst, Amount(qty, MONEY))
        except LedgerError:
            assert ledger[src] < qty and prior == (book.accounts, book.journal, book.as_of)
        else:
            assert ledger[src] >= qty
            completed += 1
            ledger[src] -= qty
            ledger[dst] += qty
        assert (
            all(book.account(a).balance.ticks == v for a, v in ledger.items())
            and book.stock(MONEY) == 100
        )
    balance = Counter()
    for entry in book.journal:
        trial = Counter()
        for p in entry.postings:
            acc = book.account(p.account_id)
            trial[acc.holder] += p.debit_ticks - p.credit_ticks
            balance[p.account_id] += (p.debit_ticks - p.credit_ticks) * (
                -1 if acc.instrument in ("liability", "equity") else 1
            )
        assert not any(trial.values())
    assert all(balance[acc.account_id] == acc.balance.ticks for acc in book.accounts)
    return book.journal, completed


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    journal, completed = trace(False)
    assert (journal, completed) == trace(True), "draw order changed settlement"
    print(
        f"Synthetic requests with identical journals. {completed} settled, {1000 - completed} refused for insufficient funds."
    )
