# Renewal study measurement

## Conversion from production lots to consumption units

Use quarters 1997 Q1 through 2013 Q4 from the November 28, 2014 vintage of [Statistics Canada's expenditure accounts](../canada/README.md). The window contains 68 levels and 67 changes. The cutoff is a reference-period cutoff. The single release contains revisions to the training observations that were unavailable in their original quarters.

Let `s` be the quarterly ratio of nominal household consumption to nominal GDP and let `R` be the ratio of the two real growth factors over the window. The growth factor of the household deflator relative to the GDP deflator is `D = (s_end / s_open) / R`. This uses changes within each chained-volume series.

A production lot delivers `z` household consumption units at unit price `P / z`. The first-order two-price approximation uses the equally weighted mean nominal consumption share `s_mean` over all 68 quarters. It gives `log(D) = −67 × (1 − s_mean) × log(1 + g)`, where `g` is quarterly conversion growth. Solving for `g` gives `D^[−1 / (67 × (1 − s_mean))] − 1`. The same approximation underlies the earlier setting. [Growing model](../growing/README.md)

| Quantity | Training estimate |
|---|---:|
| Opening nominal household consumption share | 55.346% |
| Closing nominal household consumption share | 54.250% |
| Mean nominal household consumption share | 54.045% |
| Increase in real consumption relative to real GDP | 7.887% |
| Change in household deflator relative to GDP deflator | −9.146% |
| Quarterly conversion growth | 0.311990% |
| Frozen control | 0.305000% |

The relative-price proxy can reflect trade, composition and relative productivity. It supplies no independent estimate of physical quality improvement. The control keeps its original parameter. No outcome comparison is used to select the training setting.

## Annual productivity timing

The reference path uses revised business-sector multifactor productivity and compensation-weighted labour input to build an annual contribution after accounting for hours. For simulation quarters in year `t`, the existing path uses the change from `t−3` to `t−2`. The sensitivity uses the change from `t−2` to `t−1`. Both spread the annual contribution evenly over a year, remove the same opening-basket Fisher conversion effect, apply the same 0.75 labour elasticity and take the same previous-quarter employment and hours covariates.

| Covariate window | Last annual reference year, `t−2` / `t−1` | Compounded efficiency change, `t−2` / `t−1` | Largest absolute quarterly growth difference |
|---|---:|---:|---:|
| 1997 Q2 through 2013 Q4 | 2011 / 2012 | −5.191% / −6.131% | 1.352 pp |
| 1997 Q2 through 2019 Q3 | 2017 / 2018 | −5.445% / −5.245% | 1.352 pp |

Quarterly efficiency growth differs in all 67 training quarters and all 90 quarters of the longer comparison. The comparison ends in 2019 Q3 and uses covariates alone. A prior-year reference period can still have a publication date after the model quarter. These revised inputs support a timing sensitivity. A real-time comparison would require dated releases appropriate to each simulation quarter.

## Investment coverage

At 1997 Q1, gross fixed capital formation is 19.858% of nominal GDP and 20.812% of the closed domestic basket formed by household consumption, government consumption and gross fixed capital formation. The model's opening investment share of 20.810% tracks the latter denominator. Broad gross fixed capital formation includes residential, government and non-profit investment.

The [nonresidential capital archive](../labour/capital.py) reports national annual investment of CAD 202,281 million in 1997 and CAD 360,543 million in 2013, both at constant 2017 prices. That is a 78.239% increase within the nonresidential series. The opening share would require a comparable 1997 Q1 current-price nonresidential numerator. The annual constant-price series and quarterly nominal GDP have different units, price bases and reference periods. The archives used here leave the comparable share unmeasured.

## Offline replay

Run from the repository root, passing existing private archives. The report includes checked SHA-256 fingerprints for the two vintage slices and their metadata. The labour loader validates the covariate archives and records their level fingerprints. The price calculation reads the November 2014 vintage file alone and selects reference periods through 2013 Q4 before validating values.

```sh
python -B -m unittest discover -s studies/fit/renewal -p test_measurement.py -v
python -B - "$CANADA_SHARES" "$CANADA_WDS" "$CANADA_LABOUR" <<'PY'
from dataclasses import replace
import json
from pathlib import Path
import sys

from studies.fit.growing.model import Parameters
from studies.fit.labour.replay import inputs
from studies.fit.renewal.measurement import basis, timing

shares, wds, labour = map(Path, sys.argv[1:])
data, fingerprints = inputs(labour)
report = basis(shares, wds, data)
p = replace(Parameters(), conversion_growth=report["conversion_growth"])
report["labour_levels_sha256"] = fingerprints
report["timing"] = {n: timing(data, p, horizon=n) for n in (67, 90)}
print(json.dumps(report, indent=2, allow_nan=False))
PY
```
