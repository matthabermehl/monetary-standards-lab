# Does the simulation improve a simple GDP forecast?

## Rules recorded before calculating the combinations

The [previous comparison](../yearahead/README.md#can-it-see-a-turn) found a promising direction count in already studied Canadian development data. These rules were written after that finding. Rescoring these same years cannot confirm a new discovery.

Let **C** be the expanding mean of annual real GDP growth rates through the previous quarter in the current release. Let **S** be the [rolling baseline simulation](../yearahead/structural.md) forecast, averaging the 32 matched uniform worlds. Each point forecasts the percent change in real output from issue quarter *q* to *q+4*. Each adjustment is in percentage points.

1. **Primary** — add the change in simulated growth to the current core, `C[q] + (S[q] − S[q−1])`. The two simulations cover different years. This is a change in forecasts across adjacent issues, not a revision for the same target. It neither adds to the last published annual rate nor uses the still unknown previous target. Use the core at the opening issue.
2. **Trailing year** — add the deviation of S from the mean of up to four preceding S forecasts. This carries several recent changes with declining weights and avoids accumulating drift indefinitely. Use the core at opening.
3. **Shrunk change** — multiply the primary adjustment *d* by a coefficient learned only from already released first outcomes for earlier pairs. Use `sum(d × (actual − C)) / (sum(d²) + 2)` clipped to [0, 1]. The penalty corresponds to eight prior half-point moves with zero gain, using the earlier study's eight-observation shrinkage convention and half-point large-move scale. The bounds restrict the response to interpolation between the core and primary. With no matured pairs the coefficient is zero. This is a sensitivity test, without selecting a weight using final scores.

Compare first-release mean absolute errors on the **14 issues with a preceding simulation**, retaining all 15 scored calls separately. Check RMSE, mean signed error (forecast minus actual), accuracy relative to last published growth, and the direction and size of differences in consecutive calls against consecutive outcomes. A flat call earns no directional hit. Keep the initial forecast as the left endpoint for the first difference. Compare the unchanged integrated, bias-only, core, simulation, 2%, persistence and archived Bank staff projections. Score the same calls against the fixed 2019 Q3 vintage separately. Measure coverage, mean width and interval score at 80% and 95% with [the existing proxy history](../yearahead/intervals.md) and each method's matured first-release errors. No Bank uncertainty estimates are inferred.

Remove each target year, each individual target and all issues under the [existing investment alert](../yearahead/regimes.md) in turn. Also report each target quarter of the year separately. Drop differences touching either excluded endpoint. Never bridge a gap, retrain after deleting scores or choose a winner to replace the primary.

## Results from the 14 paired issues

**The primary adjustment improved the direction count but increased forecast error.** It helped seven times and hurt seven times. The simulation can correctly anticipate a slowdown even when the simple forecast already undershoots growth. For the 2017 Q3 target, simulated growth fell from 1.78% to 0.96%. Adding the fall to the core cut the forecast from 2.39% to 1.56%. Canada slowed from 3.74% to 2.97%, so the adjustment more than doubled the absolute error. Those two observed rates enter the assessment only.

Errors are in percentage points. First-release scores cover 2016 Q2–2019 Q3. “Latest” counts correctly forecasting faster or slower annual growth relative to the last published year. “Adjacent” compares the change in successive forecasts with the change in successive outcomes. Both counts are out of 14. The revised column uses the [November 29, 2019 vintage](../yearahead/accounts.md). The last column adds the opening issue to the first-release test.

| Method | MAE | RMSE | Bias | Latest | Adjacent | Revised MAE | All 15 MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Core | 0.735 | 0.853 | +0.387 | 10 | 5 | 0.831 | 0.778 |
| Primary | 0.812 | 0.887 | +0.319 | 11 | 10 | 0.886 | 0.850 |
| Trailing year | 0.667 | 0.769 | +0.186 | 12 | 11 | 0.775 | 0.715 |
| Shrunk change | 0.765 | 0.867 | +0.373 | 10 | 7 | 0.841 | 0.806 |
| Simulation | 1.185 | 1.318 | −1.115 | 11 | 11 | 1.285 | 1.139 |
| Integrated | 0.710 | 0.859 | +0.184 | 12 | 5 | 0.809 | 0.755 |
| Bias only | 0.720 | 0.859 | +0.208 | 12 | 6 | 0.828 | 0.764 |
| Persistence | 1.187 | 1.386 | −0.169 | 0 | 7 | 1.226 | 1.207 |
| Fixed 2% | 0.571 | 0.735 | −0.037 | 13 | 0 | 0.668 | 0.590 |
| Bank staff | 0.492 | 0.634 | +0.117 | 12 | 7 | 0.598 | 0.543 |

Persistence always ties the latest published rate. The fixed 2% forecast never calls an adjacent move. Errors in the size of the adjacent change averaged 0.448 for the core, 0.480 for the primary and 0.402 for the trailing year. All three got just two of the four moves of at least half a point right. Revised adjacent counts were 6, 9 and 10 respectively. The first nonzero shrinkage weight came in 2016 Q3, after the first paired result became public. Only nine pairs were available to estimate the last scored weight.

### How much does the episode matter?

| Targets or issues excluded | Pairs left for MAE | Core | Primary | Trailing year | Integrated | Fixed 2% |
|---|---:|---:|---:|---:|---:|---:|
| 2016 | 11 | 0.636 | 0.784 | 0.632 | 0.604 | 0.560 |
| 2017 | 10 | 0.769 | 0.730 | 0.576 | 0.649 | 0.411 |
| 2018 | 10 | 0.856 | 0.971 | 0.796 | 0.901 | 0.711 |
| 2019 | 11 | 0.692 | 0.768 | 0.667 | 0.697 | 0.600 |
| Investment alert | 5 | 0.772 | 0.750 | 0.598 | 0.559 | 0.376 |

Omitting 2017 targets reverses the primary result. No single first-release target does. The trailing adjustment beat the core by 0.031–0.135 points across single-target exclusions. It improved only two of four quarter-of-year groups. Removing 2016 leaves a first-release advantage of just 0.004 points, and revisions reverse it (0.690 versus 0.680). The nine alert issues form one continuous episode. Removing them leaves only four adjacent changes and no large moves. The fixed 2% forecast has smaller absolute error than the trailing adjustment in every row of this table. These overlapping years offer little support for choosing an adjustment prospectively.

### Uncertainty and availability

On paired first releases the core, integrated forecast and three combinations all covered 14/14 outcomes at both nominal levels. Mean full widths were 3.818 points at 80% and 10.830 at 95%. With no misses, the interval scores equal the widths. Against the revised vintage the 80% core, integrated and shrunk bands covered 13/14, the other two combinations 14/14. The historical proxy errors dominate these ranges. The 95% radii use the largest error in each quarter group. This record cannot establish calibration.

The core uses public [Statistics Canada releases](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101). The simulation uses historical columns through *q−1* from [Bank of Canada staff vintages](../rolling/bank.md) released about five years later, as well as an earlier calibration with revised inputs. It excludes staff projections. The staff comparator uses both projected endpoints in one vintage, with an unknown internal cutoff. Neither the combination nor the staff comparator can be reconstructed at issue time from those delayed archives. A prospective public test needs a simulation fed by contemporaneously available inputs. Save both the core and successive simulation forecasts, including their vintages and world definitions, before reading the next release. Record any change of inputs as a separate experiment. The four unmatched issues remain unscored.

## Reproduction

Run the [year-ahead comparison](../yearahead/README.md#reproduce-the-tests) with the simulation enabled. Supply its output and the same dated national accounts cache. Choose a fresh external output directory.

```sh
python3 -B -m unittest studies.fit.signals.test_combine -v
python3 -B -m studies.fit.signals.combine "$scratch/results" "$scratch/releases" "$output"
```

The command checks the core and persistence against each issue's levels, verifies both vintages of outcomes and rebuilds all 19 original integrated bands. It writes point forecasts and bands separately from scores. Use `forecast(core, structural, previous)` in [combine.py](combine.py) to calculate the primary point from the three percentage rates alone.
