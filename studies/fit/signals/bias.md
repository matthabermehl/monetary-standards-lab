# Why the rolling simulation undershot annual GDP growth

**The paths grew too slowly after the nowcast.** The [uniform fiscal baseline](../yearahead/structural.md) predicted 0.97% real GDP growth against 1.98% in the first releases. Revisions barely change the average gap. For targets in 2017 the gap reached 1.77 percentage points and widened after revision. Removing 2017 still leaves a 0.73-point shortfall. These are averages of overlapping four-quarter changes, grouped by target year. They do not measure calendar-year growth.

## Did an overestimated starting level explain it?

At issue quarter *q*, the most recent observation is *q−1*. The simulator estimates *q* and projects *q+4*. The [Statistics Canada vintage table](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) gives a first estimate of *q* later, then a new estimate in the first release for *q+4*. Use [the two levels from that latter release](../yearahead/accounts.md) to grade annual growth. Repeat with both levels from November 29, 2019. The last eligible reference quarter is 2019 Q3.

| Target | Forecast % | First % | Target effect | Base forecast | Base update | Error | Revised error |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2016 | 1.320 | 1.327 | +0.453 | −0.423 | −0.038 | −0.008 | +0.319 |
| 2017 | 1.205 | 2.971 | −1.829 | −0.002 | +0.065 | −1.766 | −1.967 |
| 2018 | 0.801 | 1.964 | −1.685 | +0.521 | +0.000 | −1.163 | −1.215 |
| 2019 Q1–Q3 | 0.418 | 1.537 | −1.548 | +0.408 | +0.021 | −1.119 | −1.264 |
| All 15 | 0.970 | 1.977 | −1.126 | +0.107 | +0.012 | −1.007 | −1.016 |

Effects and errors are in percentage points, forecast minus outcome. Rounding can affect sums. The mean absolute base forecast effect was 0.526 points and the mean absolute update was 0.069. The small signed averages hide offsetting misses.

Normalize **each path and each vintage separately** by its own *q−1* level. Denote the model's base and target ratios by *x, y*, the outcome ratios by *a, b* and the base ratio when *q* first appeared by *z*. Split the interaction equally by averaging the two orders of changing the endpoints.

* Target effect = `50 (y−b) (1/x + 1/a)`.
* Base forecast = `50 (y+b) (1/x − 1/z)`.
* Base update = `50 (y+b) (1/z − 1/a)`.

The terms sum to `100 (y/x − b/a)` within each world. Average over worlds before averaging issues. This convention avoids comparing model lots with Canadian dollars or mixing price bases. The update includes revisions to the common anchor. The target effect can include errors carried forward from the nowcast.

For **2017 Q2**, the model put the 2016 Q2 base 0.185% above the previous quarter. The August 31, 2016 release showed −0.405%, updated to −0.344% on August 31, 2017. The model's target was 1.971% above the anchor against 3.388% in that release. The three effects were −1.418, −0.607 and +0.063 points. For **2017 Q3**, the two base terms instead offset 0.903 points of a 2.910-point target shortfall.

## Where the growth went

Rebase each projected year at *q* and measure each quarter's change as a percentage of that opening. Across the four 2017 targets, the model added **0.428, 0.424, 0.147 and 0.206** points, compared with **0.556, 0.923, 0.763 and 0.730** in the first releases. For the year ending 2017 Q4, the simulation even subtracted 0.366 points in Q3 when the release added 0.391.

The [model accounts](../public/volume.md) permit an exact breakdown. For each quarter multiply each Fisher contribution by the previous chained GDP level divided by the year's opening level, then sum. The Canadian releases used here supply component volume growth, without all the nominal weights and cross-valuations needed for this calculation. The two scale columns show Canadian growth multiplied by the **simulated** opening nominal share for each issue. They are rough comparisons, **not official Canadian contributions**.

| Percentage points | Model, all | Canadian growth at model weights, all | Model, 2017 | Canadian growth at model weights, 2017 |
|---|---:|---:|---:|---:|
| Household consumption | +0.889 | +1.481 | +1.245 | +2.219 |
| Government consumption | −0.160 | +0.417 | −0.159 | +0.347 |
| Private fixed investment | −0.374 | −0.079 | −0.636 | +0.385 |
| Government investment | −0.091 | +0.010 | −0.096 | +0.031 |
| Exports less imports | +0.055 | +0.132 | −0.124 | −0.903 |
| Inventory contribution | +0.651 | unknown | +0.975 | unknown |
| Unmatched Canadian growth | — | +0.016 | — | +0.893 |

In 2017 household consumption grew 2.03% against 3.62%. Housing fell 4.62% and business structures and equipment fell 3.18% while the releases showed increases of 3.36% and 1.92%. Government consumption fell 0.76% against growth of 1.79%. Public labour contributed zero, procurement −0.152 points and depreciation −0.007. Inventory accumulation added 0.975 points to modeled growth, leaving only 0.230 points from all other entries combined. That subtraction holds every other entry fixed. A change to inventory policy could also change production and sales.

Imports in this branch are household goods. Their positive consumption entry exactly offsets the negative import entry. The Canadian comparison covers total imports. The private investment scale calculation uses housing, business structures and equipment, and intellectual property. The unmatched term absorbs missing nonprofit activity and inventories, different weights and coverage, chaining and any statistical discrepancy. It cannot identify the Canadian inventory contribution. The near-zero overall residual masks issue values between −1.47 and +1.33 points.

The [conditioning rules](../rolling/published.py) update order plans, price history and the currency anchor using [dated Bank histories](../rolling/bank.md). They leave paid transactions intact. Population and market and public staffing hours stay flat across all 480 five-quarter paths. Actual market utilization can vary. These constraints and the weak growth of domestic expenditure motivate [separate interventions](mechanism.py). Accounting alone cannot tell how much any single change would recover. The frozen calibration, repeated histories and 15 overlapping outcomes make this a retrospective diagnosis.

## Reproduction

Prepare the fourteen [fiscal inputs](../fiscal/reproduction.md) as positional arguments and the [year-ahead run](../yearahead/README.md#reproduce-the-tests). Set `results` to its score directory, `scratch` to the external working directory and `out` to a new private directory. The replay checks all five saved levels of every series for all 32 uniform worlds at each scored issue, the saved GDP forecast, release dates and both vintages of the eight real outcomes. Keep individual paths and release data outside the repository.

```sh
umask 077
python3 -B -m unittest studies.fit.signals.test_bias -v
python3 -B -m studies.fit.signals.bias "$@" "$out/paths.jsonl" --jobs 2 \
  --bank "$scratch/bank-cache" --engine "$scratch/engine" \
  --releases "$scratch/releases" --final "$results" > "$out/report.json"
```

Average the issue rows equally, filtering by `target` year for each subgroup. The `bridge` terms, quarterly `steps`, model `fisher` entries and comparison `proxy` are already in percentage points. Annual model rates average within-world ratios. Ratios of the displayed mean path levels can differ.
