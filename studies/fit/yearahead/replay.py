"""Run first-release Canadian forecasts. Keep full ledgers outside the checkout."""
import argparse
import json
from math import sqrt
from pathlib import Path
from statistics import mean

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import quarter_end
from . import accounts, model
from .model import ALL, KEYS, CHANNELS


def run(histories, actuals, signals, structural=None):
    """Append one forecast at a time. The opening selection never sees later editions."""
    expected = [accounts.quarter(i) for i in accounts.ISSUES]
    if sorted(histories) != expected or sorted(signals) != expected:
        raise ValueError("expected a dated record, even when no indicator was available")
    if sorted(actuals) != [accounts.quarter(i) for i in accounts.SCORED]:
        raise ValueError("unexpected outcome boundaries")
    if structural is not None and sorted(structural) != expected:
        raise ValueError("mark failed structural attempts explicitly")
    start = expected[0]
    chosen, trials = model.choose(histories[start], start)
    issued = {}
    for q in expected:
        settled = [
            model.resolve(row, accounts.released(i), actuals[i])
            for i, row in issued.items()
            if i in actuals and accounts.released(i) <= quarter_end(q).isoformat()
        ]
        branch = None if structural is None else structural[q]
        issued[q] = model.forecast(histories[q], q, chosen, signals[q], settled, branch)
    return chosen, trials, issued


def point_metrics(pairs):
    if not pairs:
        return dict(n=0)
    errors = [p - y for p, y in pairs]
    return dict(
        n=len(errors),
        mae=mean(map(abs, errors)),
        rmse=sqrt(mean(e * e for e in errors)),
        bias=mean(errors),
        declines=sum(y < 0 for p, y in pairs),
        caught=sum(p < 0 and y < 0 for p, y in pairs),
        false=sum(p < 0 and y >= 0 for p, y in pairs),
        right=sum((p < 0) == (y < 0) for p, y in pairs),
    )


def calibration(rows, k, pct):
    hits = pooled = 0
    widths, scores = [], []
    for row in rows:
        interval, actual = row["interval"][k], row["actual"][k]
        a, b = interval[f"lo{pct}"], interval[f"hi{pct}"]
        hits += int(a <= actual <= b)
        pooled += int(abs(row["point"][k] - actual) <= interval[f"pooled{pct}"])
        widths.append(b - a)
        scores.append(b - a + 200 / (100 - pct) * max(0, a - actual, actual - b))
    return dict(n=len(rows), hits=hits, pooled_hits=pooled, width=mean(widths), score=mean(scores))


def summarize(rows, methods=None):
    names = methods or sorted({m for row in rows for m in row["methods"]})

    def score(m, k):
        pairs = [(r["methods"][m][k], r["actual"][k]) for r in rows if k in r["methods"].get(m, {})]
        return point_metrics(pairs)

    return {
        k: {m: score(m, k) for m in names if any(k in r["methods"].get(m, {}) for r in rows)}
        for k in ALL
    }


def compare(rows):
    """Do not weight investment volatility more heavily than CPI by pooling raw errors."""
    out = {}
    for k in ALL:
        variants = ("bias", "core", "plans", "hybrid", *["without_" + s for s in CHANNELS])
        scores = {}
        for method in variants:
            if not all(k in r["methods"].get(method, {}) for r in rows):
                continue
            diff, moved = [], []
            for r in rows:
                base = r["methods"][method][k]
                f, y = r["point"][k], r["actual"][k]
                difference = abs(base - y) - abs(f - y)
                diff.append(difference)
                if abs(base - f) > 1e-10:
                    moved.append(difference)
            scores[method] = dict(
                benefit=mean(diff),
                changed=len(moved),
                wins=sum(d > 0 for d in moved),
                benefit_when_changed=mean(moved) if moved else None,
            )
        out[k] = scores
    return out


