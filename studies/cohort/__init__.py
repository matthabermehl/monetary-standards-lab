"""Deterministic fixed-price cohort with linked household, loan and funding paths."""

from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import count

from lab.contracts import LoanTerms, Payment, PilotChargeOff, advance, originate
from lab.households import (Basket, Budget, Hardship, Household, Housing, Need, Outcome,
                            Plan, RentalOffer, Work, aggregate_hardship, clear_quarter)
from lab.pool import Breach, CashMove, Entry, Liquidation, TermFund
from lab.pool.custody import matched_custody, matched_value
from lab.state import Period, Stamp, Unit
from lab.workout import AuctionResult, Estate, Offer, Rule, Servicing, auction, open_estate, service


HORIZON = 60
DESIGNS = ("level", "cap", "extension_only", "share")
UNIT = Unit("fixture-cash", "currency", 100)
BASKET_PRICE_TICKS = 4_000
DISCOUNT_RATE = Fraction(1, 100)
SUBSCRIPTION_TICKS = 205_000
SETUP_COST = 1_000
QUARTER_COST = 15
SERVICE_COST = 10
VERIFICATION_COST = 40
WORKOUT_RULE = Rule(missed_quarters=4, sale_delay=2)
FUND = "fund"
INVESTOR = "saver"


@dataclass(frozen=True, slots=True)
class Opportunity:
    need_id: str
    household_id: int
    people: int
    region: str
    requested_ticks: int
    earnings_ticks: tuple[int, ...]
    reference_earnings_ticks: int = 10_000

    @property
    def claim_id(self):
        return f"loan:{self.need_id}"

    @property
    def account(self):
        return f"household:{self.household_id}"

    @property
    def asset_id(self):
        return 10 + self.household_id

    @property
    def buyer_id(self):
        return 100 + self.household_id


@dataclass(frozen=True, slots=True)
class Approval:
    opportunity: Opportunity
    information_quarter: int
    funded_ticks: int
    reason: str
    terms: LoanTerms | None

    @property
    def household_id(self):
        return self.opportunity.household_id


@dataclass(frozen=True, slots=True)
class HouseholdQuarter:
    outcome: Outcome
    approval: Approval
    payment: Payment | None
    loan_status: str
    estate: Estate | None
    auction: AuctionResult | None

    @property
    def funded(self):
        return bool(self.approval.funded_ticks)

    @property
    def ever_displaced(self):
        return self.estate is not None and self.estate.displaced_at is not None


@dataclass(frozen=True, slots=True)
class FundQuarter:
    quarter: int
    opening_ticks: int
    contribution_ticks: int
    advances_ticks: int
    collections_ticks: int
    recoveries_ticks: int
    costs_ticks: int
    payouts_ticks: int
    closing_ticks: int


@dataclass(frozen=True, slots=True)
class Valuation:
    unit_real: Fraction
    unit_real_reconciled: Fraction
    discounted: Fraction
    discounted_reconciled: Fraction


@dataclass(frozen=True, slots=True)
class Replay:
    design: str
    rebound: bool
    cap_extension: bool
    unit: Unit
    opportunities: tuple[Opportunity, ...]
    rentals: tuple[tuple[RentalOffer, ...], ...]
    collateral_bid_ticks: tuple[int, ...]
    basket_price_ticks: int
    approvals: tuple[Approval, ...]
    households: tuple[HouseholdQuarter, ...]
    fund_quarters: tuple[FundQuarter, ...]
    opening_cash: tuple[tuple[str, int], ...]
    closing_cash: tuple[tuple[str, int], ...]
    journal: tuple[Entry, ...]
    custody_journal: tuple[Entry, ...]
    terminal: Liquidation
    breaches: tuple[Breach, ...]
    hardship: Hardship
    valuation: Valuation

    @property
    def funded_approval_rate(self):
        return Fraction(sum(bool(row.funded_ticks) for row in self.approvals), len(self.opportunities))


