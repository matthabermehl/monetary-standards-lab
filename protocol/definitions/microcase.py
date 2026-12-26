"""Arithmetic for the A01 worked example."""

from fractions import Fraction


def freeze(households):
    """Select the research cohort from opening facts known before underwriting."""
    households = tuple(households)
    if len({row["id"] for row in households}) != len(households):
        raise ValueError("duplicate household ID")
    return tuple(sorted(
        (row["id"], row["people"])
        for row in households
        if row["aspiring_owner_occupier"] and row["has_financing_need"]
        and not row["previous_mortgage_for_focal_transaction"]
    ))


def access(cohort, outcomes):
    """Count funded needs among all opening needs."""
    households = {household for household, _ in cohort}
    if len(households) != len(cohort):
        raise ValueError("duplicate household ID in frozen cohort")
    if set(outcomes) != households:
        raise ValueError("Outcome records must cover the frozen cohort")
    if any(status not in ("settled", "declined") for status in outcomes.values()):
        raise ValueError("unrecognized outcome in the worked example")
    return sum(status == "settled" for status in outcomes.values()), len(cohort)


def allocate(cash, protected, claims):
    """Apply the fixture's declared ranks using exact pro rata arithmetic."""
    claims = tuple(claims)
    if len({claim["id"] for claim in claims}) != len(claims):
        raise ValueError("duplicate claim ID")
    available = max(0, cash - protected)
    paid = {}
    for rank in sorted({claim["rank"] for claim in claims}):
        group = [claim for claim in claims if claim["rank"] == rank]
        due = sum(claim["due_ticks"] for claim in group)
        budget = min(due, available)
        for claim in group:
            share = Fraction(claim["due_ticks"], due) if due else 0
            paid[claim["id"]] = budget * share
        available -= budget
    return paid, cash - sum(paid.values())
