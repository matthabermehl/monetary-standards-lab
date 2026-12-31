"""Compare lagged U.S. demand, trade prices, and Canadian real purchasing power."""
from dataclasses import dataclass, replace
from math import exp, log, sqrt
from statistics import fmean

import numpy as np

from .foreign_data import DATES

TRAINING_END = 67      # 2013 Q4
DEVELOPMENT = range(72, 91)
INVESTMENT_DEMAND = (("gdp_index", 2, 4), ("terms", 2, 4))
DEMAND = {
    "gdp": ("GDPC1",),
    "imports": ("GDPC1", "IMPGSC1"),
    "components": ("GDPC1", "IMPGSC1", "Y033RA3Q086SBEA"),
}


def growth(panel, key, end, length=4):
    return log(panel[key][DATES[end]]/panel[key][DATES[end-length]])


@dataclass(frozen=True, slots=True)
class Fit:
    intercept: float
    coefficients: tuple[float, ...]

    def predict(self, values):
        return self.intercept + sum(beta * value for beta, value in zip(self.coefficients, values, strict=True))


def estimate(panel, target, features):
    """Pick coefficients on training observations with a two-quarter reference lag.

    Features are (series, lag, growth interval) in quarters. The lag is a
    conservative observation window on revised data, not a vintage reconstruction.
    """
    start = max([4, *(lag + duration for _, lag, duration in features)])

    def inputs(t):
        return tuple(growth(panel, key, t - lag, duration) for key, lag, duration in features)

    observations = range(start, TRAINING_END+1)
    design = np.asarray([(1., *inputs(t)) for t in observations])
    outcomes = np.asarray([growth(panel, target, t) for t in observations])
    coefficients, _, rank, _ = np.linalg.lstsq(design, outcomes, rcond=None)
    if rank != design.shape[1] or not np.all(np.isfinite(coefficients)):
        raise ValueError("foreign transmission coefficients are unidentified")
    return Fit(float(coefficients[0]), tuple(map(float, coefficients[1:])))


def demand_features(specification):
    # Retain FX as a control in the empirical regression, rather than counting
    # it a second time when feeding the demand part into the trade mechanism.
    return tuple((key, 2, 4) for key in (*DEMAND[specification], "cad_per_usd"))


def demand_part(panel, specification):
    """Return the fitted U.S. contribution, centred on the training calendar."""
    features = demand_features(specification)
    coefficients = estimate(panel, "exports_ca", features).coefficients[:-1]
    means = tuple(fmean(growth(panel, key, t-2) for t in range(6, TRAINING_END+1))
                  for key in DEMAND[specification])

    def signal(i):
        if i < 4:
            return 1.
        return exp(sum(beta*(growth(panel, key, i)-center)
                       for key, beta, center in zip(DEMAND[specification], coefficients, means, strict=True)))
    return signal


def usd_import_price(panel, index):
    """Implied U.S. dollar price from Canada's CAD import deflator and CAD/USD."""
    q = DATES[index]
    return panel["imports_nominal_ca"][q]/panel["imports_ca"][q]/panel["cad_per_usd"][q]


