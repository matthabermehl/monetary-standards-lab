"""Dated venture funding, physical research, diffusion and settlement."""
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction

from lab.contracts import LoanState, LoanTerms, advance, originate
from lab.pool import CashMove, Entry, apply_cash
from lab.state import Period, Stamp, Unit

from .finance import Claim, Equity, account, exact, exit_waterfall, issue_equity, require, whole
from .model import (Bid, Deployment, Event, Exit, Forecast, Milestone, Offer, ProjectResult, Proposal,
                    ResourceUse, Result, Service, Supply, Technology, post_money_share, stake_grid)


@dataclass(slots=True)
class _Debt:
    claim_id: int
    payer: str
    drawn_at: int
    schedule: LoanState


@dataclass(slots=True)
class _Project:
    proposal: Proposal
    equity: tuple[Equity, ...]
    rights_owner: str
    debts: list[_Debt] = field(default_factory=list)
    progress: Counter = field(default_factory=Counter)
    verified: list[int] = field(default_factory=list)
    started_at: int | None = None
    funded_at: int | None = None
    technical_at: int | None = None
    commercial_at: int | None = None
    status: str = "pending_entry"

    @property
    def stage(self):
        return len(self.verified)

    @property
    def claims(self):
        return tuple(Claim(debt.claim_id, debt.payer, debt.schedule.balance_ticks) for debt in self.debts
                     if debt.schedule.balance_ticks)


def _index(rows, key, group):
    indexed = {key(row): row for row in rows}
    require(len(indexed) == len(rows), f"duplicate {group} identity")
    return indexed


def _by_quarter(rows, key):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.quarter].append(row)
    return {quarter: tuple(sorted(group, key=key)) for quarter, group in grouped.items()}


def _loan(offer, quarter):
    terms = LoanTerms(offer.ticks, offer.term_quarters, offer.term_quarters, "level",
                      Fraction(offer.quarterly_rate), 1)
    return _Debt(offer.offer_id, offer.payer, quarter, originate(terms))


def _projected_claim(debt, through):
    state = debt.schedule
    for age in range(state.quarter + 1, through - debt.drawn_at + 1):
        if state.closure is not None:
            break
        state = advance(state, age, 0, 0).state
    return Claim(debt.claim_id, debt.payer, state.balance_ticks)


def _quote(project, offer, forecast, quarter):
    equity = project.equity
    debt = None
    if offer.kind in ("common", "preferred"):
        if offer.kind == "preferred" and any(lot.preferred for lot in equity):
            return "preference_already_issued", None, None, equity, debt
        equity = issue_equity(equity, offer.offer_id, offer.payer, offer.ticks, offer.share,
                              preferred=offer.kind == "preferred")
    elif offer.kind == "loan":
        debt = _loan(offer, quarter)

    founder = project.proposal.founder
    founder_share = sum(row.share for row in equity if row.owner == founder)
    if founder_share < project.proposal.minimum_founder_share:
        return "founder_control", None, None, equity, debt
    debts = project.debts + ([debt] if debt is not None else [])
    claims = tuple(_projected_claim(row, forecast.exit_at) for row in debts)
    founder_expected = investor_expected = Fraction(0)
    mass = sum(weight for weight, _ in forecast.cases)
    for weight, proceeds in forecast.cases:
        payout = exit_waterfall(proceeds, claims, equity)
        founder_expected += weight * dict(payout.owner_cash).get(founder, 0)
        if offer.kind in ("common", "preferred"):
            investor_expected += weight * dict(payout.equity_cash).get(offer.offer_id, 0)
        elif offer.kind == "loan":
            investor_expected += weight * dict(payout.creditor_cash).get(offer.offer_id, 0)
    delay = forecast.exit_at - quarter
    founder_value = founder_expected / mass / (1 + project.proposal.founder_discount) ** delay
    investor_value = investor_expected / mass / (1 + offer.discount) ** delay
    if offer.kind == "founder":
        founder_value -= offer.ticks
        investor_value = None
    else:
        investor_value -= offer.ticks
        if investor_value < offer.premium_ticks:
            return "investor_refused", founder_value, investor_value, equity, debt
    if founder_value <= project.proposal.outside_ticks:
        return "founder_prefers_outside", founder_value, investor_value, equity, debt
    return "feasible", founder_value, investor_value, equity, debt


