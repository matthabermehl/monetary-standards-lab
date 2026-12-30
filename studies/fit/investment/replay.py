"""Paired historical replays and independent accounting for the 2015–16 decline."""
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from statistics import fmean

from studies.fit.growing.development import percent_change, simulated_moments
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Parameters, innovations
from studies.fit.growing.replay import check, summaries
from studies.fit.labour import metrics
from studies.fit.labour.model import compare
from studies.fit.labour.replay import FROZEN, same_moments
from studies.fit.labour.supply import path, quarter, year_values
from . import composition, industries
from .accounting import contributions
from .fit import CHANNELS, LAWS, config, sources
from .response import adjust, estimate

HERE = Path(__file__).resolve().parent
TIMINGS = ("lagged", "smooth_hours")


def growth(levels):
    return {f"I_{y}": percent_change(levels[y], levels[y-1])
            for y in range(min(levels)+1, max(levels)+1)}


def annual_growth(history, labour, first, last):
    levels = {}
    for y in range(first, last+1):
        start = (y - 1997) * 4
        indices = range(start, start + 4)
        levels[y] = sum(history[i].investment for i in indices) / fmean(labour[i].workers for i in indices)
    return growth(levels)


def decomposition(industry, employment, start, end):
    """Value changes in 2017 CAD millions. Apply employment change first."""
    initial, final = industry["total"][start], industry["total"][end]
    ratio = employment[start] / employment[end]
    delta = {k: values[end] - values[start] for k, values in industry.items()}
    terms = {k: 100 * ratio * delta[k] / initial for k in ("extraction", "other")}
    terms["employment"] = 100 * (ratio - 1)
    change = 100 * (ratio * final / initial - 1)
    if not isclose(sum(terms.values()), change, abs_tol=1e-10):
        raise ArithmeticError("investment per worker did not reconcile")
    return dict(change_millions=delta, investment_pct=percent_change(final, initial),
                employment_pct=100 * (1 / ratio - 1), investment_per_worker_pct=change,
                extraction_fraction=delta["extraction"] / delta["total"] if delta["total"] else None,
                per_worker_pp=terms)


def breakdown(external, industry, employment, hashes):
    region = composition.load(external / "composition")
    groups = industries.load(external / "industries")
    for name in ("composition", "industries"):
        hashes[name] = sha256((external / name / "levels.json").read_bytes()).hexdigest()
    for key in ("total", "mining_group"):
        if any(industry[key][y] != x for y, x in groups[key].items()):
            raise ValueError(f"industry series disagree for {key}")
    if any(industry["total"][y] != x for y, x in region["canada"].items()):
        raise ValueError("different regional and industry totals")
    result = {}
    for start, end in (("2014", "2015"), ("2015", "2016"), ("2014", "2016")):
        item = decomposition(industry, employment, start, end)
        item["industries"] = {k: v[end] - v[start] for k, v in groups.items()}
        item["composition"] = composition.contributions(region, start, end)
        result[start + "-" + end] = item
    return result


def scenarios(data, prices, law, fits, response, hours="lagged"):
    prior = Parameters(**json.loads(FROZEN.read_text())["specifications"][law]["parameters"])
    result = {"prior": (prior, path(data, prior, timing=hours), False)}
    for case in CHANNELS:
        values = fits[case]["parameters"]
        p = config(values)
        base = path(data, p, timing=hours)
        drift = values["drift"]
        if case == "without_oil":
            result[case] = p, adjust(base, prices, 0., drift), False
            continue
        exposure = response["exposure"]
        labour = adjust(base, prices, exposure, drift)
        anchor = quarter(69)
        flat = {k: prices[min(k, anchor)] for k in prices}
        result[case] = p, labour, False
        result["common_prior"] = p, labour, True
        result["oil_off"] = p, adjust(base, prices, 0., drift), False
        result["flat_after_2014q2"] = p, adjust(base, flat, exposure, drift), False
        for label, setting in (("low", min), ("high", max)):
            weight = response["share"] * setting(response["omit_year"].values())
            result[label] = p, adjust(base, prices, weight, drift), False
    return result


def differences(a, b):
    if a is None or b is None:
        return None
    if a.keys() != b.keys():
        raise ValueError("world identifiers differ")
    return summaries([{k: x - b[w][k] if x is not None and b[w][k] is not None else None
                       for k, x in a[w].items()} for w in a])


