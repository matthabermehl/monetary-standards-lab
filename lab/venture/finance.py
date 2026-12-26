"""Exact venture ownership and creditor-first exit accounts."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.pool import prorate


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def whole(value, minimum=0):
    return type(value) is int and value >= minimum


def exact(value):
    return type(value) in (int, Fraction)


def account(value):
    return type(value) is str and bool(value.strip())


@dataclass(frozen=True, slots=True)
class Equity:
    lot_id: int
    owner: str
    share: Fraction
    invested_ticks: int = 0
    preferred: bool = False

    def __post_init__(self):
        require(whole(self.lot_id) and account(self.owner) and exact(self.share) and 0 < self.share <= 1
                and whole(self.invested_ticks) and type(self.preferred) is bool, "invalid equity lot")
        require(not self.preferred or self.invested_ticks > 0, "preferred capital must be positive")


@dataclass(frozen=True, slots=True)
class Claim:
    claim_id: int
    creditor: str
    face_ticks: int

    def __post_init__(self):
        require(whole(self.claim_id, 1) and account(self.creditor) and whole(self.face_ticks), "invalid claim")


@dataclass(frozen=True, slots=True)
class Waterfall:
    creditor_cash: tuple[tuple[int, int], ...]
    creditor_loss: tuple[tuple[int, int], ...]
    owner_cash: tuple[tuple[str, int], ...]
    equity_cash: tuple[tuple[int, int], ...]


def _validate_equity(rows):
    require(len({row.lot_id for row in rows}) == len(rows) and sum(row.share for row in rows) == 1,
            "equity shares must sum to one with unique lots")
    require(sum(row.preferred for row in rows) <= 1, "at most one preferred lot")


def issue_equity(rows, lot_id, owner, invested_ticks, share, *, preferred=False):
    """Issue the new post-money fraction and dilute all prior shares proportionally."""
    _validate_equity(rows)
    require(exact(share) and 0 < share < 1 and whole(invested_ticks, 1), "invalid new equity terms")
    issued = Equity(lot_id, owner, Fraction(share), invested_ticks, preferred)
    after = tuple(sorted((*(replace(row, share=row.share * (1 - share)) for row in rows), issued),
                         key=lambda row: row.lot_id))
    _validate_equity(after)
    return after


def exit_waterfall(cash_ticks, claims, equity):
    """Pay debt pro rata first, then common and one optional 1x nonparticipating lot."""
    require(whole(cash_ticks), "settlement cash must use integer ticks")
    require(len({row.claim_id for row in claims}) == len(claims), "duplicate creditor claim")
    _validate_equity(equity)
    faces = {row.claim_id: row.face_ticks for row in claims}
    debt_paid = prorate(min(cash_ticks, sum(faces.values())), faces)
    residual = cash_ticks - sum(debt_paid.values())
    preferred = next((row for row in equity if row.preferred), None)
    weights = {row.lot_id: row.share for row in equity}
    by_lot = Counter()
    if preferred:
        redemption = min(residual, preferred.invested_ticks)
        if redemption > residual * preferred.share:
            by_lot[preferred.lot_id] = redemption
            del weights[preferred.lot_id]
            residual -= redemption
    by_lot.update(prorate(residual, weights))
    by_owner = Counter()
    for row in equity:
        by_owner[row.owner] += by_lot[row.lot_id]
    return Waterfall(tuple(sorted(debt_paid.items())),
                     tuple(sorted((claim, face - debt_paid.get(claim, 0)) for claim, face in faces.items()
                                  if face > debt_paid.get(claim, 0))),
                     tuple(sorted((owner, ticks) for owner, ticks in by_owner.items() if ticks)),
                     tuple(sorted((lot, ticks) for lot, ticks in by_lot.items() if ticks)))
