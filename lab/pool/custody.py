"""Segregated custody cash paths matched to settled fund contributions."""
from dataclasses import dataclass
from fractions import Fraction

from lab.state import Stamp, Unit

from . import CashMove, Entry, TermFund, apply_cash, opening_cash, require, ticks


@dataclass(frozen=True, slots=True)
class Fee:
    when: Stamp
    investor: str
    provider: str
    ticks: int


class Custody:
    """Keep customer title on held cash and pay fees only from named balances."""

    def __init__(self, unit: Unit, account: str, opening: dict[str, int]):
        self.unit = unit
        self.account = account
        self._opening = opening_cash(unit, account, opening)
        self._cash = self._opening.copy()
        self._titles: dict[str, int] = {}
        self._journal: tuple[Entry, ...] = ()
        self._closed = False

    @property
    def cash(self):
        return self._cash.copy()

    @property
    def opening(self):
        return self._opening.copy()

    @property
    def titles(self):
        return self._titles.copy()

    @property
    def journal(self):
        return self._journal

    @property
    def closed(self):
        return self._closed

    def deposit(self, when: Stamp, investor: str, amount: int):
        ticks(amount, positive=True)
        titles = {**self._titles, investor: self._titles.get(investor, 0) + amount}
        self._post(Entry(when, "custody_deposit", investor, (CashMove(investor, self.account, amount),)), titles)

    def charge(self, fee: Fee):
        ticks(fee.ticks, positive=True)
        balance = self._titles.get(fee.investor, 0)
        require(fee.ticks <= balance, "custody fee exceeds investor's titled cash")
        titles = {**self._titles, fee.investor: balance - fee.ticks}
        move = CashMove(self.account, fee.provider, fee.ticks)
        self._post(Entry(fee.when, "custody_fee", fee.investor, (move,)), titles)

    def redeem(self, when: Stamp, investor: str):
        """Return all available cash to a named title holder on demand."""
        amount = self._titles.get(investor, 0)
        require(amount > 0, "no titled balance to redeem")
        self._post(Entry(when, "custody_redemption", investor, (CashMove(self.account, investor, amount),)),
                   {**self._titles, investor: 0})
        return amount

    def close(self, when: Stamp):
        moves = tuple(CashMove(self.account, investor, amount)
                      for investor, amount in sorted(self._titles.items()) if amount)
        self._post(Entry(when, "custody_close", "custody", moves), {})
        self._closed = True

    def _post(self, entry, titles):
        require(not self._closed, "custody already closed")
        require(not self._journal or entry.when > self._journal[-1].when, "custody event stamp is not advancing")
        cash = apply_cash(self._cash, entry.moves)
        require(cash[self.account] == sum(titles.values()), "custody backing differs from investor titles")
        self._cash, self._titles, self._journal = cash, titles, (*self._journal, entry)


def matched_custody(pool: TermFund, account: str, fees: tuple[Fee, ...] = ()):
    """Replay each settled contribution with identical timing on a fresh cash path."""
    require(pool.terminal is not None, "complete the fund path before matching custody")
    require(account != pool.account, "custody requires its own backing account")
    custody = Custody(pool.unit, account, pool.opening)
    deposits = tuple((row.when, move.source, move.ticks) for row in pool.journal
                     if row.kind == "subscription" for move in row.moves)
    timeline = [(row[0], row) for row in deposits] + [(row.when, row) for row in fees]
    for _, item in sorted(timeline, key=lambda item: item[0]):
        if isinstance(item, Fee):
            custody.charge(item)
        else:
            custody.deposit(*item)
    custody.close(pool.terminal.when)
    return custody


def matched_value(pool: TermFund, custody: Custody, basket_price_ticks: dict[int, int | Fraction]):
    """Unit-weight real fund flows minus custody, including terminal residual once."""
    terminal = pool.terminal
    require(terminal is not None and custody.closed and terminal.when == custody.journal[-1].when,
            "both paths must close at the same time")
    require(pool.opening == custody.opening and pool.unit == custody.unit, "custody opening does not match fund")
    fund_contributions = [(row.when, move.source, move.ticks) for row in pool.journal
                          if row.kind == "subscription" for move in row.moves]
    custody_contributions = [(row.when, move.source, move.ticks) for row in custody.journal
                             if row.kind == "custody_deposit" for move in row.moves]
    require(fund_contributions == custody_contributions, "custody contributions do not match fund")
    investors = frozenset(pool.units)
    require(all(row.kind not in {"draw", "invoice"} or row.payee not in investors
                for row in pool.obligations)
            and all(claim.buyer not in investors for claim in terminal.claims)
            and all(move.destination not in investors for row in custody.journal
                    if row.kind == "custody_fee" for move in row.moves),
            "matched value requires separate investor and operating counterparties")

    def real(when, amount):
        if not amount:
            return Fraction()
        price = basket_price_ticks.get(when.period.quarter)
        require(type(price) in {int, Fraction} and price > 0, "missing or invalid common basket price")
        return Fraction(amount) / price

    net = real(terminal.when, sum(terminal.payout.values()) - terminal.unpaid_costs)
    net += sum(real(row.when, sum(move.ticks for move in row.moves)) for row in pool.journal
               if row.kind in {"pass_through", "declared_payout"})
    net -= sum(real(row.when, sum(move.ticks for move in row.moves)) for row in custody.journal
               if row.kind in {"custody_redemption", "custody_close"})
    return net
