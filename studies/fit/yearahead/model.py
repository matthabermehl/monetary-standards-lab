"""A dated five-step projection and small corrections from mature forecast errors."""
from datetime import date
from math import isfinite
import numpy as np

from studies.fit.rolling.bank import quarter_end, quarter_index, period
from . import intervals, regimes

KEYS = ("Y", "C", "B", "H", "G", "GI", "X", "M", "CPI")
ALL = KEYS + ("gap",)
LINKS = dict(
    Y=("B", "X"),
    C=("Y", "CPI"),
    B=("M", "X"),
    H=("C", "CPI"),
    G=("GI", "Y"),
    GI=("G", "B"),
    X=("B", "M"),
    M=("C", "B"),
    CPI=("Y", "C"),
)
SPECS = ("mean", "recent", "own", "linked", "wide")
# Scale one innovation in percentage points. These scales are conventions,
# not estimates of economic multipliers. Never mix dollar totals as levels.
SCALES = dict(
    province_execution=10,
    province_intentions=10,
    public_delivery=20,
    factory_sales=10,
    order_balance=5,
    energy_exports=30,
    machinery_imports=15,
    business_2q_pct=5,
    housing_2q_pct=5,
    investment_stress=1,
    structural_change=2,
)
USES = dict(
    province_execution="Y B GI M",
    public_delivery="Y GI",
    factory_sales="Y C B M X",
    order_balance="Y B X",
    energy_exports="Y B X CPI",
    machinery_imports="B M",
    business_2q_pct="Y B M",
    housing_2q_pct="Y H C",
    investment_stress="Y B H M",
)
CHANNELS = tuple(USES)
BY_TARGET = {k: tuple(f for f in CHANNELS if k in USES[f].split()) for k in KEYS}


def rates(history, issue):
    """Read the exact available prefix, including the four pre-growth quarters."""
    first = quarter_index("1997Q1")
    stop = quarter_index(issue)
    if set(history) != {period(t) for t in range(first, stop)} or stop - first < 38:
        raise ValueError("need contiguous history through the preceding quarter")
    levels = np.array(
        [[history[period(t)][k] for k in KEYS] for t in range(first, stop)], dtype=float
    )
    if not np.isfinite(levels).all() or (levels <= 0).any():
        raise ValueError("invalid macroeconomic level")
    return 100 * (levels[4:] / levels[:-4] - 1)


def derive(values):
    out = {k: float(values[k]) for k in KEYS}
    if not all(isfinite(v) for v in out.values()):
        raise ValueError("missing or invalid rate")
    return dict(out, gap=out["C"] - out["Y"])


def predict(growth, k, method):
    """At last observed index i, train s -> s+5 for s+5 <= i, predict i+5."""
    j = KEYS.index(k)
    y = growth[:, j]
    if method == "anchor" and k == "CPI":
        return 2.0
    if method == "persist":
        return float(y[-1])
    if method in ("mean", "recent"):
        return float(np.mean(y if method == "mean" else y[-20:]))
    cols = {"own": (k,), "ar": (k,), "linked": (k, *LINKS[k]), "wide": KEYS}[method]
    X = growth[:, [KEYS.index(name) for name in cols]]
    covariates = X[:-5]
    scale = covariates.std(axis=0)
    Z = (X - covariates.mean(axis=0)) / np.where(scale > 1e-10, scale, 1.0)
    response = y[5:]
    centered = response - response.mean()
    if method == "ar":
        beta = np.linalg.lstsq(Z[:-5], centered, rcond=None)[0]
    else:
        beta = np.linalg.solve(
            Z[:-5].T @ Z[:-5] + len(response) * np.eye(len(cols)), Z[:-5].T @ centered
        )
    return float(response.mean() + Z[-1] @ beta)


def choose(history, issue):
    """Use one opening vintage. Block selection precedes scoring any annual call."""
    growth = rates(history, issue)
    choices, losses = {}, {}
    for col, key in enumerate(KEYS):
        methods = (("anchor",) if key == "CPI" else ()) + SPECS
        diagnostics = {}
        for spec in methods:
            # 29 growth rows give 24 fully observed pairs. Skip the next four
            # growth rows between each history end and its target.
            errs = np.array(
                [
                    abs(predict(growth[:stop], key, spec) - growth[stop + 4, col])
                    for stop in range(29, len(growth) - 4)
                ]
            )
            diagnostics[spec] = dict(
                mae=float(errs.mean()),
                n=len(errs),
                phases=[float(errs[((i - 1) % 4) :: 4].mean()) for i in range(4)],
            )
        best = methods[0]
        for spec in methods[1:]:
            trial, old = diagnostics[spec], diagnostics[best]
            if (
                trial["mae"] < 0.95 * old["mae"]
                and sum(a < b for a, b in zip(trial["phases"], old["phases"])) >= 3
            ):
                best = spec
        choices[key], losses[key] = best, diagnostics
    return choices, losses


