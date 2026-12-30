"""Map pre-2014 two-year Canadian business expectations to one-quarter beliefs."""

import argparse
from dataclasses import asdict, dataclass, replace
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from studies.fit.adaptive import beliefs
from studies.fit.continuity import survey as continuity
from studies.fit.continuity.survey import update_belief as update_belief


SURVEY_HORIZON = 8
CRISIS_FIRST = "2008-07-01"
CRISIS_LAST = "2009-10-01"


@dataclass(frozen=True, slots=True)
class Fit:
    gain: float
    credibility: float
    fixed_credibility: float
    persistence: float
    location_pp: float
    dispersion_pp: float
    loss: float
    quarters: int


@dataclass(frozen=True, slots=True)
class Calibration:
    fit: Fit
    constant: Fit
    profile: tuple[Fit, ...]
    extra_lag: Fit
    without_crisis: Fit
    extra_lag_without_crisis: Fit
    constant_without_crisis: Fit


def persistence(survey_weight: float, *, gain: float, horizon: int = SURVEY_HORIZON,
                terminal: bool = False) -> float:
    """Recover the next-quarter response under the no-new-shock EWMA path."""
    if not isfinite(survey_weight) or not 0 <= survey_weight <= 1:
        raise ValueError("survey weight must be in [0, 1]")
    if type(horizon) is not int or horizon < 1:
        raise ValueError("horizon must be a positive integer")
    if not isfinite(gain) or not 0 <= gain <= 1:
        raise ValueError("gain must be in [0, 1]")
    if survey_weight in (0., 1.) or horizon == 1 or gain == 0:
        return survey_weight

    lower, upper = 0., 1.
    for _ in range(54):
        mid = (lower + upper) / 2
        decay = 1 - gain * (1 - mid)
        projected = (mid * decay ** (horizon - 1) if terminal else
                     mid * fmean(decay ** offset for offset in range(horizon)))
        if projected < survey_weight:
            lower = mid
        else:
            upper = mid
    return (lower + upper) / 2


def opening_belief(anchor: float, fit: Fit, *, fixed_weight: bool = False) -> beliefs.Belief:
    """Open at the policy prior with the chosen weight and no CPI experience."""
    credibility = fit.fixed_credibility if fixed_weight else fit.credibility
    return replace(beliefs.initial(anchor), credibility=credibility)


def _transport(fit, quarters):
    rho = persistence(1 - fit.credibility, gain=fit.gain)
    return Fit(fit.gain, 1 - rho, fit.credibility, rho,
               fit.location_pp, fit.dispersion_pp, fit.loss, quarters)


def _samples(shares, learning, *, extra_lag):
    if extra_lag:
        # In the dated EWMA series the normal t key already uses CPI through t-1.
        learning = tuple((day, value)
                         for (_, value), (day, _) in zip(learning[:-1], learning[1:], strict=True))
    return [(day, (value, shares[day])) for day, value in learning if day in shares]


def _scores(samples, *, omit_crisis):
    return [pair for day, pair in samples if not omit_crisis or not CRISIS_FIRST <= day <= CRISIS_LAST]


def _profile_point(gain, samples):
    return _transport(continuity._fit_profile_point(gain, samples), len(samples))


def calibrate_from_capture(folder: Path) -> Calibration:
    """Fit a dated EWMA, then transport the two-year response to one quarter."""
    shares, monthly = continuity._replay(Path(folder))
    profile, extra_lag, without_crisis, lag_without_crisis = [], [], [], []
    for i in range(1, 21):
        gain = i / 20
        learning = tuple(continuity._learning_series(monthly, gain))
        current = _samples(shares, learning, extra_lag=False)
        delayed = _samples(shares, learning, extra_lag=True)
        profile.append(_profile_point(gain, _scores(current, omit_crisis=False)))
        extra_lag.append(_profile_point(gain, _scores(delayed, omit_crisis=False)))
        without_crisis.append(_profile_point(gain, _scores(current, omit_crisis=True)))
        lag_without_crisis.append(_profile_point(gain, _scores(delayed, omit_crisis=True)))

    unconditional = [(day, (0., observed)) for day, observed in shares.items()]
    constant = _scores(unconditional, omit_crisis=False)
    constant_without_crisis = _scores(unconditional, omit_crisis=True)
    return Calibration(
        fit=min(profile, key=lambda row: row.loss),
        constant=_transport(continuity._fit_profile_point(0., constant, weight_upper=0.), len(constant)),
        profile=tuple(profile),
        extra_lag=min(extra_lag, key=lambda row: row.loss),
        without_crisis=min(without_crisis, key=lambda row: row.loss),
        extra_lag_without_crisis=min(lag_without_crisis, key=lambda row: row.loss),
        constant_without_crisis=_transport(
            continuity._fit_profile_point(0., constant_without_crisis, weight_upper=0.),
            len(constant_without_crisis),
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    print(json.dumps(asdict(calibrate_from_capture(args.capture)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
