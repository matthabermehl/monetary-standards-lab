"""Annual scoring equations. The dates, evidence classes and decisions are in lock.md."""
from statistics import fmean
from math import isfinite
from studies.fit.rolling.targets import quarter
from studies.fit.yearahead import model, issue, replay
from .projection import index, adjust

WINDOWS = {
    k: [quarter(t) for t in range(index(a), index(b) + 1)]
    for k, a, b in (("stress", "2020Q1", "2020Q4"), ("evaluation", "2022Q1", "2024Q4"))
}


def target(q, horizon=4):
    return quarter(index(q) + horizon)


def ar(values, now):
    """Five steps from q−1, fitting the one-step intercept and slope once."""
    x, y = values[:-1], values[1:]
    mx, my = fmean(x), fmean(y)
    variance = sum((v - mx) ** 2 for v in x)
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / variance if variance else 0.0
    for _ in range(5):
        now = my + slope * (now - mx)
    return now


def actual(history, q):
    a, b = history[q], history[target(q)]
    return model.derive({k: 100 * (b[k] / a[k] - 1) for k in model.KEYS})


def calls(snapshot, opening, simulations, trend):
    """The interface accepts the dated inputs and simulated forecasts only."""
    if opening["issue"] != "2015Q1":
        raise ValueError("wrong training edition")
    issue.forecast(opening)
    q = snapshot["issue"]
    point = issue.forecast(snapshot)
    training = model.rates(opening["history"], "2015Q1")
    recent = actual(snapshot["history"], target(q, -5))
    estimates = {
        "core": point["point"],
        "persist": recent,
        "ar": model.derive({k: ar(training[:, i], recent[k]) for i, k in enumerate(model.KEYS)}),
        "fixed": {"Y": 2.0},
    }
    more = adjust(q, point["point"]["Y"], simulations)
    more["population"] = trend.get(q)
    estimates.update({name: {"Y": v} for name, v in more.items() if v is not None})
    results = {}
    for name, row in estimates.items():
        results[name] = {}
        for k, p in row.items():
            if not isfinite(p):
                raise ValueError("nonfinite forecast")
            band = point["proxy_ranges"][k]
            out = dict(point=p, base=recent[k])
            for measure in ("lo80", "hi80", "lo95", "hi95"):
                out[measure] = p + (band[measure] - point["point"][k])
            results[name][k] = out
    return dict(
        issue=q,
        target=target(q),
        release=snapshot["release"],
        as_of=point["as_of"],
        watch=point["watch"],
        methods=results,
    )


def metrics(records, outcomes, dates):
    if len(records) != len(outcomes) or len(records) != len(dates):
        raise ValueError("unaligned scoring rows")
    if not records:
        return {"n": 0}
    y = outcomes
    p = [v["point"] for v in records]
    edges = [i for i in range(1, len(p)) if dates[i] == dates[i - 1] + 1]
    stats = replay.point_metrics(list(zip(p, y)))
    stats.update(
        adjacent_n=len(edges),
        adjacent_hits=sum((p[i] - p[i - 1]) * (y[i] - y[i - 1]) > 0 for i in edges),
        relative_hits=sum(
            (r["point"] - r["base"]) * (actual - r["base"]) > 0 for r, actual in zip(records, y)
        ),
    )
    for n in ("80", "95"):
        stats["hits" + n] = sum(r["lo" + n] <= v <= r["hi" + n] for r, v in zip(records, y))
        stats["width" + n] = fmean(r["hi" + n] - r["lo" + n] for r in records)
    return stats


def score(forecasts, first, revised):
    expected = {q for rows in WINDOWS.values() for q in rows}
    if any(set(r) != expected for r in (forecasts, first, revised)):
        raise ValueError("explicit record required for every eligible origin")
    report = {}
    for role, keys in WINDOWS.items():
        result = {}
        for k in model.ALL:
            methods = ["core", "ar", "persist"]
            if k == "Y":
                methods += ["fixed", "rolling", "step", "trailing", "population"]
            usable = [q for q in keys if forecasts[q]]
            if any(
                forecasts[q]["issue"] != q or forecasts[q]["target"] != target(q) for q in usable
            ):
                raise ValueError("misaligned forecasts")
            common = [q for q in usable if all(m in forecasts[q]["methods"] for m in methods)]

            def summarize(sample):
                table = {}
                for m in methods:
                    dates = [q for q in sample if m in forecasts[q]["methods"]]
                    table[m] = {}
                    for name, data in (("first", first), ("revised", revised)):
                        valid = [q for q in dates if data[q] is not None]
                        records = [forecasts[q]["methods"][m][k] for q in valid]
                        table[m][name] = metrics(
                            records, [data[q][k] for q in valid], list(map(index, valid))
                        )
                return table

            result[k] = dict(
                origins=keys,
                common=[q for q in common if first[q] is not None],
                common_revised=[q for q in common if revised[q] is not None],
                all=summarize(usable),
                paired=summarize(common),
            )
        report[role] = result
    return report