class _CohortFund(TermFund):
    """Add externally settled cash and D02 claim events to the same D03 journal."""

    def settle(self, when, kind, subject, moves):
        self._check(when, subject, new=True)
        self._post(when, kind, subject, tuple(move for move in moves if move.ticks), new=True)

    def enter_workout(self, when, claim_id, estate):
        self._check(when, claim_id)
        loan = self.loans[claim_id]
        # D02 holds the final sub-tick rounding and D03 retains the same gross face.
        frozen = replace(loan.schedule, closure=estate.cause, accrual_carry_ticks=Fraction(0))
        self._post(when, "workout_entry", claim_id, (), estate.cause,
                   loans={**self.loans, claim_id: replace(loan, schedule=frozen)})

    def settle_auction(self, when, opportunity, sale):
        claim_id = opportunity.claim_id
        self._check(when, claim_id)
        if sale.winner is None:
            self._post(when, "auction", claim_id, (), sale.reason)
            return 0
        loan = self.loans[claim_id]
        movement, = sale.movements
        _require(movement.before.balance_ticks == loan.schedule.balance_ticks
                 and movement.paid_ticks + movement.loss_ticks == movement.before.balance_ticks
                 and movement.after.balance_ticks == 0, "auction debt does not reconcile")
        _require(sale.sale_ticks == sale.cost_ticks + movement.paid_ticks + sale.owner_surplus_ticks,
                 "auction cash does not reconcile")
        buyer = f"buyer:{sale.winner.buyer_id}"
        moves = (CashMove(buyer, FUND, movement.paid_ticks),
                 CashMove(buyer, "auction-provider", sale.cost_ticks),
                 CashMove(buyer, opportunity.account, sale.owner_surplus_ticks))
        closed = replace(loan.schedule, balance_ticks=0, arrears_ticks=0,
                         arrears_carry_ticks=Fraction(0))
        self._post(when, "auction", claim_id, tuple(move for move in moves if move.ticks), sale.reason,
                   loans={**self.loans, claim_id: replace(loan, schedule=closed)},
                   collected=self._state.collected + movement.paid_ticks)
        return movement.paid_ticks


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _opportunities(rebound):
    return (
        Opportunity("home-1", 1, 1, "town", 100_000,
                    (5_500,) * 8 + (14_500 if rebound else 10_000,) * 8 + (10_000,) * 44),
        Opportunity("home-2", 2, 2, "town", 100_000, (0,) * 24 + (8_000,) * 36),
        Opportunity("home-3", 3, 1, "outlying", 100_000, (10_000,) * HORIZON),
    )


def _rental_tape():
    return tuple((RentalOffer("town", Housing("rental", 1, 1_000), 1, 500, 1),)
                 if quarter in (12, 25) else () for quarter in range(1, HORIZON + 1))


def _bid_tape():
    return tuple(35_000 if quarter < 6 else 50_000 if quarter <= 8 else 30_000
                 for quarter in range(1, HORIZON + 1))


def _terms(design, opportunity, cap_extension):
    base = 60 if design == "extension_only" else 40
    expiry = 60 if design == "cap" and cap_extension else base
    schedule = "level" if design == "extension_only" else design
    return LoanTerms(opportunity.requested_ticks, base, expiry, schedule, Fraction(0),
                     opportunity.reference_earnings_ticks, Fraction(27, 100))


def _stamp(quarter):
    for sequence in count(1):
        yield Stamp(Period(quarter), 0, sequence)


def _fund(opportunities):
    opening = {FUND: 0, INVESTOR: SUBSCRIPTION_TICKS, "custodian": 0, "payroll": 2_000_000,
               "home-seller": 0, "service-provider": 0, "fund-provider": 0,
               "auction-provider": 0}
    for opportunity in opportunities:
        opening[opportunity.account] = 0
        opening[f"buyer:{opportunity.buyer_id}"] = 50_000
    reserve = SETUP_COST + HORIZON * (QUARTER_COST + len(opportunities) * SERVICE_COST)
    reserve += len(opportunities) * VERIFICATION_COST
    return _CohortFund(UNIT, FUND, opening, cost_reserve=reserve, horizon=HORIZON)


