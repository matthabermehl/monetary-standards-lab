"""Compare the live one-asset replay with the settled two-household fiat model."""
from fractions import Fraction as F
import json
import math
import os
from pathlib import Path
import subprocess

from .fiat import FiatConfig, simulate
from .replay import REVISION


def solve():
    for name in ("HANK_SOURCE", "HANK_PYTHON"):
        if not os.environ.get(name):
            raise RuntimeError(f"set {name} as described in benchmarks/independent/README.md")
    args = [os.environ["HANK_PYTHON"], "-I", "-B", Path(__file__).with_name("replay.py"),
            "--source", os.environ["HANK_SOURCE"]]
    return json.loads(subprocess.check_output(args, text=True, timeout=180))


def summarize(path):
    if len(path) != 4 or not all(map(math.isfinite, path)):
        raise ValueError("need four finite responses")
    return dict(quarterly_pct=path, impact_pct=path[0], sum_pct_quarters=sum(path))


def sign(x):
    return (x > 0) - (x < 0)


def compare(reference):
    steady = dict(output=1, consumption=1, asset_supply=5.6, household_assets=5.6,
                  real_rate=.005, tax=.028, borrowing_floor=0.)
    expected_shock = dict(variable="Z", impact_level=.001, persistence=.8, horizons_quarters=[80, 160])
    if (reference["upstream_revision"] != REVISION or reference["shock"] != expected_shock or
            any(not math.isclose(v, reference["steady_state"][k], abs_tol=1e-7) for k, v in steady.items())):
        raise ValueError("different shock, source or steady state")

    report = {}
    for mode, model in (("sticky", "upstream_sticky"), ("flexible", "flexible_real")):
        config = FiatConfig(price_mode=mode)
        rows = {}
        for multiple in (0, 1, F(1, 2), -1):
            path = tuple(multiple * F(1, 1000) * F(4, 5)**t for t in range(80))
            run = simulate(path, config)
            if not run.survived or len(run.quarters) != 80:
                raise ValueError("incomplete fiat path")
            for d, q in zip(path, run.quarters, strict=True):
                if (q.productivity != 1+d or q.debt != F(28, 5) or q.tax != q.interest or
                        q.scrappage or any(q.residuals.values())):
                    raise ValueError("unmatched shock, public budget, goods or settlement")
                if not multiple and (q.consumption, q.output, q.real_rate, q.price, q.tax) != (
                        1, 1, F(1, 200), 1, F(7, 250)):
                    raise ValueError("nonstationary fiat baseline")
            rows[multiple] = run.quarters[:4]
        report[mode] = {}
        for key, measure in (("C", "consumption"), ("Y", "output")):
            rates = {size: [float(100 * (getattr(q, measure) / getattr(b, measure) - 1))
                            for q, b in zip(first_four, rows[0], strict=True)]
                     for size, first_four in rows.items()}
            hank = summarize(reference["models"][model]["quarterly_percent"][key])
            fiat = summarize(rates[1])
            report[mode][key] = dict(
                fiat=fiat, hank=hank, fiat_negative=summarize(rates[-1]),
                same_impact_sign=sign(fiat["impact_pct"]) == sign(hank["impact_pct"]),
                same_sum_sign=sign(fiat["sum_pct_quarters"]) == sign(hank["sum_pct_quarters"]),
                opposite_quarters=[i for i, (x, y) in enumerate(zip(rates[1], hank["quarterly_pct"]), 1)
                                   if sign(x) != sign(y)],
                max_half_step_difference_pp=max(abs(x - 2*y) for x, y in zip(rates[1], rates[F(1, 2)])),
            )
    return report


if __name__ == "__main__":
    print(json.dumps(compare(solve()), allow_nan=False, indent=2))