def evaluate(case, tapes, actual, training, archive, drift=0.):
    p, labour, common = case
    if training:
        labour = labour[:71]
    rows = {"F": {}, "B": {}}
    paths, failures = [], []
    for world, tape in tapes.items():
        group = compare(tape, p, labour, common=common)
        missing = {arm: run.failure for arm, run in group.items() if run.failure}
        if missing:
            record = dict(world=world, failures=missing)
            failures.append(record)
            archive.write(json.dumps(record) + "\n")
            continue
        for arm in rows:
            history = group[arm].rows
            if training:
                values = measures(history, detail=False)
            else:
                values = simulated_moments(history)
                values.update(metrics.simulated_benchmarks(history, labour))
                values.update(annual_growth(history, labour, 2014, 2018))
                values["I_2014_16"] = 100 * ((1 + values["I_2015"]/100) * (1 + values["I_2016"]/100) - 1)
                for year in (2015, 2016):
                    terms = contributions(history, labour, year, drift)
                    values.update({f"pp_{year}_{k}": x for k, x in terms.items()})
                if arm == "F":
                    paths.append(metrics.trajectory(history))
            rows[arm][world] = values
            archive.write(json.dumps(dict(world=world, arm=arm, metrics=values), allow_nan=False) + "\n")
    result = dict(worlds=len(tapes), failures=failures, fixed_twins_equal=None if failures else True)
    if failures:
        return result, None
    for arm in rows:
        result[arm] = summaries(list(rows[arm].values()))
    result["B_minus_F"] = differences(rows["B"], rows["F"])
    if training:
        result["checks"] = check(actual, result["F"], len(tapes))
    else:
        result["dated_errors"] = metrics.errors(paths, actual)
    return result, rows


def replay(cases, settings, hours, law, training, actual, archive):
    early = {w: innovations(w, 70, law=law) for w in range(62001, 62129)}
    late = {w: innovations(w, 90, study=2, law=law) for w in range(63001, 63129)}
    results, records = {}, {}
    for name, case in cases.items():
        results[name] = {}
        for window, tapes, target in (("training", early, training), ("development", late, actual)):
            if window == "training" and name not in ("prior", *CHANNELS):
                continue
            archive.write(json.dumps(dict(hours=hours, law=law, scenario=name, window=window)) + "\n")
            refit = "without_oil" if name == "without_oil" else "with_oil"
            drift = 0. if name == "prior" else settings[refit]["parameters"]["drift"]
            cell, rows = evaluate(case, tapes, target, window == "training", archive, drift)
            results[name][window] = cell
            if window == "development":
                records[name] = rows
    oil = records["with_oil"]
    paired = {}
    for name, control in records.items():
        if name == "with_oil":
            continue
        if oil is None or control is None:
            paired[name] = None
            continue
        if name == "common_prior" and oil["F"] != control["F"]:
            raise ArithmeticError("fixed-base prior changed fiat")
        paired[name] = {arm: differences(oil[arm], control[arm]) for arm in oil}
    return results, paired


def same_response(saved, current):
    # Permit floating-point differences in log and regression across builds.
    def scalar_values(item):
        return {k: v for k, v in item.items() if k != "omit_year"}
    return (same_moments(scalar_values(saved), scalar_values(current))
            and same_moments(saved["omit_year"], current["omit_year"]))


def run(labour, external, wds, cpi, archive, fits=HERE):
    data, industry, prices, hashes = sources(labour, external)
    training, development, actual = metrics.history(wds, cpi)
    reference = json.loads(FROZEN.read_text())
    if not same_moments(training, reference["observations"]) or any(
            not same_moments(development, prior["development"]["observed"])
            for prior in reference["specifications"].values()):
        raise ValueError("different Canadian vintage")
    employment = {str(y): fmean(year_values(data["employment"], y)) for y in metrics.YEARS}
    levels = {y: data["investment"][str(y)] / employment[str(y)] for y in metrics.YEARS}
    development.update(growth(levels), I_2014_16=percent_change(levels[2016], levels[2014]))
    development.update(metrics.benchmarks(*(data[k] for k in
                       ("real_wage", "productivity", "employment", "stock", "investment"))))
    response = estimate(industry, prices)
    report = dict(scope="Retrospective conditioning. No policy ranking.", training=training,
                  development=development, levels_sha256=hashes.copy(), response=response,
                  specifications={}, paired={}, calibration_sha256={}, matched_workers={})
    report["breakdown"] = breakdown(external, industry, employment, report["levels_sha256"])
    for hours in TIMINGS:
        raw = (fits / f"{hours}.json").read_bytes()
        result = json.loads(raw)
        if (result["hours"] != hours or result["levels_sha256"] != hashes
                or not same_moments(result["training"], training) or not same_response(result["response"], response)):
            raise ValueError("fit inputs or response changed")
        report["calibration_sha256"][hours] = sha256(raw).hexdigest()
        report["specifications"][hours], report["paired"][hours] = {}, {}
        rows = path(data, Parameters(), timing=hours)
        report["matched_workers"][hours] = growth({
            y: data["investment"][str(y)] / fmean(rows[(y-1997)*4+q].workers for q in range(4))
            for y in metrics.YEARS})
        for law in LAWS:
            settings = result["fits"][law]
            if (settings["without_oil"]["exposure"] != 0.
                    or settings["with_oil"]["exposure"] != result["response"]["exposure"]):
                raise ValueError("different calibration exposure")
            cases = scenarios(data, prices, law, settings, result["response"], hours)
            results, paired = replay(cases, settings, hours, law, training, actual, archive)
            report["specifications"][hours][law] = results
            report["paired"][hours][law] = paired
    return report
