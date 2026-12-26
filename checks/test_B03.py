"""Synthetic integer-tick examples for the atomic ledger."""
from dataclasses import replace
import unittest

from lab.ledger import Claim, Issuance, Ledger, LedgerError
from lab.state import Account, Actor, Amount, Asset, Event, Period, Reservation, Stamp, Unit


MONEY = Unit("base", "currency", 1)
GOOD = Unit("equipment", "good", 1)


def stamp(sequence):
    return Stamp(Period(0), 0, sequence)


def event(sequence, kind, actor, reason="synthetic"):
    return Event(f"event-{sequence}", stamp(sequence), kind, actor, reason)


def chart(account_id, holder, instrument, issuer=None):
    return Account(account_id, holder, Amount(0, MONEY), issuer_or_outside=issuer,
                   instrument=instrument)


def example():
    return Ledger(
        actors=tuple(
            Actor(actor_id, kind, Period(0), region)
            for actor_id, kind, region in ((1, "household", "east"), (2, "household", "west"),
                                           (3, "bank", "east"), (4, "bank", "west"),
                                           (5, "firm", "west"), (6, "treasury", "east"))
        ),
        accounts=(
            chart("direct", 1, "cash"), chart("channel", 1, "channel"),
            chart("cash-2", 2, "cash"), chart("reserves-3", 3, "reserve"),
            chart("reserves-4", 4, "reserve"), chart("treasury", 6, "cash"),
            chart("firm-cash", 5, "cash"), chart("custody-1", 1, "custody", 4),
            chart("custody-liability-4", 4, "liability", 4), chart("backing-4", 4, "backing"),
            chart("fund-loan", 5, "loan", 1), chart("fund-debt", 1, "liability", 1),
            chart("deposit-1", 1, "deposit", 3), chart("deposits-3", 3, "liability", 3),
            chart("deposit-2", 2, "deposit", 4), chart("deposits-4", 4, "liability", 4),
            chart("bank-loan", 3, "loan", 1), chart("debt-1", 1, "liability", 1),
        ),
        claims=(
            Claim("deposit-1", "deposit-1", "deposits-3"),
            Claim("deposit-2", "deposit-2", "deposits-4"),
            Claim("equipment-loan", "bank-loan", "debt-1"),
            Claim("fund-loan", "fund-loan", "fund-debt"),
            Claim("custody-1", "custody-1", "custody-liability-4", "backing-4"),
        ),
        assets=(Asset("machine", 1, "east", Amount(1, GOOD)),
                Asset("shop-machine", 2, "west", Amount(1, GOOD))),
        opening={"direct": 40, "channel": 20, "reserves-3": 20, "reserves-4": 10, "treasury": 10},
        as_of=stamp(0),
    )


