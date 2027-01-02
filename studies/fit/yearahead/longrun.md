# How closely did the uninterrupted model track annual growth?

The [PR #20 joint refit](../rolling/README.md#what-happened-after-recalibration)
missed annual real GDP growth by about 2.1 percentage points on average.
The small signed error in the consumption minus GDP gap hides misses of about
2 points in absolute terms. Both shock laws passed only the mean gap check
out of eight training checks. Keep this failed fit as a historical diagnostic.

**This run uses future information.** The [year-ahead simulations](structural.py)
start from the PR #19 fiscal model via [the published-information branch](../rolling/published.py).
The separate [joint replay](../rolling/joint.py) runs continuously for 90 quarters
with funded business imports and updated external inputs. Its [two-quarter lag](../rolling/foreign.py)
still lets the model use US demand, import prices and terms of trade through
q+2 by the end of q+4. Exclude these paths from prediction, model selection,
intervals and forecast rankings. Differences cannot isolate the effect of new information.

For each of the 15 overlapping windows from 2015 Q1 → 2016 Q1 through
2018 Q3 → 2019 Q3, compound the four quarterly growth rates **within each
world**, then average across 128 worlds per law. Use the model’s four-quarter
consumer deflator change as a CPI proxy. Compare to the same first-release
targets as the dated exercise. Errors are model minus release in percentage points.

| Measure | Uniform MAE | Bias | RMSE | Downturn MAE | Bias | RMSE |
|---|---:|---:|---:|---:|---:|---:|
| Real GDP | 2.096 | −0.137 | 2.589 | 2.111 | −0.144 | 2.600 |
| Household consumption | 0.648 | −0.197 | 0.751 | 0.664 | −0.203 | 0.763 |
| Consumer prices | 1.535 | −1.337 | 1.962 | 1.523 | −1.319 | 1.951 |
| Consumption minus GDP growth | 2.004 | −0.059 | 2.473 | 2.004 | −0.059 | 2.467 |

## Reproduce from the saved runs

From the repository root, run this Python snippet with the joint archive directory,
its calibration JSON, its report JSON and the year-ahead replay’s `outcomes.json`
as four arguments. It checks the archived summaries against the published files.
The [trajectory format](../labour/metrics.py) retains only these four quarterly
series, with index zero at 2015 Q1. No refitting is needed.

```python
import hashlib, json, math, sys
from pathlib import Path
from statistics import fmean, stdev

runs, calibration, report, outcomes = map(Path, sys.argv[1:])
rolling = Path("studies/fit/rolling")
for source, name in [(calibration, "joint-calibration"), (report, "joint-report")]:
    assert source.read_bytes() == (rolling / (name + ".json")).read_bytes()
fit = json.loads(calibration.read_bytes())
ref = json.loads(report.read_bytes())
assert ref["calibration_sha256"] == hashlib.sha256(calibration.read_bytes()).hexdigest()
actual = json.loads(outcomes.read_bytes())["first"]
dates = [f"{2015+i//4}Q{1+i%4}" for i in range(15)]
assert sorted(actual) == dates

for law, result in ref["results"].items():
    assert result["parameters"] == fit["fits"][law]["parameters"]
    for phase, start, stats in [
        ("training", 162001, result["training"]["estimates"]),
        ("development", 163001, result["development"]),
    ]:
        rows = json.loads((runs / f"{law}-{phase}.json").read_bytes())
        assert [r["world"] for r in rows] == list(range(start, start+128))
        for key, entry in stats.items():
            values = [r["sample"][key] for r in rows]
            assert entry["n"] == len(values)
            assert math.isclose(entry["mean"], fmean(values), abs_tol=1e-12)
            assert math.isclose(entry["mcse"], stdev(values)/math.sqrt(len(values)), abs_tol=1e-12)
    paths = [row["trajectory"] for row in rows]
    for path, row in zip(paths, rows):
        for key, rates in path.items():
            assert len(rates) == 19 and math.isclose(fmean(rates), row["sample"][key])
    errors = {k: [] for k in ("Y", "C", "CPI", "gap")}
    for i, date in enumerate(dates):
        model = {}
        for k in ("Y", "C"):
            model[k] = fmean(100*(math.prod(1+x/100 for x in p[k][i+1:i+5])-1)
                             for p in paths)
        model["CPI"] = fmean(p["inflation_4q"][i+4] for p in paths)
        model["gap"] = model["C"] - model["Y"]
        for k in errors:
            errors[k].append(model[k] - actual[date][k])
    for k, e in errors.items():
        print(law, k, fmean(map(abs, e)), fmean(e), math.sqrt(fmean(x*x for x in e)))
```
