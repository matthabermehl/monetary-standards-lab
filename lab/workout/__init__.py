"""Synthetic quarterly workout, collateral disposition and claim reconciliation."""

from dataclasses import dataclass, replace
from fractions import Fraction

from lab.contracts import LoanState, Payment, advance


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"invalid {name}")


@dataclass(frozen=True, slots=True)
class Rule:
    missed_quarters: int = 2
    sale_delay: int = 1
    recourse_quarters: int = 0
    recourse_share: Fraction = Fraction(0)

    def __post_init__(self):
        _integer(self.missed_quarters, "missed-quarter threshold", 1)
        _integer(self.sale_delay, "sale delay", 1)
        _integer(self.recourse_quarters, "recourse term")
        if (type(self.recourse_share) is not Fraction or not 0 <= self.recourse_share <= 1
                or bool(self.recourse_quarters) != bool(self.recourse_share)):
            raise ValueError("recourse requires a positive term and a cap share in (0, 1]")


@dataclass(frozen=True, slots=True)
class Arrear:
    due_quarter: int
    ticks: Fraction


@dataclass(frozen=True, slots=True)
class Servicing:
    loan: LoanState
    arrears: tuple[Arrear, ...] = ()
    consecutive_misses: int = 0
    status: str = "current"


@dataclass(frozen=True, slots=True)
class ServiceResult:
    state: Servicing
    payment: Payment
    rule: Rule


def service(state: Servicing, quarter: int, earnings_ticks: int, available_ticks: int,
            *, rule: Rule) -> ServiceResult:
    """Service from cleared cash via D01 and age the published arrears memo FIFO."""
    if state.status not in ("current", "delinquent", "cured"):
        raise ValueError("servicing has ended")
    old_memo = state.loan.arrears_ticks + state.loan.arrears_carry_ticks
    if sum(arrear.ticks for arrear in state.arrears) != old_memo:
        raise ValueError("dated arrears do not reconcile to the opening memo")
    payment = advance(state.loan, quarter, earnings_ticks, available_ticks)
    remaining = payment.arrears_memo_ticks + payment.state.arrears_carry_ticks
    amount_paid = Fraction(payment.payment_ticks)
    dated = []
    for arrear in state.arrears:
        due = arrear.ticks * (1 + state.loan.terms.rate)
        applied = min(due, amount_paid)
        amount_paid -= applied
        aged = min(due - applied, remaining)
        if aged:
            dated.append(Arrear(arrear.due_quarter, aged))
            remaining -= aged
    if remaining:
        dated.append(Arrear(quarter, remaining))
    missed = state.consecutive_misses + 1 if dated else 0
    if payment.state.closure:
        status = payment.state.closure
    elif missed >= rule.missed_quarters:
        status = "default"
    elif dated:
        status = "delinquent"
    else:
        status = "cured" if state.arrears else "current"
    return ServiceResult(Servicing(payment.state, tuple(dated), missed, status), payment, rule)


@dataclass(frozen=True, slots=True)
class Claim:
    claim_id: int
    creditor_id: int
    balance_ticks: int
    allowance_ticks: int = 0
    lien_rank: int | None = None

    def __post_init__(self):
        _integer(self.claim_id, "claim ID", 1)
        _integer(self.creditor_id, "creditor ID", 1)
        _integer(self.balance_ticks, "claim balance")
        _integer(self.allowance_ticks, "loss allowance")
        if self.allowance_ticks > self.balance_ticks:
            raise ValueError("allowance cannot exceed gross balance")
        if self.lien_rank is not None:
            _integer(self.lien_rank, "lien rank", 1)


@dataclass(frozen=True, slots=True)
class Estate:
    rule: Rule
    borrower_id: int
    asset_id: int
    opened_at: int
    cause: str
    arrears_at_entry: tuple[Arrear, ...]
    terminal_rounding_ticks: Fraction
    quarter: int
    claims: tuple[Claim, ...]
    title_holder: int | str = "estate"
    displaced_at: int | None = None
    status: str = "listed"

    @property
    def borrower_housing_service(self) -> int:
        """One unit of original housing service until title clears at sale."""
        return int(self.displaced_at is None)