def _invoice(fund, at, subject, ticks):
    obligation = fund.invoice(at, subject, "fund-provider", ticks, due=at.period)
    return obligation.face - obligation.unpaid


def _originate(fund, design, opportunities, cap_extension):
    sequence = _stamp(0)
    subscription = fund.subscribe(next(sequence), "subscription", INVESTOR, SUBSCRIPTION_TICKS, 1, 0)
    _require(subscription.accepted, "precommitted subscription did not settle")
    approvals = []
    for row in opportunities:
        terms = _terms(design, row, cap_extension)
        result = fund.commit_draw(next(sequence), row.claim_id, row.account, terms, due=Period(0))
        ticks = 0
        if result.accepted:
            fund.draw(next(sequence), row.claim_id)
            ticks = terms.principal_ticks
            fund.settle(next(sequence), "home_purchase", row.need_id,
                        (CashMove(row.account, "home-seller", ticks),))
        approvals.append(Approval(row, 0, ticks, result.reason, terms if ticks else None))
    costs = _invoice(fund, next(sequence), "setup", SETUP_COST)
    if design in ("cap", "share"):
        for row in opportunities:
            costs += _invoice(fund, next(sequence), f"verification:{row.need_id}", VERIFICATION_COST)
    fund.close_quarter(next(sequence))
    quarter = FundQuarter(0, 0, SUBSCRIPTION_TICKS, sum(row.funded_ticks for row in approvals),
                          0, 0, costs, 0, fund.cash[FUND])
    return tuple(approvals), quarter


def _sale(fund, sequence, quarter, opportunity, estate, bid_ticks):
    buyer = f"buyer:{opportunity.buyer_id}"
    bid = Offer(opportunity.asset_id, opportunity.asset_id, opportunity.buyer_id,
                quarter, quarter, bid_ticks, fund.cash[buyer])
    result = auction(estate, quarter, (bid,), reserve_ticks=40_000, cost_ticks=2_000)
    recovery = fund.settle_auction(next(sequence), opportunity, result)
    return result, recovery


def _reconciled_value(quarters, unpaid_costs, price_ticks, rate):
    # Recover investor net flow from the dated operating cash and changes in retained cash.
    # Matching custody holds every contribution until quarter 60 without fees.
    value = Fraction()
    contributed = sum(row.contribution_ticks for row in quarters)
    for row in quarters:
        cash_flow = (row.opening_ticks + row.contribution_ticks - row.advances_ticks
                     + row.collections_ticks + row.recoveries_ticks - row.costs_ticks
                     - row.closing_ticks)
        if row.quarter == HORIZON:
            cash_flow -= contributed + unpaid_costs
        value += Fraction(cash_flow, price_ticks) / (1 + rate) ** row.quarter
    return value


def _valuation(fund, custody, quarters):
    unit = matched_value(fund, custody, dict.fromkeys(range(HORIZON + 1), BASKET_PRICE_TICKS))
    discounted = matched_value(fund, custody, {
        q: BASKET_PRICE_TICKS * (1 + DISCOUNT_RATE) ** q for q in range(HORIZON + 1)
    })
    return Valuation(unit, _reconciled_value(quarters, fund.terminal.unpaid_costs,
                                            BASKET_PRICE_TICKS, Fraction(0)),
                     discounted, _reconciled_value(quarters, fund.terminal.unpaid_costs,
                                                   BASKET_PRICE_TICKS, DISCOUNT_RATE))


