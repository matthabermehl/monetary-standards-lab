"""Pre-2014 Canadian survey calibration for an illustrative inflation belief rule."""
import argparse
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from math import exp, expm1, isfinite, log
from pathlib import Path
from statistics import fmean
import subprocess

from studies.fit.adaptive.beliefs import Belief
from studies.fit.labour.wds import outside_repository


LABELS = {
    "BELOW1": "Below 1 per cent (% of firms)",
    "ONETWO": "1 to 2 per cent (% of firms)",
    "TWOTHREE": "2 to 3 per cent (% of firms)",
    "ABOVE3": "Above 3 per cent (% of firms)",
    "INFLNA": "No response (% of firms)",
}
QUESTION = ("Inflation Expectations - Over the next two years, what do you expect "
            "the annual rate of inflation to be, based on the consumer price index?")
CUTOFF = date(2013, 12, 31)
FIRST_BOS = date(2001, 4, 1)
LAST_BOS = date(2013, 7, 1)
FIRST_CPI = date(1995, 1, 1)
LAST_CPI = date(2013, 6, 1)
REQUESTS = {
    "bos": "https://www.bankofcanada.ca/valet/observations/" + ",".join(LABELS)
           + "/json?start_date=1997-01-01&end_date=2013-09-30",
    "cpi": "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
           "?vectorIds=41690973&startRefPeriod=1995-01-01&endReferencePeriod=2013-06-30",
}
MAX_BYTES = 250_000


@dataclass(frozen=True, slots=True)
class Fit:
    gain: float
    credibility: float
    location_pp: float
    dispersion_pp: float
    loss: float


@dataclass(frozen=True, slots=True)
class Calibration:
    fit: Fit
    constant: Fit
    profile: tuple[Fit, ...]
    without_crisis: Fit
    quarters: int

    @property
    def gain(self):
        return self.fit.gain

    @property
    def credibility(self):
        return self.fit.credibility


def _month_number(day):
    return day.year * 12 + day.month - 1