class LedgerTest(unittest.TestCase):
    def test_opening_transfer_origination_and_interbank_payment_reconcile(self):
        books = example()
        books.transfer(event(1, "transfer", 1), "move-to-channel", "direct", "channel", Amount(5, MONEY))
        books.originate(event(2, "loan", 3), "equipment-loan", "deposit-1", Amount(12, MONEY),
                        collateral="machine")
        books.transfer(event(3, "transfer", 1), "interbank", "deposit-1", "deposit-2", Amount(8, MONEY))
        self.assertEqual(books.stock(MONEY), 100)
        expected = {"direct": 35, "channel": 25, "reserves-3": 12, "reserves-4": 18,
                    "deposit-1": 4, "deposit-2": 8, "bank-loan": 12, "debt-1": 12}
        self.assertEqual({key: books.account(key).balance.ticks for key in expected}, expected)
        self.assertEqual(books.reconcile(), {"deposit-1": 4, "deposit-2": 8, "equipment-loan": 12,
                                             "fund-loan": 0, "custody-1": 0})
        self.assertEqual(tuple((row.assets, row.liabilities, row.equity)
                               for row in (books.balance_sheet(3, MONEY), books.balance_sheet(4, MONEY))),
                         ((24, 4, 20), (18, 8, 10)))

    def test_cancelled_delivery_releases_the_hold_without_moving_cash_fee_or_title(self):
        books = example()
        hold = Reservation("hold", "treasury", "purchase", Amount(9, MONEY), stamp(1), stamp(6))
        books.reserve(event(1, "reserve", 6), hold)
        self.assertEqual(books.account("treasury").restricted_ticks, 9)
        books.cancel(event(2, "cancel", 6, "delivery_failed"), "hold")
        self.assertEqual(books.account("treasury").restricted_ticks, 0)
        self.assertEqual(books.account("treasury").balance.ticks, 10)
        self.assertEqual(books.asset("machine").owner_id, 1)
        self.assertEqual(books.journal[-1].postings, ())
        self.assertEqual(books.journal[-1].event.reason, "delivery_failed")
        with self.assertRaisesRegex(LedgerError, "inactive reservation"):
            books.settle(event(3, "delivery", 6), "hold", "direct", asset_id="machine")

    def test_delivery_rejection_preserves_hold_then_title_and_fee_clear_together(self):
        books = example()
        hold = Reservation("hold", "treasury", "purchase", Amount(9, MONEY), stamp(1), stamp(6))
        books.reserve(event(1, "reserve", 6), hold)
        before = (books.accounts, books.reservations, books.journal, books.as_of)
        with self.assertRaisesRegex(LedgerError, "seller does not own title"):
            books.settle(event(2, "delivery", 6), "hold", "cash-2", asset_id="machine",
                         fee=("firm-cash", Amount(2, MONEY)))
        self.assertEqual((books.accounts, books.reservations, books.journal, books.as_of), before)
        self.assertEqual(books.asset("machine").owner_id, 1)
        entry = books.settle(event(2, "delivery", 6), "hold", "direct", asset_id="machine",
                             fee=("firm-cash", Amount(2, MONEY)))
        self.assertEqual((entry.title.seller, entry.title.buyer), (1, 6))
        self.assertEqual(books.asset("machine").owner_id, 6)
        self.assertEqual(books.account("direct").balance.ticks, 47)
        self.assertEqual(books.account("firm-cash").balance.ticks, 2)
        self.assertEqual(books.account("treasury").balance.ticks, 1)
        self.assertEqual(books.reservations, ())
        with self.assertRaisesRegex(LedgerError, "duplicate payment"):
            books.transfer(event(3, "transfer", 6), "purchase", "treasury", "direct", Amount(1, MONEY))
        self.assertEqual(books.stock(MONEY), 100)

    def test_cross_bank_liquidity_failure_keeps_both_deposits_and_both_reserves(self):
        books = example()
        books.originate(event(1, "loan", 3), "equipment-loan", "deposit-1", Amount(25, MONEY))
        books.reserve(event(2, "hold", 1), Reservation("large-hold", "deposit-1", "large-payment",
                                                      Amount(21, MONEY), stamp(2), stamp(7)))
        before = (books.accounts, books.journal, books.reservations)
        with self.assertRaisesRegex(LedgerError, "insufficient.*reserves-3"):
            books.settle(event(3, "delivery", 1), "large-hold", "deposit-2", asset_id="shop-machine",
                         fee=("firm-cash", Amount(2, MONEY)))
        self.assertEqual((books.accounts, books.journal, books.reservations), before)
        self.assertEqual(books.asset("shop-machine").owner_id, 2)
        books.cancel(event(3, "cancel", 1, "delivery_failed"), "large-hold")
        books.transfer(event(4, "transfer", 1), "interbank", "deposit-1", "deposit-2", Amount(20, MONEY))
        self.assertEqual(books.account("reserves-3").balance.ticks, 0)
        self.assertEqual(books.account("deposit-1").balance.ticks, 5)
        self.assertEqual(books.stock(MONEY), 100)

    def test_unique_collateral_and_funded_principal_preserve_both_parties_equity(self):
        books = example()
        books.transfer(event(1, "transfer", 6), "fund-pool", "treasury", "firm-cash", Amount(6, MONEY))
        books.originate(event(2, "loan", 3), "equipment-loan", "deposit-1", Amount(12, MONEY),
                        collateral="machine")
        before = (books.accounts, books.journal, books.lien("machine"))
        with self.assertRaisesRegex(LedgerError, "collateral already pledged"):
            books.originate(event(3, "loan", 5), "fund-loan", "direct", Amount(5, MONEY),
                            funding="firm-cash", collateral="machine")
        self.assertEqual((books.accounts, books.journal, books.lien("machine")), before)
        books.repay(event(3, "repayment", 1), "first-repayment", "equipment-loan", "deposit-1",
                    Amount(12, MONEY))
        self.assertIsNone(books.lien("machine"))
        books.originate(event(4, "loan", 5), "fund-loan", "direct", Amount(5, MONEY),
                        funding="firm-cash", collateral="machine")
        self.assertEqual(books.reconcile()["fund-loan"], 5)
        self.assertEqual(books.account("firm-cash").balance.ticks, 1)
        self.assertEqual(books.account("direct").balance.ticks, 45)
        self.assertEqual(books.account("deposit-1").balance.ticks, 0)
        self.assertEqual((books.balance_sheet(1, MONEY).equity, books.balance_sheet(5, MONEY).equity),
                         (60, 6))
        books.repay(event(5, "repayment", 1), "second-repayment", "fund-loan", "direct",
                    Amount(5, MONEY), destination="firm-cash")
        self.assertIsNone(books.lien("machine"))
        self.assertEqual((books.balance_sheet(1, MONEY).equity, books.balance_sheet(5, MONEY).equity),
                         (60, 6))
        self.assertEqual(books.stock(MONEY), 100)

    def test_custody_stays_backed_through_deposit_and_redemption(self):
        books = example()
        books.custody(event(1, "custody", 1), "store", "custody-1", "direct", Amount(7, MONEY))
        self.assertEqual(books.account("backing-4").balance.ticks, 7)
        self.assertEqual(books.reconcile()["custody-1"], 7)
        self.assertEqual(books.stock(MONEY), 100)
        before = (books.accounts, books.journal)
        with self.assertRaisesRegex(LedgerError, "cannot settle payment"):
            books.transfer(event(2, "transfer", 4), "backing-loan", "backing-4", "deposit-2", Amount(1, MONEY))
        with self.assertRaisesRegex(LedgerError, "insufficient"):
            books.custody(event(2, "custody", 1), "redeem-too-much", "custody-1", "direct",
                          Amount(8, MONEY), redeem=True)
        self.assertEqual((books.accounts, books.journal), before)
        books.custody(event(2, "custody", 1), "redeem", "custody-1", "direct",
                      Amount(7, MONEY), redeem=True)
        self.assertEqual(books.stock(MONEY), 100)
        self.assertEqual(books.account("direct").balance.ticks, 40)

    def test_base_creation_requires_authorized_schedule_and_deposit_creation_requires_funding(self):
        books = example()
        before = (books.accounts, books.journal)
        with self.assertRaisesRegex(LedgerError, "unknown issuance rule"):
            books.issue(event(1, "issue", 3), "arbitrary-issue")
        with self.assertRaisesRegex(LedgerError, "deposit creation requires own bank"):
            books.originate(event(1, "loan", 3), "equipment-loan", "direct", Amount(12, MONEY))
        with self.assertRaisesRegex(LedgerError, "own reserve-to-deposit"):
            books.transfer(event(1, "transfer", 3), "arbitrary-deposit", "reserves-3", "deposit-1",
                           Amount(100, MONEY))
        self.assertEqual((books.accounts, books.journal), before)
        books.transfer(event(1, "transfer", 1), "funded-deposit", "direct", "deposit-1", Amount(3, MONEY))
        self.assertEqual(books.reconcile()["deposit-1"], 3)
        self.assertEqual(books.account("reserves-3").balance.ticks, 23)

        fiat = Ledger(
            actors=(Actor(1, "household", Period(0), "east"), Actor(3, "issuer", Period(0), "east")),
            accounts=(chart("cash", 1, "cash", 3), chart("issued", 3, "liability", 3)),
            claims=(Claim("fiat-liability", "cash", "issued"),),
            issuance=(Issuance("approved", 3, "cash", Amount(7, MONEY), stamp(2)),),
            opening={"cash": 10},
            as_of=stamp(0),
        )
        with self.assertRaisesRegex(LedgerError, "outside approved"):
            fiat.issue(event(1, "issue", 3), "approved")
        with self.assertRaisesRegex(LedgerError, "outside approved"):
            fiat.issue(event(2, "issue", 1), "approved")
        fiat.issue(event(2, "issue", 3), "approved")
        with self.assertRaisesRegex(LedgerError, "already used"):
            fiat.issue(event(3, "issue", 3), "approved")
        self.assertEqual(fiat.stock(MONEY), 17)
        self.assertEqual(fiat.reconcile(), {"fiat-liability": 17})
        self.assertEqual(fiat.balance_sheet(3, MONEY).equity, -17)

    def test_gross_fees_reservations_and_sequence_cannot_use_unavailable_cash(self):
        books = example()
        books.reserve(event(1, "reserve", 1),
                      Reservation("hold", "direct", "purchase", Amount(36, MONEY), stamp(1), stamp(3)))
        before = (books.accounts, books.journal, books.reservations)
        with self.assertRaisesRegex(LedgerError, "insufficient available funds"):
            books.transfer(event(2, "transfer", 1), "debit-reserved", "direct", "channel",
                           Amount(3, MONEY), fee=("firm-cash", Amount(2, MONEY)))
        with self.assertRaisesRegex(LedgerError, "duplicate event"):
            books.transfer(event(1, "transfer", 1), "duplicate-event", "direct", "channel", Amount(1, MONEY))
        with self.assertRaisesRegex(LedgerError, "advance the ledger stamp"):
            books.transfer(Event("time-travel", stamp(0), "transfer", 1, "synthetic"),
                           "out-of-order", "direct", "channel", Amount(1, MONEY))
        with self.assertRaisesRegex(LedgerError, "expired reservation"):
            books.settle(event(3, "settle", 1), "hold", "cash-2")
        self.assertEqual((books.accounts, books.journal, books.reservations), before)
        books.cancel(event(3, "cancel", 0, "expired"), "hold")
        books.transfer(event(4, "transfer", 1), "later-payment", "direct", "channel", Amount(40, MONEY))
        self.assertEqual(books.account("direct").balance.ticks, 0)
        empty = Ledger(actors=(), accounts=(), as_of=stamp(0))
        self.assertEqual((empty.journal, empty.stock(MONEY), empty.reconcile()), ((), 0, {}))

    def test_generated_claim_leg_and_future_recipient_are_rejected_atomically(self):
        books = Ledger(
            actors=(Actor(1, "household", Period(0), "east"), Actor(2, "household", Period(1), "east"),
                    Actor(3, "bank", Period(0), "east")),
            accounts=(chart("direct", 1, "cash"), chart("future", 2, "cash"),
                      chart("deposit", 1, "deposit", 3), chart("deposit-liab", 3, "liability", 3),
                      chart("loan", 3, "loan", 1),
                      replace(chart("debt", 1, "liability", 1), availability=stamp(3))),
            claims=(Claim("deposit", "deposit", "deposit-liab"), Claim("loan", "loan", "debt")),
            opening={"direct": 10}, as_of=stamp(0),
        )
        before = (books.accounts, books.journal)
        with self.assertRaisesRegex(LedgerError, "account unavailable"):
            books.originate(event(1, "loan", 3), "loan", "deposit", Amount(1, MONEY))
        with self.assertRaisesRegex(LedgerError, "outside actor lifetime"):
            books.transfer(event(1, "transfer", 1), "future-payment", "direct", "future", Amount(1, MONEY))
        self.assertEqual((books.accounts, books.journal), before)
        books.originate(event(3, "loan", 3), "loan", "deposit", Amount(1, MONEY))
        self.assertEqual(books.reconcile()["loan"], 1)
