"""Lagged fertility response for stable longevity and zero migration."""

from math import isfinite

from studies.grid.demography import ADULT_SURVIVAL, _population

from .population import Population, from_mass


AGE_COUNT = 85
OPENING_COHORTS = (1.0,) * 20 + (ADULT_SURVIVAL,) * (AGE_COUNT - 20)
OPENING_MASS = _population(OPENING_COHORTS)


def opening_cohorts() -> tuple[float, ...]:
    """Start with the original demographic grid's masses for ages 0 through 84."""
    return OPENING_COHORTS


def _validate_cohorts(cohorts: tuple[float, ...]) -> None:
    if (not isinstance(cohorts, tuple) or len(cohorts) != AGE_COUNT
            or any(not isfinite(mass) or mass < 0 for mass in cohorts)):
        raise ValueError("expected 85 nonnegative finite cohort masses")


def transition(cohorts: tuple[float, ...], fertility: float, missing: int,
               required: int) -> tuple[float, ...]:
    """Age one year and compute births using the just-completed year's service gap."""
    _validate_cohorts(cohorts)
    if type(fertility) not in (float, int) or not isfinite(fertility) or fertility < 0:
        raise ValueError("expected nonnegative finite fertility")
    if type(missing) is not int or type(required) is not int or not 0 <= missing <= required:
        raise ValueError("invalid annual essential goods shortfall")
    aged = [0.0, *cohorts[:-1]]
    aged[20] *= ADULT_SURVIVAL
    births = fertility * 0.5 * sum(aged[20:40]) / 20
    response = (required - missing) / required if required else 1.0
    aged[0] = births * response
    return tuple(aged)


def snapshot(cohorts: tuple[float, ...]) -> Population:
    """Convert the current cohort state into the shared economic inputs."""
    _validate_cohorts(cohorts)
    return from_mass(_population(cohorts), OPENING_MASS)