def report(issued, actuals, staff, revised, proxies, stress=None):
    rows, rerated = [], []
    for q in sorted(actuals):
        r = model.resolve(issued[q], accounts.released(q), actuals[q])
        common = {k: v for k, v in staff[q].items() if k not in accounts.STAFF_PROXIES}
        r["methods"] = dict(r["methods"], staff=common)
        if stress:
            for design, entry in stress[q].items():
                r["methods"]["stress_" + design] = {
                    k: v for k, v in (entry["means"] or {}).items() if k in ALL and v is not None
                }
        rows.append(r)
        rerated.append(dict(r, actual=revised[q]))
    main = [
        "integrated",
        "core",
        "bias",
        "mean",
        "persist",
        "ar",
        "anchor",
        "linked",
        "wide",
        "recent",
        "own",
        "plans",
        "baseline",
        "informed",
        "hybrid",
        "staff",
        "stress_baseline",
        "stress_informed",
    ]

    def audit(sub):
        return dict(
            points=summarize(sub, main),
            bands={k: {n: calibration(sub, k, n) for n in (80, 95)} for k in ALL},
        )

    groups = {f"phase_{i}": [r for r in rows if r["target"].endswith(str(i))] for i in range(1, 5)}
    groups.update(
        {
            f"omit_{y}": [r for r in rows if not r["target"].startswith(str(y))]
            for y in range(2016, 2020)
        }
    )
    groups["available_by_2019Q3"] = [r for r in rows if r["release"] <= "2019-09-30"]
    groups["after_two_resolved"] = [r for r in rows if r["resolved"] >= 2]
    proxy = {
        k: point_metrics([(staff[q][k], proxies[q][k]) for q in actuals if k in staff[q]])
        for k in accounts.STAFF_PROXIES
    }
    return dict(
        first=audit(rows),
        revised=audit(rerated),
        staff_proxy=proxy,
        methods=summarize(rows),
        removal=compare(rows),
        sensitivity={name: audit(sub) for name, sub in groups.items()},
    )


def core_check(histories, actuals, issued):
    """Exercise the standalone lean forecast and separately score its proxy-only bands."""
    from . import issue
    from studies.fit.rolling import targets

    rows = []
    for t in accounts.ISSUES:
        q = accounts.quarter(t)
        snapshot = dict(
            issue=q,
            as_of=quarter_end(q).isoformat(),
            release=targets.release(t - 1),
            source="Statistics Canada, dated national accounts and CPI",
            history={ref: {k: row[k] for k in KEYS} for ref, row in histories[q].items()},
        )
        direct = issue.forecast(snapshot)
        if any(abs(direct["point"][k] - issued[q]["core"][k]) > 1e-9 for k in ALL):
            raise ValueError("standalone core differs from opening selection")
        if q in actuals:
            rows.append(
                dict(point=direct["point"], interval=direct["proxy_ranges"], actual=actuals[q])
            )
    return {k: {pct: calibration(rows, k, pct) for pct in (80, 95)} for k in ALL}


def early_replay(folder, releases, cpi):
    """Fresh selection at the earlier date. No project data, calibration or later training."""
    from . import early

    histories, outcomes = early.load(folder, releases, cpi)
    picked, trials = model.choose(histories["2014Q1"], "2014Q1")
    calls = {}
    for issue, history in histories.items():
        rates = model.rates(history, issue)
        methods = {
            m: model.derive({k: model.predict(rates, k, m) for k in KEYS})
            for m in ["persist", "mean", "ar"]
        }
        methods["core"] = model.derive({k: model.predict(rates, k, picked[k]) for k in KEYS})
        calls[issue] = dict(issue=issue, methods=methods, actual=outcomes[issue])
    return dict(picked=picked, errors=summarize(list(calls.values())), calls=calls)


def read(path):
    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError("duplicate signal or issue")
        return d

    return json.loads(path.read_text(), object_pairs_hook=unique)


def save(path, value):
    path.write_text(json.dumps(value, allow_nan=False, indent=2) + "\n")


def features(folder):
    """Rebuild all three panels. A previously cached export can only confirm them."""
    from . import industry, provinces, delivery

    result = {accounts.quarter(i): {} for i in accounts.ISSUES}
    monthly = industry.load(folder / "industry")
    panels = {
        "industry": {q: industry.signals(monthly, q) for q in result},
        "provinces": provinces.replay(provinces.load(folder / "provinces" / "inputs"))[0],
        "delivery": delivery.load(),
    }
    for name, panel in panels.items():
        export = folder / (name + ".json")
        if export.exists() and read(export) != panel:
            raise ValueError(f"stale export for {name}")
        if set(panel) != set(result):
            raise ValueError(f"incomplete issue index in {name}")
        for q, values in panel.items():
            if name == "delivery" and values.get("public_delivery_n", 0) <= 0:
                continue
            result[q].update({k: v for k, v in values.items() if k != "public_delivery_n"})
    return result