def replay(design: str, *, rebound: bool = True, cap_extension: bool = True) -> Replay:
    """Run one arm from quarter-zero commitment through quarter-60 liquidation."""
    _require(design in DESIGNS, "unknown cohort contract design")
    _require(type(rebound) is bool and type(cap_extension) is bool, "controls must be boolean")
    _require(cap_extension or design == "cap", "cap extension control requires the cap arm")
    opportunities = _opportunities(rebound)
    rentals = _rental_tape()
    bids = _bid_tape()
    fund = _fund(opportunities)
    approvals, opening_quarter = _originate(fund, design, opportunities, cap_extension)
    households, baskets, servicing, estates = {}, {}, {}, {}
    for row in approvals:
        need = row.opportunity
        households[need.household_id] = Household(
            need.household_id, need.people, need.region, 0, Housing("owner", 1) if row.funded_ticks else None)
        baskets[need.household_id] = Basket(need.region, need.people, (
            Need("housing", 1, 1_000, Fraction(1, 2)), Need("food", 30, 100, Fraction(1, 2))))
        if row.funded_ticks:
            servicing[need.household_id] = Servicing(fund.loans[need.claim_id].schedule)

    household_rows, fund_quarters = [], [opening_quarter]
    for quarter, (rental_offers, bid_ticks) in enumerate(zip(rentals, bids), 1):
        sequence = _stamp(quarter)
        opening_ticks = fund.cash[FUND]
        costs = _invoice(fund, next(sequence), f"operation:{quarter}", QUARTER_COST)
        recoveries = collections = 0
        plans, payments, sales = [], {}, {}
        for approval in approvals:
            need = approval.opportunity
            actor = need.household_id
            earnings = need.earnings_ticks[quarter - 1]
            fund.settle(next(sequence), "payroll", f"payroll:{quarter}:{actor}",
                        (CashMove("payroll", need.account, earnings),))
            work = Work(Fraction(earnings, 100), 100) if earnings else Work(0, 0)
            state = households[actor]
            estate = estates.get(actor)
            if estate is not None and estate.status == "listed":
                sales[actor], recovery = _sale(fund, sequence, quarter, need, estate, bid_ticks)
                estate = estates[actor] = sales[actor].estate
                recoveries += recovery
            transfers = sales[actor].owner_surplus_ticks if actor in sales else 0
            budget = Budget(state, baskets[actor], work, transfers_ticks=transfers)
            _require(budget.cash_ticks == fund.cash[need.account], "household sources do not reconcile")
            if actor in servicing and servicing[actor].status in {"current", "delinquent", "cured"}:
                shadow = service(servicing[actor], quarter, work.earnings_ticks,
                                 budget.creditor_capacity_ticks, rule=WORKOUT_RULE)
                payment = fund.service(next(sequence), need.claim_id, earnings=work.earnings_ticks,
                                       protected=budget.protected_ticks)
                _require(payment == shadow.payment, "workout and fund servicing disagree")
                payments[actor] = payment
                collections += payment.payment_ticks
                costs += _invoice(fund, next(sequence), f"service:{quarter}:{actor}", SERVICE_COST)
                if shadow.state.status in {"default", "expiry"}:
                    estate = estates[actor] = open_estate(
                        shadow, rule=WORKOUT_RULE, borrower_id=actor, asset_id=need.asset_id,
                        claim_id=actor, creditor_id=90)
                    fund.enter_workout(next(sequence), need.claim_id, estate)
                servicing[actor] = shadow.state
            plans.append(Plan(budget, payments[actor].payment_ticks if actor in payments else 0,
                              seek_rental=not approval.funded_ticks, estate=estate))

        for approval, outcome in zip(approvals, clear_quarter(quarter, plans, rental_offers), strict=True):
            need = approval.opportunity
            actor = outcome.state.household_id
            _require(actor == need.household_id, "household and need keys do not match")
            spends = outcome.move_paid_ticks + sum(row.paid_ticks for row in outcome.delivered)
            fund.settle(next(sequence), "household_spending", f"spending:{quarter}:{actor}",
                        (CashMove(need.account, "service-provider", spends),))
            _require(fund.cash[need.account] == outcome.state.liquid_ticks,
                     "household closing cash does not reconcile")
            households[actor] = outcome.state
            status = servicing[actor].status if actor in servicing else "denied"
            household_rows.append(HouseholdQuarter(outcome, approval, payments.get(actor),
                                                    status, estates.get(actor), sales.get(actor)))

        paid = sum(fund.distribute(next(sequence), f"distribution:{quarter}",
                                   collections + recoveries).values())
        if quarter < HORIZON:
            fund.close_quarter(next(sequence))
        else:
            paid += sum(fund.liquidate(next(sequence)).payout.values())
        fund_quarters.append(FundQuarter(quarter, opening_ticks, 0, 0, collections, recoveries,
                                        costs, paid, fund.cash[FUND]))

    quarters = tuple(fund_quarters)
    custody = matched_custody(fund, "custodian")
    rows = tuple(household_rows)
    result = Replay(design, rebound, cap_extension, UNIT, opportunities, rentals, bids,
                    BASKET_PRICE_TICKS, approvals, rows, quarters, tuple(sorted(fund.opening.items())),
                    tuple(sorted(fund.cash.items())), fund.journal, custody.journal, fund.terminal,
                    fund.breaches, aggregate_hardship(row.outcome for row in rows),
                    _valuation(fund, custody, quarters))
    verify_replay(result)
    return result