def prepare(case, foreign_panel, *, specification, available_through=None, border_prices=False, investment_income=False):
    """Replace trade and commercial demand inputs in the existing fiscal engine.

    The caller still owns the information boundaries for all pre-existing
    signals. The ceiling applies to every amended signal, never to its targets.
    The training fit must precede any forecast whose information ceiling is set.
    """
    if available_through is not None and (
            type(available_through) is not int or not TRAINING_END <= available_through < len(DATES)):
        raise ValueError("foreign input ceiling must follow training and precede evaluation")
    if specification == "legacy" and not border_prices and not investment_income:
        return case
    if len(case.policy.signals) >= len(DATES):
        raise ValueError("foreign signal calendar extends beyond development")
    demand = None if specification == "legacy" else demand_part(foreign_panel, specification)
    base_price = usd_import_price(foreign_panel, 0) if border_prices else None
    if investment_income:
        response = estimate(foreign_panel, "investment_ca", INVESTMENT_DEMAND).coefficients[-1]
        center = fmean(growth(foreign_panel, "terms", t-2) for t in range(6, TRAINING_END+1))
    updated, projects = [], []
    for prior_index, (signal, project) in enumerate(zip(case.policy.signals, case.signals, strict=True)):
        # A transition into quarter t uses the t−2 reference observation.
        reference = max(0, prior_index - 1)
        if available_through is not None:
            reference = min(reference, available_through)
        updated.append(replace(
            signal,
            foreign_demand=signal.foreign_demand if demand is None else demand(reference),
            import_prices=signal.import_prices if base_price is None else usd_import_price(foreign_panel, reference)/base_price,
        ))
        if investment_income and reference >= 4:
            # Convert the fitted annual association to a quarterly multiplier.
            # This changes new business expansion, before approval and credit.
            shock = (growth(foreign_panel, "terms", reference) - center)/4
            project = replace(project, demand=project.demand*exp(response*shock))
        projects.append(project)
    return replace(case, signals=tuple(projects), policy=replace(case.policy, signals=tuple(updated)))


def quarter_change(panel, name, index):
    q, previous = DATES[index], DATES[index-1]
    return 100 * (panel[name][q]/panel[name][previous] - 1)


def income_bridge(panel):
    """Compare production, trading gains, and national income on matched quarters."""
    levels = ("gdp_index", "gdi_index", "gni_index", "terms")
    rows = {}
    for index in range(1, len(DATES)):
        changes = {name: quarter_change(panel, name, index) for name in levels}
        rows[DATES[index]] = {
            **changes,
            "gdi_less_gdp": changes["gdi_index"] - changes["gdp_index"],
            "gni_less_gdi": changes["gni_index"] - changes["gdi_index"],
            "terms_contribution": panel["terms_contribution"][DATES[index]],
        }
    return rows


def interval(panel, first, last):
    return {name: 100 * (panel[name][last]/panel[name][first]-1)
            for name in ("gdp_index", "gdi_index", "gni_index", "terms", "investment_ca", "imports_ca")}


def score(panel, target, features):
    fit = estimate(panel, target, features)
    errors = [
        100*(fit.predict(tuple(growth(panel, key, t - lag, n) for key, lag, n in features))
             - growth(panel, target, t))
        for t in DEVELOPMENT
    ]
    return dict(n=len(errors), rmse=sqrt(fmean(e*e for e in errors)), bias=fmean(errors),
                intercept=fit.intercept,
                coefficients={key: b for (key, _, _), b in zip(features, fit.coefficients, strict=True)})


def empirical(panel):
    # All variants, including weaker alternatives, are reported on the same
    # dates. GDP and terms of trade are lagged at the same reference clock.
    investment = (("gdp_index", 2, 4),)
    bridge = income_bridge(panel)
    return {
        "units": "quarter-on-quarter percentages, regressions in year-on-year log percentage points",
        "revised_income": {
            "2014Q2_to_2016Q2": interval(panel, "2014Q2", "2016Q2"),
            "2015Q1": bridge["2015Q1"],
            "2015Q2": bridge["2015Q2"],
            "2015Q1_to_2019Q3_mean": {key: fmean(bridge[DATES[i]][key] for i in DEVELOPMENT)
                                     for key in bridge["2015Q1"]},
        },
        "export_regressions": {spec: score(panel, "exports_ca", demand_features(spec)) for spec in DEMAND},
        "investment_regressions": {
            "gdp": score(panel, "investment_ca", investment),
            "gdp_plus_terms": score(panel, "investment_ca", INVESTMENT_DEMAND),
            "gni": score(panel, "investment_ca", (("gni_index", 2, 4),)),
        },
    }