def structural_grid(folder, bank_folder):
    """Rebuild the paired comparisons from the archived attempts before scoring."""
    from hashlib import sha256
    from studies.fit.fiscal import fit, replay as fiscal
    from . import structural

    archive = folder / "engine"
    manifest = read(archive / "manifest.json")
    frozen = (fiscal.HERE / "calibration.json").read_bytes()
    calibration = json.loads(frozen)
    signature = calibration["training_sha256"]
    selected = fiscal.selection(fit, calibration, signature, calibration["training"])
    worlds = manifest["worlds"]
    if (
        not worlds
        or tuple(worlds) != fiscal.DEVELOPMENT[: len(worlds)]
        or manifest["study"] != 2
        or manifest["training_sha256"] != signature
        or manifest["calibration_sha256"] != sha256(frozen).hexdigest()
        or manifest["parameters"] != selected
        or manifest["bank_manifest_sha256"]
        != sha256((bank_folder / "capture.json").read_bytes()).hexdigest()
    ):
        raise ValueError("structural simulation inputs do not match the archive")

    targets = {accounts.quarter(t): accounts.quarter(t + 4) for t in accounts.ISSUES}
    cases = ("baseline", "informed")
    groups = {(law, q, case): [] for law in selected for q in targets for case in cases}
    with (archive / "paths.jsonl").open() as paths:
        for line in paths:
            row = json.loads(line)
            key = row["law"], row["issue"], row["case"]
            if key not in groups or row["target"] != targets[row["issue"]]:
                raise ValueError("unexpected structural path")
            if row["failure"]:
                if row["value"] is not None:
                    raise ValueError("failed structural path has a forecast")
            elif (
                row["last"] != row["target"]
                or not isinstance(row["value"], dict)
                or set(row["value"]) != set(ALL)
                or row["value"] != structural.annual(row["levels"])
            ):
                raise ValueError("structural path does not match its levels")
            groups[key].append(row)
    grid = {
        law: {
            q: {case: structural.summary(groups[law, q, case], worlds) for case in cases}
            for q in targets
        }
        for law in selected
    }
    if manifest["branches"] != len(groups) * len(worlds) or manifest["grid"] != grid:
        raise ValueError("structural grid does not match archived attempts")
    engine = {
        q: {name: arm["means"] for name, arm in branches.items()}
        for q, branches in grid["uniform"].items()
    }
    if read(folder / "structural.json") != engine:
        raise ValueError("structural comparison does not match the simulation grid")
    return engine, grid["downturn"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("bank", "releases", "cpi", "signals", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--engine", action="store_true")
    p.add_argument("--early", action="store_true")
    args = p.parse_args()
    root, out = args.signals, args.output
    outside_repository(out)
    histories, actuals, staff = accounts.load(args.bank, args.releases, args.cpi)
    signals = features(root)
    engine, stress = structural_grid(root, args.bank) if args.engine else (None, None)
    chosen, trials, issued = run(histories, actuals, signals, engine)
    revised = accounts.revised(args.releases, args.cpi)
    proxies = accounts.proxy_actuals(args.releases)
    scores = report(issued, actuals, staff, revised, proxies, stress)
    scores["standalone_bands"] = core_check(histories, actuals, issued)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    save(out / "selection.json", dict(chosen=chosen, diagnostics=trials))
    save(out / "forecasts.json", issued)
    save(
        out / "outcomes.json",
        dict(
            first=actuals,
            revised=revised,
            proxies=proxies,
            staff=staff,
            dates={q: accounts.released(q) for q in actuals},
        ),
    )
    save(out / "scores.json", scores)
    if args.early:
        save(out / "early.json", early_replay(root / "early", args.releases, args.cpi))
    print("Selected:", chosen)
    for k, v in scores["first"]["points"].items():
        print(k, " ".join(f"{m} {d['mae']:.3f}" for m, d in v.items()))


if __name__ == "__main__":
    main()
