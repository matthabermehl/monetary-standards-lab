"""Independent, dated EI and payroll-tax responses around the public planner."""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from math import exp, isfinite, log
from statistics import fmean

from studies.fit.labour.supply import quarter
from studies.fit.public import services


@dataclass(frozen=True, slots=True)
class EIResponse:
    sensitivity: float
    intercept: float
    minimum_deterioration: float
    maximum_deterioration: float
    observations: int
    first_period: str
    last_period: str
    r_squared: float
    training_sha256: str

    def __post_init__(self):
        if (not all(isfinite(x) for x in (self.sensitivity, self.intercept,
                self.minimum_deterioration, self.maximum_deterioration, self.r_squared))
                or self.sensitivity < 0 or self.minimum_deterioration > 0
                or self.maximum_deterioration < 0 or self.observations < 3):
            raise ValueError("invalid EI response fit")

    def multiplier_bps(self, deterioration_bps):
        """Hold the zero signal at one; do not extrapolate training support."""
        if type(deterioration_bps) is not int:
            raise ValueError("EI deterioration must be integer basis points")
        x = min(self.maximum_deterioration,
                max(self.minimum_deterioration, deterioration_bps / services.BPS))
        return round(services.BPS * exp(self.sensitivity * x))


def _positive(value):
    value = float(value)
    if not isfinite(value) or value <= 0:
        raise ValueError("EI fit requires positive finite observations")
    return value


def deterioration_bps(employment_now, population_now, employment_year_ago, population_year_ago):
    """Signed log decline in employment per person; caller supplies dated lags."""
    e, p, old_e, old_p = map(_positive, (
        employment_now, population_now, employment_year_ago, population_year_ago))
    return round(services.BPS * log((old_e / old_p) / (e / p)))


def _observation(series, stamp):
    # Government source caches use YYYY-Qn; labour inputs use YYYYQn.
    return series[stamp] if stamp in series else series[stamp.replace("Q", "-Q")]


def estimate(ei_quarterly, nominal_quarterly, employment_quarterly, population_quarterly):
    """OLS log(EI/GDP) on prior-quarter annual employment/person deterioration.

    Fit 1998Q2--2013Q4, requiring lagged 1997Q1 onward. Explicit lookup of
    this fixed training window ensures appended later observations cannot fit it.
    """
    rows = []
    for t in range(5, 68):
        stamp, lag, previous = quarter(t), quarter(t-1), quarter(t-5)
        ei, nominal = map(_positive, (_observation(ei_quarterly, stamp), _observation(nominal_quarterly, stamp)))
        e, p, old_e, old_p = map(_positive, (
            _observation(employment_quarterly, lag), _observation(population_quarterly, lag),
            _observation(employment_quarterly, previous), _observation(population_quarterly, previous)))
        rows.append((stamp, log((old_e / old_p) / (e / p)), log(ei / nominal)))
    xbar, ybar = (fmean(row[i] for row in rows) for i in (1, 2))
    ssx = sum((x-xbar)**2 for _, x, _ in rows)
    if not ssx:
        raise ValueError("no employment deterioration variation in EI training")
    slope = sum((x-xbar)*(y-ybar) for _, x, y in rows) / ssx
    if slope < 0:
        raise ValueError("training EI sensitivity has unexpected negative sign")
    intercept = ybar-slope*xbar
    ssy = sum((y-ybar)**2 for _, _, y in rows)
    rss = sum((y-intercept-slope*x)**2 for _, x, y in rows)
    signature = sha256(json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return EIResponse(slope, intercept, min(0., min(x for _, x, _ in rows)),
                      max(0., max(x for _, x, _ in rows)), len(rows), rows[0][0], rows[-1][0],
                      1-rss/ssy if ssy else 0., signature)


def plan(prior, *, response=None, ei_deterioration_bps=None, ei_response=True,
         tax_response=True, ei_mode="labour", **inputs):
    """Replace only EI and market payroll tax; preserve the public-service plan.

    Switches suppress responses, not baseline benefits or tax bases. Public
    withholding, pensions, children, nonlabour taxes and allocation stay intact.
    """
    if ei_mode not in ("labour", "slack"):
        raise ValueError("unknown EI response mode")
    if type(ei_response) is not bool or type(tax_response) is not bool:
        raise ValueError("program response switches must be booleans")
    result = services.plan(prior, **inputs)
    if ei_response and ei_mode == "labour":
        if response is None:
            raise ValueError("labour EI response requires training fit")
        multiplier = response.multiplier_bps(ei_deterioration_bps)
    elif ei_response:
        multiplier = max(5000, min(30000, services.BPS-5*inputs["activity_bps"]))
    else:
        multiplier = services.BPS
    basis = prior.basis
    ei = services._divide(basis.transfers.ei_ticks * result.population * result.wage * multiplier,
                          services.POPULATION_UNIT * basis.wage * services.BPS)
    tax = result.business_tax_ticks
    if not tax_response:
        tax_rate = max(3000, min(3600, basis.rules.tax_rate_bps))
        tax = inputs["business_payroll"] * tax_rate // services.BPS
    return replace(result, transfers=replace(result.transfers, ei_ticks=ei), business_tax_ticks=tax)