def _month_range(first, last, step):
    return tuple(date(i // 12, i % 12 + 1, 1).isoformat()
                 for i in range(_month_number(first), _month_number(last) + 1, step))


def _bos(raw):
    payload = json.loads(raw)
    metadata = payload["seriesDetail"]
    if (set(metadata) != set(LABELS)
            or any(metadata[key]["label"] != label or metadata[key]["description"] != QUESTION
                   or metadata[key]["dateFormat"] != "quarterly" for key, label in LABELS.items())):
        raise ValueError("unexpected Bank of Canada inflation expectations metadata")
    rows = payload["observations"]
    if tuple(row["d"] for row in rows) != _month_range(FIRST_BOS, LAST_BOS, 3):
        raise ValueError("unexpected BOS survey coverage or chronology")

    shares = {}
    for row in rows:
        bins = tuple(int(row[key]["v"]) for key in LABELS)
        n = sum(bins[:4])
        if not all(0 <= count <= 100 for count in bins) or not 98 <= sum(bins) <= 102 or n <= 0:
            raise ValueError("invalid rounded BOS allocation")
        shares[row["d"]] = tuple(count / n for count in bins[:4])
    return shares


def _cpi(raw):
    record, = json.loads(raw)
    payload = record["object"]
    if (record["status"] != "SUCCESS" or payload["responseStatusCode"] != 0
            or payload["vectorId"] != 41690973 or payload["productId"] != 18100004
            or payload["coordinate"] != "2.2.0.0.0.0.0.0.0.0"):
        raise ValueError("unexpected Statistics Canada all-items headline CPI metadata")
    rows = payload["vectorDataPoint"]
    if tuple(row["refPer"] for row in rows) != _month_range(FIRST_CPI, LAST_CPI, 1):
        raise ValueError("unexpected CPI coverage or chronology")
    for row in rows:
        if (row["frequencyCode"] != 6 or row["scalarFactorCode"] != 0 or row["decimals"] != 1
                or any(row[key] != 0 for key in ("symbolCode", "statusCode", "securityLevelCode"))
                or isinstance(row["value"], bool) or not isfinite(row["value"]) or row["value"] <= 0
                or row["refPer"] != row["refPerRaw"]
                or datetime.fromisoformat(row["releaseTime"]).date() < date.fromisoformat(row["refPer"])):
            raise ValueError("unexpected CPI units, value, status or archive release timestamp")
    return tuple(float(row["value"]) for row in rows)


def _request_identity(url, raw):
    return {"url": url, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def capture(folder):
    """Capture a new bounded dataset outside Git after checking both payloads."""
    outside_repository(folder)
    if folder.exists():
        raise ValueError("choose a new survey capture folder")
    raw, manifest = {}, {}
    for name, url in REQUESTS.items():
        raw[name] = subprocess.check_output([
            "curl", "--disable", "--fail", "--silent", "--show-error", "--max-time", "20",
            "--retry", "1", "--retry-max-time", "25", "--max-filesize", str(MAX_BYTES), url,
        ])
        manifest[name] = _request_identity(url, raw[name]) | {
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        }
    _bos(raw["bos"])
    _cpi(raw["cpi"])
    with ExitStack() as rollback:
        folder.mkdir(mode=0o700, parents=True)
        rollback.callback(folder.rmdir)
        for name, body in raw.items():
            path = folder / f"{name}.json"
            with path.open("xb") as target:
                rollback.callback(path.unlink)
                target.write(body)
        path = folder / "capture.json"
        with path.open("x") as target:
            rollback.callback(path.unlink)
            json.dump(manifest, target, indent=2, sort_keys=True)
            target.write("\n")
        rollback.pop_all()


def _replay(folder):
    outside_repository(folder)
    manifest = json.loads((folder / "capture.json").read_bytes())
    if set(manifest) != set(REQUESTS):
        raise ValueError("unexpected survey capture sources")
    result = {}
    for name, url in REQUESTS.items():
        entry = manifest[name]
        with (folder / f"{name}.json").open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        stamp = datetime.fromisoformat(entry["retrieved_utc"])
        if stamp.utcoffset() != timezone.utc.utcoffset(None) or stamp.date() <= CUTOFF:
            raise ValueError(f"invalid retrieval UTC timestamp for {name}")
        if len(raw) > MAX_BYTES or any(entry.get(k) != v for k, v in _request_identity(url, raw).items()):
            raise ValueError(f"changed input or request fingerprint for {name}")
        result[name] = raw
    return _bos(result["bos"]), _cpi(result["cpi"])


def annualized(realized):
    """Convert a completed quarter's decimal CPI change to an annual decimal rate."""
    if not isfinite(realized) or realized <= -1:
        raise ValueError("realized CPI change must be finite with a positive gross rate")
    try:
        annual = (1 + realized) ** 4 - 1
    except OverflowError as error:
        raise ValueError("annualized CPI must be finite") from error
    if not isfinite(annual):
        raise ValueError("annualized CPI must be finite")
    return annual


def base_forecast(belief):
    """Annual decimal base before the reserve signal, as in the survey fit."""
    return belief.anchor + (1 - belief.credibility) * (belief.learned - belief.anchor)


def update_belief(belief, predicted, realized, gain):
    """Update the EWMA after settlement and retain the calibrated anchoring weight."""
    annual = annualized(realized)
    error = annual - predicted
    if not isfinite(error) or not 0 < gain <= 1:
        raise ValueError("forecast error must be finite and gain in (0, 1]")
    learned = annual if belief.experience == 0 else belief.learned + gain * (annual - belief.learned)
    return Belief(belief.anchor, belief.credibility, belief.experience + 1, learned, error)


def _quarter_rates(monthly, seasonal=True):
    levels = tuple(fmean(monthly[i:i + 3]) for i in range(0, len(monthly), 3))
    log_levels = tuple(log(level) for level in levels)
    # The most recent same-season difference in the correction is one year old.
    for i in range(20, len(levels)):
        past = range(i - 16, i, 4)
        season = fmean(log_levels[j] - log_levels[j - 1]
                       - (log_levels[j] - log_levels[j - 4]) / 4 for j in past) if seasonal else 0.
        yield expm1(log_levels[i] - log_levels[i - 1] - season)


def _learning_series(monthly, gain):
    rates = _quarter_rates(monthly)
    # The first value closes 2000Q1 and is first eligible in 2000Q2.
    belief = Belief(0., 0., 0, 0., 0.)
    for day, rate in zip(_month_range(date(2000, 4, 1), LAST_BOS, 3), rates, strict=True):
        belief = update_belief(belief, base_forecast(belief), rate, gain)
        yield day, 100 * belief.learned


def _logistic(z):
    if z >= 0:
        return 1 / (1 + exp(-z))
    ez = exp(z)
    return ez / (1 + ez)


def _bin_probabilities(location, scale):
    cut = tuple((edge - location) / scale for edge in (1, 2, 3))
    # Evaluate interior interval mass without subtracting nearly equal CDFs.
    return (_logistic(cut[0]),
            _logistic(cut[0]) * _logistic(-cut[1]) * expm1(cut[1] - cut[0]),
            _logistic(cut[1]) * _logistic(-cut[2]) * expm1(cut[2] - cut[1]),
            _logistic(-cut[2]))


def _fit_profile_point(gain, samples, *, weight_upper=1.):
    center = fmean(value for value, _ in samples)
    centered = tuple((value - center, observed) for value, observed in samples)

    def score(location, log_scale, weight):
        scale = exp(log_scale)
        return -fmean(sum(obs * log(p) for obs, p in zip(observed, _bin_probabilities(
            location + weight * value, scale))) for value, observed in centered)

    limits = ((0., 4.), (log(.05), log(5.)), (0., weight_upper))
    params = [2., log(.35), weight_upper / 2]
    loss = score(*params)
    step = .25
    while step >= 1e-6:
        improved = False
        for k, (lower, upper) in enumerate(limits):
            for sign in (-1, 1):
                trial = params.copy()
                trial[k] = min(upper, max(lower, params[k] + sign * step))
                if trial[k] == params[k]:
                    continue
                trial_loss = score(*trial)
                if trial_loss < loss - 1e-13:
                    params, loss, improved = trial, trial_loss, True
        if not improved:
            step /= 2
    location, log_scale, weight = params
    return Fit(gain, 1 - weight, location, exp(log_scale), loss)


def calibrate_from_capture(folder):
    """Replay verified captures and fit with surveys published by the 2013 cutoff."""
    survey, monthly = _replay(Path(folder))
    full, without_crisis = [], []
    for i in range(1, 21):
        gain = i / 20
        samples = tuple((day, (value, survey[day])) for day, value in _learning_series(monthly, gain)
                        if day in survey)
        full.append(_fit_profile_point(gain, [pair for _, pair in samples]))
        without_crisis.append(_fit_profile_point(gain, [pair for day, pair in samples
                                                       if not "2008-07-01" <= day <= "2009-10-01"]))
    constant = _fit_profile_point(0., [(0., observed) for observed in survey.values()], weight_upper=0.)
    return Calibration(min(full, key=lambda fit: fit.loss), constant, tuple(full),
                       min(without_crisis, key=lambda fit: fit.loss), len(survey))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("capture", "replay"))
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    if args.operation == "capture":
        capture(args.cache)
    print(json.dumps(asdict(calibrate_from_capture(args.cache)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
