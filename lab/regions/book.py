"""Atomic multicurrency posting extensions to the shared B03 ledger."""

from collections import Counter

from lab.ledger import Ledger, require
from lab.state import Amount


class RegionalLedger(Ledger):
    def exchange(self, event, matches, wallets, units):
        """Debit each gross outgoing currency against opening funds before posting either leg."""
        with self._lock:
            require(event.actor_id == 0, 'FX settlement requires clearing authority')
            moves, outgoing = [], Counter()
            base, quote = units
            for match in matches:
                for currency, source, target, ticks in (
                    (base, (match.seller, match.seller_reserve), (match.buyer, match.buyer_reserve), match.base_ticks),
                    (quote, (match.buyer, match.buyer_reserve), (match.seller, match.seller_reserve), match.quote_ticks),
                ):
                    payer = self.account(wallets[*source, currency])
                    payee = self.account(wallets[*target, currency])
                    outgoing[payer.account_id] += ticks
                    moves.extend(self._payment_moves(payer, payee, Amount(ticks, currency), event.when))
            for key, total in outgoing.items():
                self._funded(self.account(key), total)
            return self._commit(event, moves)

    def service_bullet(self, event, claim, source, destination, principal, coupon):
        """Post coupon income and principal retirement in the same funded event."""
        with self._lock:
            _, loan, debt = self._loan_accounts(claim)
            payer, payee = self.account(source), self.account(destination)
            self._payer(event, payer)
            require(payer.holder == debt.holder and payee.holder == loan.holder
                    and 0 <= principal <= loan.balance.ticks and coupon >= 0,
                    'invalid debt service counterparties or principal')
            self._funded(payer, principal + coupon)
            unit = loan.balance.unit
            moves = []
            if coupon:
                moves.extend(self._payment_moves(payer, payee, Amount(coupon, unit), event.when))
            if principal:
                moves.extend(self._payment_moves(payer, payee, Amount(principal, unit), event.when, principal=True))
                moves.append((loan.account_id, -principal, debt.holder))
            return self._commit(event, moves)