def correction(train, now, channels):
    """Conditional on observed signals. Missing values add no innovation."""
    if not train:
        return 0.0
    n = len(train)
    cols, query = [np.ones(n)], [1.0]
    for name in channels:
        if name not in now:
            continue
        pos = [i for i, (row, _) in enumerate(train) if name in row]
        if len(pos) < 2:
            continue
        observed = np.array([train[i][0][name] for i in pos])
        center = float(observed.mean())
        col = np.zeros(n)
        col[pos] = np.clip((observed - center) / SCALES[name], -2.0, 2.0)
        cols.append(col)
        query.append(float(np.clip((now[name] - center) / SCALES[name], -2.0, 2.0)))
    x = np.column_stack(cols)
    residual = np.array([e for _, e in train])
    beta = np.linalg.solve(x.T @ x + 8.0 * np.eye(len(cols)), x.T @ residual)
    return float(np.dot(query, beta))


def resolve(row, release, actual):
    if date.fromisoformat(release) <= quarter_end(row["target"]):
        raise ValueError("outcome must follow the target quarter")
    if "actual" in row:
        raise ValueError("cannot overwrite a first release")
    return dict(row, release=release, actual=derive(actual))


def inputs(row, key, engine=False):
    values = row["features"]
    if engine and row.get("structural"):
        s = row["structural"]
        if key in s["informed"] and key in s["baseline"]:
            return dict(values, structural_change=s["informed"][key] - s["baseline"][key])
    return values


def adjust(row, settled, *, engine=False):
    """The correction target always uses the core issued at the earlier date."""
    estimates = {}
    for k in KEYS:
        train = [(inputs(r, k, engine), r["actual"][k] - r["core"][k]) for r in settled]
        now = inputs(row, k, engine)
        active = BY_TARGET[k]

        def calc(names):
            return row["core"][k] + correction(train, now, names)

        if engine:
            estimates.setdefault("hybrid", {})[k] = calc((*active, "structural_change"))
            continue
        variants = {
            "integrated": active,
            "bias": (),
            "plans": tuple(
                "province_intentions" if n == "province_execution" else n for n in active
            ),
        }
        for name in CHANNELS:
            variants["without_" + name] = tuple(n for n in active if n != name)
            variants["only_" + name] = (name,) if name in active else ()
        for variant, names in variants.items():
            estimates.setdefault(variant, {})[k] = calc(names)
    return {key: derive(v) for key, v in estimates.items()}


def forecast(history, issue, picked, signals, settled, structural=None):
    """Issue a forecast without accepting current outcomes or Bank projections."""
    q = quarter_index(issue)
    for i, row in enumerate(settled):
        if (
            row["issue"] != period(quarter_index("2015Q1") + i)
            or quarter_index(row["target"]) != quarter_index(row["issue"]) + 4
            or not quarter_end(row["target"])
            < date.fromisoformat(row["release"])
            <= quarter_end(issue)
        ):
            raise ValueError("future, duplicate or nonconsecutive training record")
    growth = rates(history, issue)
    watch = regimes.assess(history, issue)
    extra = {
        "province_execution",
        "province_intentions",
        "public_delivery",
        "factory_sales",
        "order_balance",
        "energy_exports",
        "machinery_imports",
    }
    if set(signals) - extra or any(not isfinite(v) for v in signals.values()):
        raise ValueError("unexpected or nonfinite signal")
    row = dict(
        issue=issue,
        target=period(q + 4),
        watch=watch,
        features=dict(signals, **watch["features"]),
        core=derive({k: predict(growth, k, picked[k]) for k in KEYS}),
    )
    methods = {
        m: derive({k: predict(growth, k, m) for k in KEYS}) for m in ("persist", "ar", *SPECS)
    }
    methods["anchor"] = {"CPI": 2.0}
    methods.update(core=row["core"], **adjust(row, settled))
    if structural is not None:
        if set(structural) != {"baseline", "informed"}:
            raise ValueError("only the two structural comparators are allowed")
        structural = {
            name: {
                k: v for k, v in (arm or {}).items() if k in ALL and v is not None and isfinite(v)
            }
            for name, arm in structural.items()
        }
        # Kept separate. The earlier structural simulator uses archived staff history.
        row["structural"] = structural
        methods.update(structural)
        methods.update(adjust(row, settled, engine=True))
    point = methods["integrated"]
    bands = {
        k: intervals.estimate(
            history, k, point[k], [r["point"][k] - r["actual"][k] for r in settled]
        )
        for k in ALL
    }
    return dict(row, point=point, interval=bands, methods=methods, resolved=len(settled))