def replay_all(*, rebound: bool = True) -> dict[str, Replay]:
    return {design: replay(design, rebound=rebound) for design in DESIGNS}


def _audit_cash(opening, journal):
    """Independently replay every leg in increasing stamp order."""
    cash = dict(opening)
    prior = None
    for entry in journal:
        _require(prior is None or entry.when > prior, "cash journal stamps must strictly advance")
        prior = entry.when
        for move in entry.moves:
            _require(move.source in cash and move.destination in cash and move.source != move.destination
                     and type(move.ticks) is int and 0 < move.ticks <= cash[move.source],
                     "invalid or unfunded cash journal move")
            cash[move.source] -= move.ticks
            cash[move.destination] += move.ticks
        yield entry, cash


def verify_replay(result: Replay):
    """Check recorded cash, quarter endpoints, cohort coverage and investor valuation."""
    expected = {(q, need.household_id) for q in range(1, HORIZON + 1) for need in result.opportunities}
    observed = {(row.outcome.quarter, row.outcome.state.household_id): row for row in result.households}
    _require(set(observed) == expected and len(observed) == len(result.households),
             "cohort household-quarter coverage changed")
    _require(tuple(row.opportunity for row in result.approvals) == result.opportunities,
             "cohort approvals do not cover the frozen needs")
    _require(result.hardship == aggregate_hardship(row.outcome for row in result.households),
             "reported hardship disagrees with household rows")
    approvals = {row.household_id: row for row in result.approvals}
    for (_, household_id), row in observed.items():
        _require(row.approval == approvals[household_id], "household and origination records disagree")
        paid = 0 if row.payment is None else row.payment.payment_ticks
        _require(row.outcome.claim_paid_ticks == paid, "household paid a different claim amount")
    _require(tuple(row.quarter for row in result.fund_quarters) == tuple(range(HORIZON + 1)),
             "incomplete fund quarter coverage")

    previous_cash = 0
    for row in result.fund_quarters:
        _require(row.opening_ticks == previous_cash and
                 row.opening_ticks + row.contribution_ticks - row.advances_ticks + row.collections_ticks
                 + row.recoveries_ticks - row.costs_ticks - row.payouts_ticks == row.closing_ticks,
                 "fund quarterly cash does not reconcile")
        previous_cash = row.closing_ticks
    cash = {FUND: 0}
    dividends = [0] * (HORIZON + 1)
    claims = {row.opportunity.claim_id: row for row in result.approvals}
    expected_draws = {key: (CashMove(FUND, row.opportunity.account, row.funded_ticks),)
                      for key, row in claims.items() if row.funded_ticks}
    expected_payments = {(quarter, row.approval.opportunity.claim_id): row.payment
                         for (quarter, _), row in observed.items() if row.payment is not None}
    for entry, cash in _audit_cash(result.opening_cash, result.journal):
        quarter = entry.when.period.quarter
        _require(0 <= quarter <= HORIZON, "cash journal date outside the study horizon")
        if entry.kind == "draw":
            _require(quarter == 0 and expected_draws.pop(entry.subject, None) == entry.moves,
                     "funded approval does not match a unique quarter-zero draw")
        if entry.kind == "collection":
            payment = expected_payments.pop((quarter, entry.subject), None)
            _require(payment is not None and payment == entry.payment,
                     "servicing journal differs from the household payment record")
            borrower = claims[entry.subject].opportunity.account
            moves = (CashMove(borrower, FUND, payment.payment_ticks),) if payment.payment_ticks else ()
            _require(entry.moves == moves, "servicing payment does not match cash settled")
        for move in entry.moves:
            dividends[quarter] += (int(move.destination == INVESTOR) -
                                   int(move.source == INVESTOR)) * move.ticks
        if entry.kind in {"close", "liquidation"}:
            _require(cash[FUND] == result.fund_quarters[quarter].closing_ticks,
                     "fund journal and cash checkpoint disagree")
            if quarter:
                for approval in result.approvals:
                    need = approval.opportunity
                    outcome = observed[quarter, need.household_id].outcome
                    _require(outcome.state.liquid_ticks == cash[need.account],
                             "household journal and cash checkpoint disagree")
    _require(cash == dict(result.closing_cash) and cash[FUND] == 0,
             "journal replay differs from reported closing cash")
    _require(not expected_draws and not expected_payments, "missing draw or payment in cash journal")

    custody = {"custodian": 0}
    for entry, custody in _audit_cash(result.opening_cash, result.custody_journal):
        quarter = entry.when.period.quarter
        _require(0 <= quarter <= HORIZON, "custody date outside the study horizon")
        for move in entry.moves:
            dividends[quarter] -= (int(move.destination == INVESTOR) -
                                   int(move.source == INVESTOR)) * move.ticks
    _require(custody["custodian"] == 0, "terminal custody balance remains")
    dividends[HORIZON] -= result.terminal.unpaid_costs
    rate = 1 + DISCOUNT_RATE
    direct = sum(Fraction(amount, result.basket_price_ticks) / rate ** quarter
                 for quarter, amount in enumerate(dividends))
    _require(result.valuation.unit_real == result.valuation.unit_real_reconciled
             == Fraction(sum(dividends), result.basket_price_ticks)
             == _reconciled_value(result.fund_quarters, result.terminal.unpaid_costs,
                                  result.basket_price_ticks, Fraction(0))
             and result.valuation.discounted == result.valuation.discounted_reconciled == direct
             == _reconciled_value(result.fund_quarters, result.terminal.unpaid_costs,
                                  result.basket_price_ticks, DISCOUNT_RATE),
             "dated investor valuations disagree")


@dataclass(frozen=True, slots=True)
class CreditFixtureRow:
    design: str
    closure_quarter: int
    collected_ticks: int
    loss_ticks: int


def credit_fixture() -> tuple[CreditFixtureRow, ...]:
    """Reproduce the single-loan CREDIT.md pilot with its zero-recovery rule."""
    rows = []
    for name, design, expiry in (("level", "level", 40), ("cap_40", "cap", 40),
                                 ("cap_60", "cap", 60), ("share", "share", 40)):
        state = originate(LoanTerms(100_000, 40, expiry, design, Fraction(0), 10_000))
        collected = 0
        for quarter in range(1, HORIZON + 1):
            earnings = 5_500 if 9 <= quarter <= 16 else 14_500 if 17 <= quarter <= 24 else 10_000
            payment = advance(state, quarter, earnings, earnings - 4_000, pilot=PilotChargeOff(3))
            collected += payment.payment_ticks
            state = payment.state
            if state.closure is not None:
                rows.append(CreditFixtureRow(name, quarter, collected, payment.loss_ticks))
                break
    return tuple(rows)