class _Pipeline:
    def __init__(self, unit, opening, proposals, shocks, offers, forecasts, supply, deployments, bids):
        require(isinstance(unit, Unit) and unit.dimension == "currency", "venture cash requires a currency unit")
        require(isinstance(opening, Mapping) and all(account(name) and whole(ticks) for name, ticks in opening.items()),
                "invalid opening cash")
        self.opening = self.cash = dict(opening)
        roster = _index(proposals, lambda row: row.project_id, "proposal")
        accounts = {row.cash_account for row in proposals}
        require(len(accounts) == len(proposals) and all(self.cash.get(name) == 0 for name in accounts),
                "distinct project accounts must open at zero")
        require(all(row.founder in self.cash and row.founder not in accounts for row in proposals),
                "founder needs external named cash")
        self.projects = {key: _Project(proposal, (Equity(0, proposal.founder, Fraction(1)),), proposal.cash_account)
                         for key, proposal in sorted(roster.items())}
        expected = {(row.project_id, stage) for row in proposals for stage in range(len(row.milestones))}
        require(isinstance(shocks, Mapping) and set(shocks) == expected and all(
            exact(value) and 0 <= value < 1 for value in shocks.values()), "need one precommitted draw per milestone")
        self.shocks = dict(shocks)
        _index(offers, lambda row: row.offer_id, "offer")
        _index(forecasts, lambda row: (row.project_id, row.milestone, row.known_at), "dated forecast")
        _index(supply, lambda row: row.supply_id, "supply")
        _index(deployments, lambda row: row.order_id, "deployment")
        _index(bids, lambda row: row.bid_id, "bid")
        require(all((row.project_id, row.milestone) in expected for row in (*offers, *forecasts))
                and all(row.project_id in roster for row in (*deployments, *bids)), "unknown project or milestone")
        participants = ({row.payer for row in offers} | {row.buyer for row in bids}
                        | {row.adopter for row in deployments} | {row.supplier for row in supply})
        require(participants <= self.cash.keys() and not participants & accounts, "counterparty needs external named cash")
        require(all(row.ticks == roster[row.project_id].milestones[row.milestone].capital_ticks
                    and (row.payer == roster[row.project_id].founder) == (row.kind == "founder")
                    for row in offers), "funding must match the tranche and identify founder capital")
        self.offers = defaultdict(list)
        for row in sorted(offers, key=lambda offer: offer.offer_id):
            self.offers[row.project_id, row.milestone].append(row)
        self.forecasts = defaultdict(list)
        for row in sorted(forecasts, key=lambda forecast: forecast.known_at, reverse=True):
            self.forecasts[row.project_id, row.milestone].append(row)
        self.supply = _by_quarter(supply, lambda row: (row.unit_ticks, row.supply_id))
        self.unused = {row.supply_id: row.quantity for row in supply}
        self.deployments = _by_quarter(deployments, lambda row: row.order_id)
        self.bids = _by_quarter(bids, lambda row: (-row.ticks, row.bid_id))
        self.unit = unit
        self.journal, self.events, self.resources, self.services, self.exits = [], [], [], [], []
        self.quarter = 0

    def post(self, kind, project, moves, *, terms=None, payment=None):
        if not moves and payment is None:
            return
        self.cash = apply_cash(self.cash, moves)
        when = Stamp(Period(self.quarter), 0, len(self.journal))
        self.journal.append(Entry(when, kind, str(project.proposal.project_id), tuple(moves),
                                  terms=terms, payment=payment))

    def event(self, project, kind, reference=None, detail="", *, founder_value=None, investor_value=None):
        self.events.append(Event(project.proposal.project_id, self.quarter, kind, reference, detail,
                                 founder_value, investor_value))

    def service_debt(self, project):
        account_id = project.proposal.cash_account
        for debt in project.debts:
            if debt.schedule.closure is not None:
                continue
            due = advance(debt.schedule, self.quarter - debt.drawn_at, 0, self.cash[account_id])
            debt.schedule = due.state
            moves = (CashMove(account_id, debt.payer, due.payment_ticks),) if due.payment_ticks else ()
            self.post("loan_service", project, moves, payment=due)
            self.event(project, "loan_service", debt.claim_id, str(due.payment_ticks))

    def fund(self, project):
        proposal, stage = project.proposal, project.stage
        milestone = proposal.milestones[stage]
        if milestone.capital_ticks == 0:
            project.started_at = self.quarter
            self.event(project, "retained_project_cash", stage)
            return
        key = (proposal.project_id, stage)
        forecast = next((row for row in self.forecasts[key] if row.known_at <= self.quarter), None)
        if forecast is not None and self.quarter >= forecast.exit_at:
            forecast = None
        choices = []
        for offer in self.offers[key]:
            if not offer.opens <= self.quarter <= offer.expires:
                continue
            if self.cash[offer.payer] < offer.ticks:
                self.event(project, "funding_offer", offer.offer_id, "unfunded_payer")
            elif forecast is None:
                self.event(project, "funding_offer", offer.offer_id, "no_current_forecast")
            else:
                reason, founder, investor, equity, debt = _quote(project, offer, forecast, self.quarter)
                self.event(project, "funding_offer", offer.offer_id, reason,
                           founder_value=founder, investor_value=investor)
                if reason == "feasible":
                    choices.append((-founder, offer.share or Fraction(0), offer.offer_id, offer, equity, debt))
        if not choices:
            self.event(project, "funding_pending", stage)
            return
        _, _, _, offer, equity, debt = min(choices)
        self.post("finance_" + offer.kind, project, (CashMove(offer.payer, proposal.cash_account, offer.ticks),),
                  terms=debt.schedule.terms if debt is not None else None)
        project.equity = equity
        if debt is not None:
            project.debts.append(debt)
        project.started_at = self.quarter
        if project.funded_at is None:
            project.funded_at = self.quarter
        self.event(project, "funding_accepted", offer.offer_id, offer.kind)

    def resource_order(self, kind, amount, budget, payer):
        order = []
        for supply in self.supply.get(self.quarter, ()):
            if supply.kind != kind or payer == supply.supplier:
                continue
            quantity = min(amount, self.unused[supply.supply_id], budget // supply.unit_ticks)
            if quantity:
                order.append((supply, quantity))
                amount -= quantity
                budget -= quantity * supply.unit_ticks
            if not amount:
                break
        return order, amount

    def consume(self, project, order):
        for supply, quantity in order:
            self.unused[supply.supply_id] -= quantity
            self.resources.append(ResourceUse(project.proposal.project_id, self.quarter, supply.supply_id,
                                              supply.kind, quantity, quantity * supply.unit_ticks))

    def research(self, project):
        proposal, stage = project.proposal, project.stage
        milestone = proposal.milestones[stage]
        payer = proposal.cash_account
        for kind, required in sorted(milestone.inputs):
            needed = required - project.progress[kind]
            order, short = self.resource_order(kind, needed, self.cash[payer], payer)
            moves = tuple(CashMove(payer, lot.supplier, quantity * lot.unit_ticks) for lot, quantity in order)
            self.post("research_" + kind, project, moves)
            self.consume(project, order)
            project.progress[kind] += needed - short
        if self.quarter < project.started_at + milestone.quarters or any(
                project.progress[kind] < required for kind, required in milestone.inputs):
            return
        if self.shocks[proposal.project_id, stage] >= milestone.probability:
            project.status = "technical_failure"
            self.event(project, "milestone_failed", stage)
            return
        project.verified.append(self.quarter)
        self.event(project, "milestone_verified", stage)
        project.progress.clear()
        project.started_at = None
        if project.stage == len(proposal.milestones):
            project.technical_at = self.quarter
            project.status = "technical_success"

    def develop(self, project):
        if project.status not in ("pending_entry", "waiting_for_funding", "research"):
            return
        proposal = project.proposal
        if self.quarter < proposal.opens:
            return
        if project.started_at is None:
            remaining = proposal.milestones[project.stage:]
            minimum_time = sum(row.quarters for row in remaining) + len(remaining) - 1
            if self.quarter + minimum_time > proposal.deadline:
                if project.verified:
                    project.status = "abandoned_funding"
                elif self.quarter == proposal.opens:
                    project.status = "obsolete_before_funding"
                else:
                    project.status = "unfunded"
                self.event(project, project.status, project.stage, "insufficient_time_for_remaining_milestones")
                return
            project.status = "waiting_for_funding"
            self.fund(project)
        if project.started_at is not None:
            project.status = "research"
            self.research(project)
        if self.quarter == proposal.deadline and project.status in ("waiting_for_funding", "research"):
            if project.started_at is not None or (project.verified and project.verified[-1] == self.quarter):
                project.status = "expired_research"
            else:
                project.status = "unfunded" if not project.verified else "abandoned_funding"
            self.event(project, project.status, project.stage)

    def deploy(self, order):
        project = self.projects[order.project_id]
        technology = project.proposal.technology
        if project.technical_at is None or project.technical_at >= self.quarter:
            reason = "technology_unavailable"
        elif order.spillover and (project.commercial_at is None
                                  or self.quarter < project.commercial_at + technology.diffusion_lag):
            reason = "diffusion_lag"
        elif order.spillover and order.adopter in (project.proposal.founder, project.rights_owner):
            reason = "not_external_adopter"
        else:
            licence = order.licence_ticks if order.adopter != project.rights_owner else 0
            budget = self.cash[order.adopter] - licence
            if budget < 0:
                self.event(project, "deployment_refused", order.order_id, "unfunded_licence")
                return
            inputs, short = self.resource_order("operation", order.lots, budget, order.adopter)
            if short:
                self.event(project, "deployment_refused", order.order_id, "operations_inputs_or_cash")
                return
            purchases = [CashMove(order.adopter, lot.supplier, quantity * lot.unit_ticks) for lot, quantity in inputs]
            if licence:
                purchases.append(CashMove(order.adopter, project.rights_owner, licence))
            self.post("deployment", project, purchases)
            self.consume(project, inputs)
            self.services.append(Service(order.project_id, self.quarter, order.order_id, order.adopter,
                                         order.spillover, order.lots, order.lots * technology.baseline_service_per_lot,
                                         order.lots * technology.service_per_lot))
            self.event(project, "spillover" if order.spillover else "commercial_use", order.order_id)
            if project.commercial_at is None:
                project.commercial_at = self.quarter
                project.status = "commercialized"
            return
        self.event(project, "deployment_refused", order.order_id, reason)

    def transact_exit(self, bid):
        project = self.projects[bid.project_id]
        if bid.liquidation:
            eligible = project.status in ("unfunded", "abandoned_funding", "expired_research", "technical_failure")
            eligible = eligible and (project.funded_at is not None or any(project.progress.values()) or project.verified)
        else:
            eligible = project.status == "commercialized"
        if not eligible:
            self.event(project, "exit_refused", bid.bid_id, "ineligible_estate")
            return
        if self.cash[bid.buyer] < bid.ticks:
            self.event(project, "exit_refused", bid.bid_id, "unfunded_buyer")
            return
        seller = project.proposal.cash_account
        estate = self.cash[seller] + bid.ticks
        payout = exit_waterfall(estate, project.claims, project.equity)
        creditors = {debt.claim_id: debt.payer for debt in project.debts}
        moves = [CashMove(bid.buyer, seller, bid.ticks)]
        moves.extend(CashMove(seller, creditors[claim], paid) for claim, paid in payout.creditor_cash)
        moves.extend(CashMove(seller, owner, paid) for owner, paid in payout.owner_cash)
        kind = "liquidated" if bid.liquidation else "acquired"
        self.post(kind, project, moves)
        discarded = tuple((debt.claim_id, debt.schedule.accrual_carry_ticks) for debt in project.debts
                          if debt.schedule.accrual_carry_ticks)
        project.debts.clear()
        project.rights_owner = bid.buyer
        project.status = kind
        self.exits.append(Exit(bid.project_id, self.quarter, kind, bid.buyer, bid.ticks, estate, payout, discarded))
        self.event(project, kind, bid.bid_id)

    def run(self, through):
        Period(through)
        for self.quarter in range(through + 1):
            for project in self.projects.values():
                self.service_debt(project)
            for project in self.projects.values():
                self.develop(project)
            for order in self.deployments.get(self.quarter, ()):
                self.deploy(order)
            for bid in self.bids.get(self.quarter, ()):
                self.transact_exit(bid)
        projects = []
        for project in self.projects.values():
            shares = Counter()
            for row in project.equity:
                shares[row.owner] += row.share
            controller = next((owner for owner, share in shares.items() if share > Fraction(1, 2)), None)
            if project.status in ("acquired", "liquidated"):
                controller = None
            projects.append(ProjectResult(project.proposal.project_id, project.status, project.funded_at,
                                          tuple(project.verified), project.technical_at, project.commercial_at,
                                          project.rights_owner, project.equity, project.claims, controller))
        return Result(self.unit, tuple(sorted(self.opening.items())), tuple(sorted(self.cash.items())),
                      tuple(projects), tuple(self.journal), tuple(self.events), tuple(self.resources),
                      tuple(sorted(self.unused.items())), tuple(self.services), tuple(self.exits))


def replay(unit: Unit, opening, proposals: tuple[Proposal, ...], shocks, *, through: int,
           offers: tuple[Offer, ...] = (), forecasts: tuple[Forecast, ...] = (), supply: tuple[Supply, ...] = (),
           deployments: tuple[Deployment, ...] = (), bids: tuple[Bid, ...] = ()) -> Result:
    """Replay a shared, precommitted project roster and dated market inputs through quarter `through`."""
    for rows, kind in ((proposals, Proposal), (offers, Offer), (forecasts, Forecast), (supply, Supply),
                       (deployments, Deployment), (bids, Bid)):
        require(type(rows) is tuple and all(isinstance(row, kind) for row in rows), "invalid immutable input tape")
    return _Pipeline(unit, opening, proposals, shocks, offers, forecasts, supply, deployments, bids).run(through)