def open_estate(entry: ServiceResult, *, rule: Rule, borrower_id: int, asset_id: int,
                claim_id: int, creditor_id: int, allowance_ticks: int = 0,
                other_claims: tuple[Claim, ...] = ()) -> Estate:
    """Transfer the D01 gross unpaid balance and separate allowance into workout."""
    _integer(borrower_id, "borrower ID", 1)
    _integer(asset_id, "asset ID", 1)
    loan = entry.state.loan
    if (entry.state.status not in ("default", "expiry") or loan.balance_ticks <= 0
            or entry.payment.loss_ticks or loan != entry.payment.state):
        raise ValueError("estate requires a default or expiry with gross unpaid debt")
    if rule != entry.rule:
        raise ValueError("estate rule must match the servicing decision")
    primary = Claim(claim_id, creditor_id, loan.balance_ticks, allowance_ticks, 1)
    claims = tuple(sorted((primary, *other_claims), key=lambda claim: claim.claim_id))
    if any(claim.creditor_id == borrower_id for claim in claims):
        raise ValueError("estate cannot admit a self-claim")
    if len({claim.claim_id for claim in claims}) != len(claims):
        raise ValueError("duplicate estate claim")
    return Estate(rule, borrower_id, asset_id, loan.quarter, entry.state.status, entry.state.arrears,
                  entry.payment.terminal_rounding_ticks + loan.accrual_carry_ticks, loan.quarter, claims)


@dataclass(frozen=True, slots=True)
class Offer:
    offer_id: int
    asset_id: int
    buyer_id: int
    issued_at: int
    expires_at: int
    price_ticks: int
    funded_ticks: int

    def __post_init__(self):
        for value in (self.offer_id, self.asset_id, self.buyer_id, self.price_ticks):
            _integer(value, "offer identifier or price", 1)
        _integer(self.issued_at, "offer issue quarter")
        _integer(self.expires_at, "offer expiry quarter", self.issued_at)
        _integer(self.funded_ticks, "funded offer amount")


@dataclass(frozen=True, slots=True)
class ClaimMovement:
    before: Claim
    after: Claim
    paid_ticks: int
    loss_ticks: int
    allowance_used_ticks: int
    allowance_released_ticks: int

    @property
    def incremental_loss_ticks(self) -> int:
        return self.loss_ticks - self.allowance_used_ticks - self.allowance_released_ticks


def _allocate(claims: tuple[Claim, ...], cash: int) -> dict[int, int]:
    """Allocate one rank pro rata, giving spare ticks by remainder then claim ID."""
    total = sum(claim.balance_ticks for claim in claims)
    if total <= cash:
        return {claim.claim_id: claim.balance_ticks for claim in claims}
    quotients = [(divmod(cash * claim.balance_ticks, total), claim.claim_id) for claim in claims]
    paid = {claim_id: quotient for (quotient, _), claim_id in quotients}
    spare = cash - sum(paid.values())
    ranked = sorted(quotients, key=lambda item: (-item[0][1], item[1]))
    for _, claim_id in ranked[:spare]:
        paid[claim_id] += 1
    return paid


def _reduce(claims: tuple[Claim, ...], paid: dict[int, int],
            *, discharge: bool) -> tuple[ClaimMovement, ...]:
    movements = []
    for claim in claims:
        cash = paid[claim.claim_id]
        unpaid = claim.balance_ticks - cash
        loss = unpaid if discharge else 0
        balance = unpaid - loss
        allowance_used = min(claim.allowance_ticks, loss)
        allowance = min(claim.allowance_ticks - allowance_used, balance)
        released = claim.allowance_ticks - allowance_used - allowance
        closing = replace(claim, balance_ticks=balance, allowance_ticks=allowance)
        movements.append(ClaimMovement(claim, closing, cash, loss, allowance_used, released))
    return tuple(movements)


