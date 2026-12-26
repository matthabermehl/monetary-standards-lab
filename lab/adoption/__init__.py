"""Dated institutions on a conserved old-currency and adopted-asset book."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil

from lab.pool import CashMove, apply_cash
from lab.regions.fx import FXOrder, clear_orders
from lab.state import Period, Stamp, Unit

from .model import (CashLeg, ClaimEvent, ClaimPosition, Debt, Entry, ExitDecision, Household, IOURule,
                    Ownership, Policy, PortfolioOrder, Quarter, QuarterResult, Redemption, ReserveResult,
                    Result, Scenario, Transfer, Wallet, Welfare, exact, name, require, whole)
from .units import redenominate


def _indexed(rows, key, label):
    index = {key(row): row for row in rows}
    require(len(index) == len(rows), f"duplicate {label}")
    return index


def _validate(config):
    require(isinstance(config, Scenario) and all(isinstance(unit, Unit) and unit.dimension == "currency"
                for unit in (config.legacy, config.adopted)) and config.legacy.code != config.adopted.code
                and isinstance(config.policy, Policy) and (config.iou is None or isinstance(config.iou, IOURule))
                and exact(config.opening_rate) and config.opening_rate > 0 and whole(config.tick_multiple, 1),
                "invalid adoption configuration")
    for rows, kind in ((config.wallets, Wallet), (config.households, Household), (config.debts, Debt),
                       (config.quarters, Quarter)):
        require(type(rows) is tuple and all(isinstance(row, kind) for row in rows), "immutable path required")
    wallets = _indexed(config.wallets, lambda row: row.account, "wallet")
    households = _indexed(config.households, lambda row: row.account, "household")
    policy, multiple = config.policy, config.tick_multiple
    Period(len(config.quarters))
    require(config.merchant in wallets and policy.reserve in wallets and config.merchant != policy.reserve
            and not {config.merchant, policy.reserve} & households.keys(), "merchant and reserve need distinct wallets")
    require(all(row.account in wallets and (row.birth == 0 or
                not (wallets[row.account].legacy or wallets[row.account].adopted)) for row in config.households),
            "future-born households must have named zero opening wallets")
    require(not policy.switch_cost or {policy.switch_payer, policy.switch_provider} <= wallets.keys(),
            "switch expense has no funded accounts")
    _indexed(config.debts, lambda row: row.debt_id, "legacy obligation")
    adults = wallets.keys() - {row.account for row in config.households if row.birth > 0}
    require(all({row.borrower, row.creditor} <= adults and not row.debt_id.startswith("private-iou:")
                for row in config.debts), "inherited debt needs living opening counterparties")
    amounts = [amount for wallet in config.wallets for amount in (wallet.legacy, wallet.adopted)]
    amounts.extend(row.face for row in config.debts if row.kind != "indexed")
    amounts.extend((policy.reserve_floor, policy.switch_cost))
    if config.iou:
        amounts.append(config.iou.credit_limit)
    for row in config.quarters:
        amounts.extend((row.legacy_price, row.adopted_price))
        _indexed(tuple(item.order for item in row.orders), lambda order: order.order_id, "FX order")
        _indexed(row.redemptions, lambda order: order.order_id, "redemption")
        _indexed(row.redemptions, lambda order: order.seller, "redemption seller")
        _indexed(row.transfers, lambda move: move.transfer_id, "transfer")
        require(all(name(intent.order.order_id) and intent.order.owner in wallets and intent.order.owner != policy.reserve
                    and intent.order.reserve is False and intent.order.side in ("buy", "sell")
                    and whole(intent.order.base_ticks, 1) and exact(intent.order.limit) and intent.order.limit > 0
                    for intent in row.orders), "invalid separate private FX order")
        require(all(intent.seller in wallets and intent.seller != policy.reserve for intent in row.redemptions),
                "invalid reserve request counterparty")
        require(all({move.source, move.destination} <= wallets.keys() for move in row.transfers),
                "transfer needs named wallets")
        amounts.extend(intent.order.base_ticks for intent in row.orders)
        amounts.extend(intent.adopted_ticks for intent in row.redemptions)
        amounts.extend(move.ticks for move in row.transfers)
    require(all(amount % multiple == 0 for amount in amounts), "amount off the settlement grid")


@dataclass(slots=True)
class _Claim:
    debt_id: str
    borrower: str
    creditor: str
    kind: str
    unit: str
    face: Fraction
    due: int
    writeoff: int | None
    haircut: Fraction = Fraction(0)

    def position(self):
        return ClaimPosition(self.debt_id, self.borrower, self.creditor, self.unit, self.face, self.kind)


class _World:
    def __init__(self, config):
        self.config = config
        self.policy = config.policy
        self.multiple = config.tick_multiple
        self.households = {row.account: row for row in sorted(config.households, key=lambda row: row.account)}
        self.cash = {"legacy": {row.account: row.legacy for row in config.wallets},
                     "adopted": {row.account: row.adopted for row in config.wallets}}
        self.stocks = tuple(sum(book.values()) for book in self.cash.values())
        self.opening_ownership = self.ownership()
        self.initial_groups = {account: ("entrant" if row.birth else "initial_owner" if self.cash["adopted"][account]
                                         else "initial_nonowner") for account, row in self.households.items()}
        self.claims = {row.debt_id: _Claim(row.debt_id, row.borrower, row.creditor, row.kind,
                       "basket" if row.kind == "indexed" else "legacy", Fraction(row.face),
                       row.due, row.writeoff, row.haircut) for row in sorted(config.debts, key=lambda debt: debt.debt_id)}
        self.opening_claims = tuple(claim.position() for claim in self.claims.values())
        self.rate = Fraction(config.opening_rate)
        self.exited_at = None

    def ownership(self):
        total = sum(self.cash["adopted"].values())
        shares = tuple((account, Fraction(ticks, total)) for account, ticks in sorted(self.cash["adopted"].items())
                       if ticks)
        return Ownership(total, max((share for _, share in shares), default=None),
                         sum((share**2 for _, share in shares), Fraction(0)) if shares else None, shares)

    def alive(self, account):
        return account not in self.households or self.households[account].birth <= self.quarter

    def post(self, kind, reference, *legs):
        if not legs:
            return
        require(all(leg.currency in self.cash and whole(leg.ticks, 1) and leg.ticks % self.multiple == 0
                    for leg in legs),
                "cash movement must use executable ticks")
        after = {}
        for unit, cash in self.cash.items():
            after[unit] = apply_cash(cash, tuple(CashMove(leg.source, leg.destination, leg.ticks)
                                                for leg in legs if leg.currency == unit))
        self.cash = after
        self.journal.append(Entry(Stamp(Period(self.quarter), 0, len(self.journal)), kind, reference, legs))

    def transfer(self, row):
        paid = 0
        if row.after_exit and self.exited_at is None:
            status = "requires_exit"
        elif not self.alive(row.source) or not self.alive(row.destination):
            status = "before_birth"
        else:
            paid = min(row.ticks, self.cash[row.currency][row.source])
            status = "settled" if paid == row.ticks else "funding_shortfall"
            if paid:
                self.post(row.kind, row.transfer_id, CashLeg(row.currency, row.source, row.destination, paid))
        return row.transfer_id, row.ticks, paid, status

    def _auction(self, orders, prices, previous, controls=None):
        tick = self.multiple
        names = {order.wallet for order in orders}
        funds = {key: tuple(self.cash[unit][key[0]] // tick for unit in ("adopted", "legacy")) for key in names}
        limits = {key: limit // tick for key, limit in (controls or {}).items() if key in names}
        result = clear_orders(tuple(replace(order, base_ticks=order.base_ticks // tick) for order in orders),
                              funds, prices, previous, controls=limits)
        originals = {order.order_id: order for order in orders}
        return replace(result, fills=tuple(replace(row, order=originals[row.order.order_id],
                                                   base_ticks=row.base_ticks * tick, quote_ticks=row.quote_ticks * tick)
                                           for row in result.fills),
                       matches=tuple(replace(row, base_ticks=row.base_ticks * tick, quote_ticks=row.quote_ticks * tick)
                                     for row in result.matches), controls=tuple(sorted((controls or {}).items())))

    def _settle_fx(self, kind, result):
        # J02 bounds each wallet's gross orders using pre-window cash in both units.
        legs = []
        for row in result.matches:
            legs.extend((CashLeg("adopted", row.seller, row.buyer, row.base_ticks),
                         CashLeg("legacy", row.buyer, row.seller, row.quote_ticks)))
        self.post(kind, str(self.quarter), *legs)

    def exchange(self):
        enabled, inactive = [], []
        for intent in sorted(self.tape.orders, key=lambda row: row.order.order_id):
            if not self.alive(intent.order.owner):
                inactive.append((intent.order.order_id, "before_birth"))
            elif intent.requires_notice and self.quarter < self.policy.notice:
                inactive.append((intent.order.order_id, "not_announced"))
            else:
                enabled.append(intent.order)
        result = self._auction(tuple(enabled), self.tape.prices, self.rate)
        self._settle_fx("portfolio_fx", result)
        self.rate = result.rate
        return result, tuple(inactive)

    def redeem(self):
        reserve = self.policy.reserve
        budget = max(0, self.cash["legacy"][reserve] - self.policy.reserve_floor)
        requests = tuple(sorted(self.tape.redemptions, key=lambda row: row.order_id))
        requested = sum(row.adopted_ticks for row in requests)
        lot = Fraction(self.policy.redemption_rate).denominator * self.multiple
        orders = tuple(FXOrder(row.order_id, row.seller, "sell", row.adopted_ticks, self.policy.redemption_rate)
                       for row in requests if self.alive(row.seller))
        eligible = sum(min(order.base_ticks, self.cash["adopted"][order.owner]) // lot * lot for order in orders)
        if not self.active or not requested:
            state = "suspended" if self.exited_at is not None else "not_open" if not self.active else "no_requests"
            return ReserveResult(requested, eligible, 0, budget, state, None, requests)
        if not eligible:
            return ReserveResult(requested, 0, 0, budget, "no_funded_tender", None, requests)
        # Reserve order uses a private synthetic ID outside the input namespace.
        orders = tuple(replace(order, order_id=f"tender:{order.order_id}") for order in orders)
        reserve_bid = FXOrder("reserve", reserve, "buy", eligible, self.policy.redemption_rate, True)
        result = self._auction((*orders, reserve_bid), (self.policy.redemption_rate,), self.policy.redemption_rate,
                               {(reserve, True): budget})
        self._settle_fx("reserve_fx", result)
        filled = result.volume_base_ticks
        return ReserveResult(requested, eligible, filled, budget, "rationed" if filled < eligible else "settled", result, requests)

    def basket_value(self, unit, face):
        if unit == "basket":
            return Fraction(face)
        mark = self.rate if unit == "adopted" else Fraction(1)
        return face * mark / self.tape.legacy_price

    def convert(self, claim):
        before = claim.position()
        rate = Fraction(self.policy.redemption_rate)
        exact_due = claim.face * (1 - claim.haircut) / rate
        claim.face = Fraction(round(exact_due / self.multiple) * self.multiple)
        claim.unit = "adopted"
        loss = (before.face - rate * claim.face) / self.tape.legacy_price
        successor = claim.position() if claim.face else None
        self.changes.append(ClaimEvent(before, "conversion", "adopted", 0, loss, exact_due - claim.face, successor))

    def service_claims(self):
        for claim in sorted(self.claims.values(), key=lambda row: (row.due, row.debt_id)):
            if self.quarter == self.policy.adoption and claim.kind == "converted" and claim.face:
                self.convert(claim)
            if not claim.face or self.quarter < claim.due:
                continue
            before = claim.position()
            payment_unit = claim.unit
            multiplier = 1
            if claim.unit == "basket":
                payment_unit = "adopted" if self.active else "legacy"
                multiplier = self.tape.adopted_price if self.active else self.tape.legacy_price
            exact_due = claim.face * multiplier
            due = round(exact_due / self.multiple) * self.multiple
            paid = min(due, self.cash[payment_unit][claim.borrower])
            if paid:
                self.post("debt_service", claim.debt_id, CashLeg(payment_unit, claim.borrower, claim.creditor, paid))
            rounding = exact_due - due if paid == due else Fraction(0)
            claim.face = Fraction(0) if paid == due else claim.face - Fraction(paid, multiplier)
            successor = claim.position() if claim.face else None
            self.changes.append(ClaimEvent(before, "arrear" if claim.face else "settled", payment_unit,
                                           paid, Fraction(0), rounding, successor))
            if claim.face and claim.writeoff is not None and self.quarter >= claim.writeoff:
                loss = self.basket_value(claim.unit, claim.face)
                self.changes.append(ClaimEvent(claim.position(), "writeoff", payment_unit, 0, loss))
                claim.face = Fraction(0)

    def buy_service(self, household, stock, scarce):
        need = household.people * household.need_per_person
        units = min(need, stock)
        currencies = ("adopted", "legacy") if self.dual else ("adopted",) if self.active else ("legacy",)
        delivered = 0
        for unit in currencies:
            price = self.tape.adopted_price if unit == "adopted" else self.tape.legacy_price
            amount = min(units - delivered, self.cash[unit][household.account] // price)
            if amount:
                self.post("essential_purchase", household.account,
                          CashLeg(unit, household.account, self.config.merchant, amount * price))
                delivered += amount
        borrowed = 0
        rule = self.config.iou
        if self.active and scarce and rule is not None and self.tape.accepts_iou and units > delivered:
            face_per_unit = ceil(Fraction(self.tape.legacy_price, self.multiple) / rule.acceptance_fraction) * self.multiple
            outstanding = sum(claim.face for claim in self.claims.values()
                              if claim.kind == "private_iou" and claim.borrower == household.account)
            if household.max_iou_cost > Fraction(face_per_unit, self.tape.legacy_price):
                borrowed = min(units - delivered, int((rule.credit_limit - outstanding) // face_per_unit))
            if borrowed:
                identifier = f"private-iou:{self.quarter}:{household.account}"
                due = self.quarter + rule.maturity
                claim = _Claim(identifier, household.account, self.config.merchant, "private_iou", "legacy",
                               Fraction(borrowed * face_per_unit), due, due + rule.grace)
                self.claims[identifier] = claim
                self.changes.append(ClaimEvent(claim.position(), "private_iou_issued", "legacy", 0, Fraction(0),
                                               successor=claim.position()))
        return delivered + borrowed, borrowed

    def vote(self, reserve):
        present = tuple(row for row in self.households.values() if self.alive(row.account))
        people = sum(row.people for row in present)
        if self.exited_at is not None:
            return ExitDecision("already_exited", 0, people, 0, 0)
        scarce = reserve.eligible and Fraction(reserve.eligible - reserve.filled, reserve.eligible) >= self.policy.stress_share
        if not self.active or not scarce:
            return ExitDecision("no_trigger", 0, people, 0, 0)
        if self.policy.exit_rule == "continue":
            return ExitDecision("committed_continuation", 0, people, 0, 0)
        votes = 0
        for row in present:
            need = row.people * row.need_per_person
            legacy = self.cash["legacy"][row.account] // self.tape.legacy_price
            adopted = self.cash["adopted"][row.account] // self.tape.adopted_price
            staying = adopted + legacy if self.dual else adopted
            if min(need, legacy) > min(need, staying):
                votes += row.people
        if votes * 2 <= people:
            return ExitDecision("vote_to_continue", votes, people, 0, 0)
        cost = self.policy.switch_cost
        payer, provider = self.policy.switch_payer, self.policy.switch_provider
        if cost:
            if self.cash["legacy"][payer] < cost or not self.alive(payer) or not self.alive(provider):
                return ExitDecision("unfunded_switch", votes, people, cost, 0)
            self.post("switch_cost", "policy_exit", CashLeg("legacy", payer, provider, cost))
        self.exited_at = self.quarter
        return ExitDecision("exit_approved", votes, people, cost, cost)

    def welfare(self, deliveries):
        positions = Counter()
        for claim in self.claims.values():
            value = self.basket_value(claim.unit, claim.face)
            positions[claim.borrower] -= value
            positions[claim.creditor] += value
        rows = []
        for account, household in self.households.items():
            if not self.alive(account):
                continue
            need = household.need_per_person * household.people
            delivered, on_iou = deliveries[account]
            worth = positions[account] + sum(self.basket_value(unit, balances[account])
                                             for unit, balances in self.cash.items())
            rows.append(Welfare(account, household.cohort, self.initial_groups[account], household.people, need,
                                delivered, on_iou, Fraction(need - delivered, need), worth))
        return tuple(rows)

    def run(self):
        results = []
        for quarter, tape in enumerate(self.config.quarters):
            self.quarter, self.tape = quarter, tape
            self.active = quarter >= self.policy.adoption and self.exited_at is None
            self.dual = self.active and quarter <= self.policy.dual_through
            regime = ("post_exit" if self.exited_at is not None else "dual" if self.dual else
                      "adopted" if self.active else "legacy")
            self.journal, self.changes = [], []
            transfers = tuple(self.transfer(row) for row in sorted(tape.transfers, key=lambda row: row.transfer_id))
            self.service_claims()
            exchange, inactive = self.exchange()
            reserve = self.redeem()
            stock, deliveries = tape.service_stock, {}
            for account, household in self.households.items():
                if self.alive(account):
                    deliveries[account] = self.buy_service(household, stock, reserve.state == "rationed")
                    stock -= deliveries[account][0]
            decision = self.vote(reserve)
            require(tuple(sum(positions.values()) for positions in self.cash.values()) == self.stocks,
                    "cash stocks must reconcile independently")
            balances = tuple(Wallet(account, self.cash["legacy"][account], self.cash["adopted"][account])
                             for account in sorted(self.cash["legacy"]))
            claims = tuple(row.position() for _, row in sorted(self.claims.items()) if row.face)
            results.append(QuarterResult(quarter, regime, balances, claims, tuple(self.journal), exchange,
                                         inactive, reserve, decision, self.welfare(deliveries), self.ownership(),
                                         transfers, tuple(self.changes), stock, self.rate, exchange.stale))
        opening = tuple(sorted(self.config.wallets, key=lambda row: row.account))
        return Result(self.opening_ownership, self.stocks, tuple(results), self.exited_at, opening, self.opening_claims,
                      self.config.legacy, self.config.adopted, self.multiple)


def replay(config: Scenario) -> Result:
    """Replay the common scenario with exact seeded holdings, funded decisions and physical service."""
    _validate(config)
    return _World(config).run()
