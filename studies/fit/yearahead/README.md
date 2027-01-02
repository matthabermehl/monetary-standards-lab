# What could Canada’s forecasters see a year ahead?

**A modest GDP improvement and a large investment miss.** Across 15 overlapping annual outcomes, correcting the simple forecast for past errors, investment momentum and stress, local spending and industry releases reduced the average GDP error from 0.778 to 0.755 percentage points. Adjusting for previous misses alone reached 0.764. The integrated forecast identified just one of eight business investment declines. The archive supports keeping a small forecast and a separate set of warnings. Canadian historical validation remains open.

[Issue a single forecast](issue.md) · [Decisions before the joint comparison](design.md) · [Release dates and definitions](accounts.md) · [Reproduce the tests](#reproduce-the-tests)

## A forecast as it would have looked

On September 30, 2018, the latest complete accounts covered 2018 Q2. A forecaster had to predict the change from 2018 Q3 to 2019 Q3, with both endpoints still unknown. Here is the last graded forecast. The original release on November 29, 2019 supplied both real levels for scoring.

| Quantity | Integrated forecast | Nominal 80% range | Nominal 95% range | First release |
|---|---:|---:|---:|---:|
| Real GDP growth | 2.20% | 0.26 to 4.15 | −3.24 to 7.65 | 1.65% |
| All-items inflation | 2.04% | 0.98 to 3.10 | 0.20 to 3.88 | 1.94% |
| Business structures and equipment growth | 3.23% | −9.33 to 15.78 | −25.28 to 31.74 | 3.43% |

The forecast covers a full year from each quarter end. The calculation takes five steps from the latest observation. We reconstructed 19 issues from March 2015 to September 2019. The final four have no outcomes in this study. Fourteen outcomes were available at the final issue. We used the fifteenth for scoring only. No Canadian observation beyond 2019 Q3 enters the exercise.

## What earns a place in the forecast?

1. **Use one dated national history.** At the opening issue, test the simpler specifications first on 35 earlier windows in the then-available history. Require a 5% error reduction and improvement in three of four ending quarters before adding complexity. Freeze the choices, then update their estimates quarterly. This selected historical mean annual growth for GDP, household consumption, business and residential investment, government consumption and exports. Government investment uses the last five years. Imports use a regularized regression on earlier imports, consumption and business investment. CPI uses 2%. Subtract GDP growth from consumption growth for the gap. These are direct forecasts of rates. Chained volumes need not add up.
2. **Test new information against that core.** At each issue, estimate the [correction](model.py) using only errors already published. Forecast errors relate to the original core calls. Include a constant, scale signals in fixed economic units and shrink the coefficients toward zero. An unobserved series adds nothing. The first five issues have no settled errors. Only nine scored calls can use more than the constant, and the last scored call has just ten training errors. Archived staff forecasts never train an equation.
3. **Keep the operational version small.** The [standalone command](issue.md) accepts only the nine dated level series. Use the richer specification as a challenger and record warnings alongside both. The choice to prefer simplicity after this comparison needs a fresh test. It does not replace the original integrated result.

### Mean absolute errors in percentage points

Every cell uses the same 15 first releases, except the final column which rescores the integrated forecasts against the November 2019 vintage with CPI held fixed. Lower is better. Dashes mark missing or differently defined staff series.

| Annual growth or gap | Simple core | Integrated | Rolling simulation | With currency and orders | Bank staff | Integrated rescored |
|---|---:|---:|---:|---:|---:|---:|
| GDP | 0.778 | 0.755 | 1.139 | 1.128 | 0.543 | 0.876 |
| Household consumption | 0.913 | 0.891 | 0.964 | 0.985 | — | 1.038 |
| Consumption less GDP | 0.454 | 0.537 | 0.778 | 0.889 | — | 0.556 |
| CPI | 0.371 | 0.401 | 1.722 | 1.664 | 0.330 | 0.401 |
| Business structures and equipment | 6.515 | 6.920 | 6.140 | 6.209 | — | 7.532 |
| Residential structures | 3.109 | 3.051 | 7.654 | 7.800 | 2.978 | 2.891 |
| Government consumption | 0.574 | 0.651 | 3.028 | 2.921 | — | 0.682 |
| Government fixed investment | 4.166 | 4.527 | 12.621 | 14.998 | — | 5.556 |
| Exports | 1.955 | 1.957 | 2.058 | 2.069 | 2.886 | 1.726 |
| Imports | 3.386 | 3.419 | 1.866 | 1.860 | 2.125 | 2.894 |

Both simulation columns and the investment decline counts below use 32 worlds under uniform shocks. They rely on historical Bank information released later and a calibration with revised inputs. The [rolling simulation](structural.md) uses the fiscal model and the rolling study's archived information branch. The second version changes exchange rates and foreign order pressure. The two versions and two shock distributions completed 2,432 paths. Staff vintages align by issue quarter and horizon. Internal cutoff dates are unknown, and the staff archive was released later. The simulation uses its consumption deflator for CPI and household imports for total imports. Treat those comparisons as approximate. The [uninterrupted joint simulation](longrun.md) uses information arriving over the forecast horizon and belongs in a separate historical test. The existing calibration failures remain.

The integrated point improved over the core only for GDP, consumption and housing. Only the housing advantage survived every single target-year omission, and the constant correction alone did better there at 3.007. These omissions rescore existing calls, leaving all earlier training histories intact. For GDP, removing 2018 reversed the gain (0.945 versus 0.903). A direct regression on GDP's own growth scored 0.743 without shrinkage and 0.727 with it. Carrying last year's growth forward scored 1.207. No post-test substitutions enter the table.

### Local information and the variables we can drop

* **[Provincial intentions](provinces.md).** Apply the same rules to ten provinces, keeping construction and equipment separate. Give local experience more weight as completed observations arrive. Local asset mixes and dated estimates differ. Across 30 province-years, published plans won at 7.25 points of average error against 7.45 for partial pooling, 7.56 for full pooling and 9.03 for local histories alone. Three years cannot support ten independent equations. The plans are nominal and exclude housing. The latest release can be nine months old.
* **[Public delivery](delivery.md).** BC budget updates, Toronto projections and Halifax bookings require different calculations because they report different stages. Use the discrepancy with the plan once, without adding these amounts to Canadian spending. Dropping this signal reduced GDP error by 0.012 points. Dropping the provincial execution signal reduced it by 0.002. These signals changed seven and five scored calls respectively. Local accounting gains can disappear nationally.
* **[Industry](industry.md).** Compare real manufacturing sales, orders net of sales, nominal energy exports and machinery imports from 114 dated monthly tables. Removing investment stress raised GDP error by 0.017 points. Order balance reduced GDP error by 0.009 points conditional on the other signals. Factory sales and energy exports added no GDP gain. Removing machinery imports reduced business investment error by 0.026. Prices, foreign-currency revaluation, equipment reuse and multiyear project schedules can make a headline dollar change misleading.
* **[Fiscal mechanism](bids.md).** A shared federal coupon can shut off foreign bids for regional bonds. Smoothing the threshold appeared to improve public investment until we removed the issue that motivated the test. Switching to the regional coupon caught two more declines solely by changing the estimated starting levels. Feeding the simulated change back into the integrated regression left GDP error at 0.755 and raised government investment error to 4.741.

These removal tests refit the correction each time. They assess incremental forecast value in this small sample. They cannot establish the economic importance of a variable or an intervention's causal effect.

## Can it see a turn?

**Business investment remains the hard failure.** The integrated forecast gave four false alarms alongside its one hit. The baseline rolling simulation caught six of eight declines with four false alarms. Under downturn shocks that fell to five hits and five false alarms. A separate [earlier test](early.md) selected equations using the 2014 Q1 history. Its four 2014 forecasts missed every 2015 business decline, averaging 12.47 points of error. Repeating annual growth caught all four and missed by 7.78 points. No execution data from later years entered those calls.

Two exploratory GDP tests ask different questions. We added them after examining the joint results.

* **Faster or slower than the latest published year?** Integrated forecasts got 13/15 right, the core 11/15 and staff 13/15. A constant 2% GDP forecast got 14/15 and missed by only 0.590 points. Constants of 1.50%, 1.75%, 2.25% and 2.50% got 14, 14, 13 and 11 right. A return toward average growth explains much of the apparent skill. GDP grew in every measured year, ranging from 0.88% to 3.74%.
* **Did annual growth rise or fall between successive target quarters?** The rolling simulation got 11/14 right under both shock laws, with or without the new currency and order assumptions. Staff got 7/14 and the integrated forecast 5/14. After revisions those counts were 10, 8 and 6. The simulation got only two of the four changes of at least half a point right. The previous target is still unobserved at the next issue. This comparison grades a sequence of forecasts for different dates, never a forecast anchored on a future actual.

Test the change in simulated growth prospectively alongside the simple level forecast. Preserve both forecasts before decoding any new release. The overlapping windows and common simulated paths leave very few independent episodes.

## When to reconsider

[Regime rules and calendar](regimes.md) · [Uncertainty and revisions](intervals.md)

| Review time | Inputs and decision |
|---|---|
| On announcement and monthly | Track policy rates, guidance, funded commitments, procurement and deliveries. Check CPI and the four monthly activity series as they arrive. Separate spending from a funding announcement. |
| Each quarter end | Refresh all nine histories. Flag two consecutive business investment falls. Clear after two non-declines. Retain the previous state on a mixed pair. Keep six-month business and housing growth visible. Flag complete-quarter inflation below 1% or above 3%. |
| Survey releases and quarterly review | Replace provincial plans with preliminary estimates and first actuals at publication. Keep the original vintage, asset mix and age. |
| On revision and each December | Check definitions, prices and benchmark changes. Score the first release once and store any later score separately. |

The investment alert caught four of eight declines and gave five false alarms, exactly matching annual sign persistence. All nine scored alerts came from one episode. The inflation watch fell below range once. These are prompts to reassess. They do not justify a different set of fitted equations for each state.

The [error bands](intervals.md) start with 44 historical five-step errors from a simple proxy available in each vintage. Integrated forecasts append only released errors. The standalone command uses just the proxy. In the integrated test the nominal 80% ranges covered 15/15 GDP outcomes at an average full width of 3.81 points, 11/15 consumption outcomes at 2.44, 15/15 CPI outcomes at 2.12 and 13/15 business outcomes at 23.84. The 95% GDP width was 10.81 points. All 95% bands used the largest error in each quarter group. These are approximate error bars. Fifteen overlapping outcomes cannot establish their calibration.

## Reproduce the tests

Use the repository's Python environment. Keep archives, forecast records and individual paths outside the checkout. Prepare the [dated national accounts, CPI and Bank archive](accounts.md#reproduction), [early releases](early.md#reproduction), [industry tables](industry.md) and [provincial records](provinces.md#reproduce). Use the same external directory for `WORK` and `scratch`. The [delivery inputs](delivery-summary.json) are derived corrections with source references. Follow the [simulation instructions](structural.md#reproduction) before using `--engine`. The [bid experiment](bids.md#reproduction) is separate.

```sh
python3 -B -m unittest discover -s studies/fit/yearahead -t . -v
python3 -B -m studies.fit.yearahead.replay "$scratch/bank-cache" "$scratch/releases" \
  "$CANADA_CPI" "$scratch" "$scratch/results" --engine --early
python3 -B -m studies.fit.yearahead.diagnostics "$scratch/results" \
  --archive "$scratch" "$scratch/bank-cache"
```

Use a fresh results directory. Omit `--engine` and the diagnostic's `--archive` to skip simulation, and `--early` to skip 2014. The replay recomputes dated indicators, checks cached exports, reconstructs path summaries and writes selection diagnostics, issued forecasts, outcomes, scores and the optional earlier comparison separately. The scores include bias, RMSE, directions, interval scores and widths, individual signals and omissions, quarter groups and target-year exclusions. Source notes above identify the original releases, transformations and reproduction limits. The analysis is independent of Statistics Canada and the Bank of Canada.
