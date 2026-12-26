"""Arithmetic for the A01 worked example."""

from fractions import Fraction


def freeze(households):
    """Select the research cohort from opening facts known before underwriting."""
    return tuple(sorted(
        (row["id"], row["people"])
        for row in households
        if row["aspiring_owner_occupier"] and row["has_financing_need"]
    ))


def access(cohort, outcomes):
    """Count funded needs among all opening needs."""
    if set(outcomes) != {household for household, _ in cohort}:
        raise ValueError("Outcome records must cover the frozen cohort")
    return sum(status == "settled" for status in outcomes.values()), len(cohort)


def allocate(cash, protected, claims):
    """Apply the fixture's declared ranks using exact pro rata arithmetic."""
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
