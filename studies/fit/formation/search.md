# Where the Canadian calibration fails

**Zero of 604 settings met the eight criteria.** Four errors persist across all 1,208 candidate batches even if the Monte Carlo precision requirement is set aside. Consumption growth, GDP growth and CPI inflation are too volatile, and CPI inflation is too low. The average gap between consumption and GDP growth is inside the tolerance in every batch. That gap by itself provides little evidence for choosing a parameter setting.

## How far away was the closest result?

Each entry is the smallest absolute error for that statistic across the pooled search and confirmation batches of its shock law. Different entries may come from different candidates. The limit is 0.20 percentage points per statistic. The figures describe the tested settings. They do not bound what a different search could find.

| Statistic | Uniform, 546 batches | Downturn, 662 batches | Direction |
|---|---:|---:|---|
| Consumption growth standard deviation | 0.329 | 0.331 | Too high |
| GDP growth standard deviation | 0.285 | 0.284 | Too high |
| Average CPI inflation | 0.606 | 0.538 | Too low |
| CPI inflation standard deviation | 0.740 | 0.717 | Too high |

## Which settings continued to the matched comparison?

The uniform search evaluated 273 candidates and the downturn search 331. The [selection rule](methods.md#what-counts-as-a-match) retains the best complete equal-weight diagnostic under each law. Both hit the upper bound of 0.006 on quarterly drift. Keep that boundary visible. Expanding it in response to this result would constitute a new experiment.

| Shock law | Drift | Technology scale | Demand scale | Cost scale | Search loss | Confirmation loss |
|---|---:|---:|---:|---:|---:|---:|
| Uniform | 0.006 | 0.00525 | 0.001125 | 0.00375 | 5.3771 | 5.5655 |
| Downturn | 0.006 | 0.00450 | 0.002250 | 0.00375 | 5.1339 | 5.4937 |

The two 32-world batches per candidate and the additional numerical derivative evaluations required 18,144 and 22,528 fiat histories respectively. Every path completed. A completed path may include firm defaults and a failed calibration score. Neither parameter set qualified in either batch.

| Through 2013 Q4 | Canada | Uniform search | Uniform confirmation | Downturn search | Downturn confirmation |
|---|---:|---:|---:|---:|---:|
| Mean consumption growth | 0.749 | 0.614 | 0.618 | 0.608 | 0.604 |
| Consumption growth SD | 0.463 | 0.839 | 0.839 | 0.868 | 0.866 |
| Mean GDP growth | 0.636 | 0.541 | 0.551 | 0.538 | 0.534 |
| GDP growth SD | 0.639 | 1.044 | 1.051 | 1.058 | 1.047 |
| Mean growth gap | 0.113 | 0.073 | 0.067 | 0.070 | 0.070 |
| Growth gap SD | 0.631 | 0.656 | 0.661 | 0.672 | 0.674 |
| Mean four-quarter inflation | 1.940 | 1.089 | 1.024 | 1.122 | 1.048 |
| Inflation SD | 0.919 | 1.731 | 1.695 | 1.694 | 1.692 |

Growth and inflation are percentages. Gaps and standard deviations are in percentage points. All selected batch Monte Carlo standard errors are below 0.10 points. The [calibration file](calibration.json) includes the training measurements, evidence, search configuration, selected parameters and profiles. To reproduce the four persistent misses from the external search records, run this after the [fit command](methods.md#reproduce).

```sh
python3 -B - "$scratch/formation-search" <<'PY'
import json, sys
from pathlib import Path
for law in ("uniform", "downturn"):
    data = json.loads((Path(sys.argv[1]) / f"{law}-formation.json").read_text())
    rows = [candidate[phase]["by_moment"] for candidate in data["fit"]["candidates"]
            for phase in ("search", "replay")]
    for key in rows[0]:
        errors = [s[key]["residual"] for s in rows]
        if min(map(abs, errors)) > .20:
            print(law, len(rows), key, min(errors, key=abs))
PY
```
