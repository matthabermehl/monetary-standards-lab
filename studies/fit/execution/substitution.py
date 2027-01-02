"""BC health capital, nominal C$ millions. See substitution.md."""
import argparse
from pathlib import Path
from statistics import mean

from studies.fit.disclosure.public import YEARS, load, read, write


# Third Quarterly Report, Capital Spending, Health. PDF page, year-to-date
# actual, prior year-to-date actual, updated full-year forecast. Key is FY start.
QUARTERLY = {
    2012: (116, 382, 391, 850),
    2013: (110, 328, 382, 779),
    2014: (105, 471, 328, 1004),
    2015: (110, 415, 471, 1003),
    2016: (116, 532, 415, 1245),
    2017: (123, 480, 532, 1113),
    2018: (107, 440, 480, 1147),
}


def annual(a, b, c):
    """Three March stocks. Decompose changes in successive matched-pair totals."""
    prior = {p: b[p] - a[p] for p in sorted(a.keys() & b.keys())}
    current = {p: c[p] - b[p] for p in sorted(b.keys() & c.keys())}
    delta = {p: current[p] - prior[p] for p in prior if p in current}
    return dict(loss=-sum(min(0, d) for d in delta.values()),
                gain=sum(max(0, d) for d in delta.values()),
                first_pair=sum(v for p, v in current.items() if p not in prior),
                exit_pace=sum(v for p, v in prior.items() if p not in current),
                entry_stock=sum(c[p] for p in c.keys() - b.keys()),
                paired=sum(current.values()),
                pair_change=sum(current.values()) - sum(prior.values()))


def stable(stocks, balances):
    """Sensitivity only. Requires closing information, never used at issue."""
    common = set.intersection(*(set(table) for table in stocks))
    return {p for p in common if len({t[p] + b[p] for t, b in zip(stocks, balances)}) == 1}


def winter(a, dec, b, now, left):
    """Select comparison projects before observing the closing March."""
    nine = {p: now[p] - b[p] for p in sorted(a.keys() & dec.keys() & b.keys() & now.keys())}
    delta = {p: nine[p] - (dec[p] - a[p]) for p in nine}
    peers = [p for p in nine if delta[p] >= 0 and left[p] > 0]
    season = {p: b[p] - dec[p] for p in peers}
    return dict(gap=-sum(min(0, d) for d in delta.values()),
                slowing=[p for p in nine if delta[p] < 0], peers=peers,
                season=sum(season.values()),
                cap=sum(min(left[p], max(0, season[p])) for p in peers),
                pace=sum(nine[p] for p in peers) / 3,
                momentum=sum(delta[p] for p in peers) / 3)


def calls(info, history):
    """Test if the size of the gap helps beyond typical peer surprises."""
    cap = info["cap"]
    total = sum(gap for gap, _ in history)
    surprises = [error for _, error in history]
    rate = sum(surprises) / total if total else 0
    return dict(season=info["season"], pace=info["pace"], cap=cap, momentum=cap + info["momentum"],
                full=cap + info["gap"],
                typical=cap + (mean(surprises) if history else 0),
                scaled=cap + rate * info["gap"])


def replay(folder, out):
    sources, _, _, _ = load(folder)  # check printed totals before retaining IT
    stocks, left = {}, {}
    for r in read(folder / "projects.csv"):
        key = r["book"], int(r["edition"])
        stocks.setdefault(key, {})[r["project"]] = int(r["cost"])
        left.setdefault(key, {})[r["project"]] = int(r["remaining"])
    totals, details, forecasts, history = [], [], [], []
    for y in YEARS:
        old, start, close = [("review", i) for i in (y-1, y, y+1)]
        opening, update = ("budget", y), ("budget", y+1)
        a, dec, b, now = [stocks[k] for k in (old, opening, start, update)]
        cutoff = sources[update]["dated"]
        if not (sources[start]["dated"] < cutoff < sources[close]["asof"]
                < sources[close]["dated"]):
            raise ValueError("Check issue and release dates")
        info = winter(a, dec, b, now, left[update])
        pred = calls(info, history)
        prior = int(sources[start]["actual"])
        plan = int(sources[opening]["budget"])
        page, ytd, previous, official = QUARTERLY[y]
        if sources[update]["base"] and int(sources[update]["base"]) != official:
            raise ValueError("Inconsistent February update")
        seasonal = ytd + prior - previous
        bias = mean(r["actual"] - r["official"] for r in forecasts) if forecasts else 0
        c = stocks[close]
        actual = int(sources[close]["actual"])
        peers = info["peers"]
        if not peers or set(peers) - c.keys():
            raise ValueError("Incomplete peer outcome")
        observed = sum(c[p] - now[p] for p in peers)
        forecasts.append(dict(year=y, cutoff=cutoff, released=sources[close]["dated"],
                              gap=info["gap"], n=len(peers), **pred, observed=observed,
                              prior=prior, plan=plan, official=official, actual=actual,
                              ytd=ytd, previous=previous, seasonal=seasonal,
                              corrected=official + bias,
                              adjusted=seasonal + pred["scaled"] - pred["season"],
                              typical_update=seasonal + pred["typical"] - pred["season"],
                              url=sources[update]["url"].split("#")[0] + f"#page={page}"))
        history.append((info["gap"], observed - pred["cap"]))
        technology = {"it", "ihealth"}
        facilities = (a.keys() | b.keys() | c.keys()) - technology
        unchanged = stable((a, b, c), (left[old], left[start], left[close]))
        for kind, ids in (("facilities", facilities), ("technology", technology),
                          ("stable_facilities", facilities & unchanged)):
            subset = ({p: v for p, v in table.items() if p in ids} for table in (a, b, c))
            totals.append(dict(year=y, kind=kind, health_change=None, residual_change=None,
                               **annual(*subset)))
        combined = annual(a, b, c)
        totals.append(dict(year=y, kind="all", **combined,
                           health_change=actual-prior,
                           residual_change=actual-prior-combined["pair_change"]))
        for p in sorted(a.keys() | b.keys() | c.keys() | now.keys() | dec.keys()):
            details.append(dict(year=y, project=p, old=a.get(p), dec=dec.get(p),
                                start=b.get(p), updated=now.get(p), close=c.get(p),
                                stable=p in unchanged, group="peer" if p in peers else
                                "slowing" if p in info["slowing"] else "other",
                                **{k: sources[key]["url"] for k, key in zip(
                                    ("old_url", "dec_url", "start_url", "update_url", "close_url"),
                                    (old, opening, start, update, close))}))
    scores = []
    for target, methods in (("observed", ("season", "pace", "cap", "momentum", "full", "typical", "scaled")),
                            ("actual", ("prior", "plan", "official", "corrected", "seasonal", "typical_update", "adjusted"))):
        for first in (2012, 2013):
            sample = [r for r in forecasts if r["year"] >= first]
            for method in methods:
                errors = [r[method] - r[target] for r in sample]
                scores.append(dict(target=target, first=first, method=method, n=len(errors),
                                   mae=mean(map(abs, errors)), bias=mean(errors)))
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in (("projects", details), ("annual", totals),
                       ("forecasts", forecasts), ("scores", scores)):
        write(out / (name + ".csv"), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    replay(args.inputs, args.output)
