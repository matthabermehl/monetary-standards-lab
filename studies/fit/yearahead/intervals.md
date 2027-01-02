# How much can a year-ahead forecast miss by?

**The 95% band depends heavily on a handful of large errors.** At the first issue in 2015 Q1, the GDP band extends 5.24 percentage points on either side of the point forecast. Pooling all quarterly errors gives 4.77 points instead. For business structures and equipment those figures are 28.52 and 27.66 points. Neither method can establish 95% coverage from this short record.

## What was available at the forecast date?

For an issue at the end of quarter *q*, the forecast covers growth from *q* to *q + 4*. Even the starting level for that calculation is unknown. The latest published national accounts cover *q − 1*.

1. **Before any forecast has settled**, use an error history for a simple reference forecast. On the history available at this issue, compute year-over-year rates starting in 1998 Q1. For each historical issue, forecast the rate one year ahead with the mean of the preceding 20 quarterly rates, ending the quarter before that historical issue. Subtract the historical outcome. This gives 44 errors for targets in 2004 Q1 through 2014 Q4. The gap uses household consumption growth minus GDP growth throughout.
2. **As results arrive**, append the model's own point forecast minus the first published outcome, starting with the 2016 Q1 target released May 31, 2016. Even CPI waits for the common accounts release. The first five issues therefore have no model errors. The last scored issue in 2018 Q3 has ten. Historical reference errors use each issue's updated training vintage. They approximate earlier forecasting difficulty and can include revisions already known at the current issue. They are not archived forecasts made in 2004–14.
3. **Allow for overlapping years** by separating errors by the quarter in which the target year ends. Within each group, take the absolute errors in ascending order and select rank ⌈0.80 × count⌉ or ⌈0.95 × count⌉, counting from one. Average the four resulting distances and add and subtract that distance from the point forecast. Each group uses non-overlapping growth years. Training windows, economic shocks and publication revisions can still connect those errors.

For GDP the initial 80% distance is 1.84 points, or 1.91 with all errors pooled. The corresponding business distances are 10.75 and 12.04. The forecast records retain both pooled distances in `pooled80` and `pooled95`. The main calculation gives each ending quarter equal weight. With 11 to 14 errors per group over the scored issues, the 95% distance always uses the **largest** absolute error in each group. The count `n` is a row count. Treating it as independent years would overstate precision.

These symmetric bands describe potential misses against the first release. They cannot separate model bias, future shocks, uncertainty about the starting quarter or measurement error. They can be too wide for an accurate forecast and too narrow when the model misses systematically. Judge the nominal levels by coverage **and** width across dated forecasts. With only 15 overlapping scored targets, a single miss moves measured coverage by 6.7 percentage points.

## How much did the published outcome change?

[Statistics Canada’s historical expenditure releases](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) let us measure a second source of uncertainty. Recompute the same four-quarter growth rate in each vintage, including its own base quarter. A revision equals the later rate minus the first rate. For example, 2018 Q3 business growth moved from **+3.38%** on November 30, 2018 to **−0.84%** on November 29, 2019. That second estimate was unavailable even at the last forecast date in September 2019.

This table follows the same 11 target years ending from 2016 Q1 through 2018 Q3. The first two columns give mean absolute changes in percentage points. The last retains direction.

| Real series | After one more release | After four more releases | Mean signed change after four |
|---|---:|---:|---:|
| GDP | 0.079 | 0.094 | +0.028 |
| Household consumption | 0.105 | 0.124 | +0.076 |
| Residential structures | 0.318 | 0.730 | −0.425 |
| Business structures, machinery and equipment | 0.710 | 1.266 | −0.687 |
| Imports | 0.247 | 0.428 | +0.255 |
| Exports | 0.315 | 0.306 | +0.147 |
| Government consumption | 0.256 | 0.326 | +0.218 |
| Government fixed investment | 0.545 | 3.726 | +3.726 |
| Household consumption growth minus GDP growth | 0.133 | 0.158 | +0.048 |

All 11 government fixed investment revisions after four releases were upward. For 2017 Q4 first-reported growth was 3.77% on March 2, 2018 and reached 12.14% on March 1, 2019. This short, overlapping sample includes changes in reference prices. It cannot establish a lasting revision bias. The archive supplies no comparable CPI revision series here.

A forecast error against a later release equals its original error **minus** the revision. Adding revision magnitudes or variances to the bands would ignore the dependence between the two and risk counting measurement uncertainty twice. Revision statistics never enter the forecast.

## Reproduce the checks

Use the [archived inputs and paths](accounts.md#reproduction) outside the checkout. From the repository root run the following commands. A zero centre makes the upper endpoints equal to the distances used in the opening examples.

```sh
python -B -m unittest studies.fit.yearahead.test_intervals
python -B -m studies.fit.yearahead.intervals "$scratch/releases" > "$scratch/revisions.json"
python -B - "$scratch/bank-cache" "$scratch/releases" "$CANADA_CPI" <<'PYTHON'
from pathlib import Path
import sys
from studies.fit.yearahead import accounts, intervals

histories, _, _ = accounts.load(*map(Path, sys.argv[1:]))
for key in ("Y", "B"):
    print(key, intervals.estimate(histories["2015Q1"], key, 0., []))
PYTHON
```

The [code](intervals.py) reports all 35 release pairs with dates. The `by_issue` summaries include only pairs already public at each quarter end, starting with the 2014 Q4 reference period. The retrospective `scored_targets` section includes 14 targets with a following release and 11 with a fourth later release. The table uses `common_targets` so that the comparison holds the target years fixed. The last available release covers 2019 Q3. The [November 2019 rescore](accounts.md#measurement) instead uses a single vintage for all 15 targets, giving older targets more time to change.

Adapted from Statistics Canada national accounts releases under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). The calculations and interpretation are the research project’s own.