@dataclass(frozen=True, slots=True)
class AuctionResult:
    estate: Estate
    reason: str
    winner: Offer | None = None
    sale_ticks: int = 0
    cost_ticks: int = 0
    owner_surplus_ticks: int = 0
    movements: tuple[ClaimMovement, ...] = ()


def auction(estate: Estate, quarter: int, offers: tuple[Offer, ...], *, reserve_ticks: int,
            cost_ticks: int) -> AuctionResult:
    """Clear the highest currently funded qualifying bid or keep the estate open."""
    if estate.status != "listed":
        raise ValueError("estate is unavailable for auction")
    _integer(quarter, "next quarter", estate.quarter + 1)
    if quarter != estate.quarter + 1:
        raise ValueError("auction must evaluate each successive quarter")
    _integer(reserve_ticks, "sale reserve")
    _integer(cost_ticks, "sale cost")
    if len({offer.offer_id for offer in offers}) != len(offers):
        raise ValueError("duplicate auction offer")
    estate = replace(estate, quarter=quarter)
    if quarter < estate.opened_at + estate.rule.sale_delay:
        return AuctionResult(estate, "waiting")
    eligible = [offer for offer in offers
                if offer.asset_id == estate.asset_id and offer.buyer_id != estate.borrower_id
                and offer.issued_at <= quarter <= offer.expires_at
                and max(reserve_ticks, cost_ticks) <= offer.price_ticks <= offer.funded_ticks]
    if not eligible:
        return AuctionResult(estate, "unsold")
    winner = min(eligible, key=lambda offer: (-offer.price_ticks, offer.offer_id))
    surplus = winner.price_ticks - cost_ticks
    paid = {}
    ranks = sorted({claim.lien_rank for claim in estate.claims if claim.lien_rank is not None})
    for rank in (*ranks, None):
        at_rank = tuple(claim for claim in estate.claims if claim.lien_rank == rank)
        allocation = _allocate(at_rank, surplus)
        surplus -= sum(allocation.values())
        paid.update(allocation)
    movements = _reduce(estate.claims, paid, discharge=estate.rule.recourse_quarters == 0)
    claims = tuple(movement.after for movement in movements)
    sold = replace(estate, claims=claims, title_holder=winner.buyer_id, displaced_at=quarter,
                   status="recourse" if any(claim.balance_ticks for claim in claims) else "closed")
    return AuctionResult(sold, "sold", winner, winner.price_ticks, cost_ticks, surplus, movements)


@dataclass(frozen=True, slots=True)
class RecourseResult:
    estate: Estate
    movements: tuple[ClaimMovement, ...]

    @property
    def collected_ticks(self) -> int:
        return sum(movement.paid_ticks for movement in self.movements)


def collect_recourse(estate: Estate, quarter: int, earnings_ticks: int,
                     protected_ticks: int, cleared_ticks: int) -> RecourseResult:
    """Collect from later cleared earnings above protection and discharge at expiry."""
    if estate.status != "recourse" or estate.displaced_at is None:
        raise ValueError("no live recourse deficiency")
    _integer(quarter, "next quarter", estate.quarter + 1)
    if quarter != estate.quarter + 1:
        raise ValueError("recourse must evaluate each successive quarter")
    for amount in (earnings_ticks, protected_ticks, cleared_ticks):
        _integer(amount, "recourse cash input")
    unprotected = max(0, min(earnings_ticks, cleared_ticks) - protected_ticks)
    collectible = int(estate.rule.recourse_share * unprotected)
    paid = _allocate(estate.claims, collectible)
    expires = quarter == estate.displaced_at + estate.rule.recourse_quarters
    movements = _reduce(estate.claims, paid, discharge=expires)
    claims = tuple(movement.after for movement in movements)
    return RecourseResult(replace(estate, quarter=quarter, claims=claims,
                                  status="recourse" if any(claim.balance_ticks for claim in claims)
                                  else "closed"), movements)
