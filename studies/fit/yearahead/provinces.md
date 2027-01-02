# What provincial plans tell us about investment

**The published plans beat the execution adjustment.** Across ten provinces and three survey years with a revised outcome, intentions missed annual growth by 7.25 percentage points on average. Sharing experience with other provinces brought the error down from 9.03 points for a purely local rule to 7.45. It still hurt the forecast in six provinces compared with using the plans directly.

Consider Ontario in 2016. The new plan suggested a 0.13% decline. A year earlier Ontario's first estimate had exceeded its plan by C$8.19 billion. Carrying some of that experience forward turned a small projected decline into 2.69% growth. Spending fell 6.03%. In Alberta the published plan and adjustment both anticipated a decline, but each missed its size by over seven points.

## How much information was available?

[Statistics Canada table 34-10-0278-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3410027801) separates **intentions** for the new survey year, a **preliminary** estimate for the preceding year and the **first actual** round for the year before that. For each province use all industries, public and private, in current C$ millions. Add construction and machinery and equipment once. The asset mix varies across provinces. Territories, housing, repair expenditures and intangibles are outside the sum. A province here means spending in that area, including businesses and multiple levels of government.

The growth figures below are percentages of the prior survey year. Each column uses its own opening estimate. The two forecast columns are alternative inputs to the [national forecast](design.md). Neither is a direct estimate of real business investment growth from the forecast quarter to the same quarter next year. Survey fiscal periods can differ from calendar years. Some spending has occurred by publication. There are just five distinct updates.

| Release and archived Table 2 | Quarter ends using this release | Plan | Adjusted | First actual growth |
|---|---|---:|---:|---:|
| [July 6, 2015](https://www150.statcan.gc.ca/n1/daily-quotidien/150706/dq150706a-eng.pdf) | 2015 Q3 to 2016 Q1 | −4.96 | −4.96 | −7.79 |
| [May 10, 2016](https://www150.statcan.gc.ca/n1/daily-quotidien/160510/dq160510a-eng.pdf) | 2016 Q2 to Q4 | −4.35 | −3.23 | −8.55 |
| [February 28, 2017](https://www150.statcan.gc.ca/n1/daily-quotidien/170228/dq170228c-eng.pdf) | 2017 Q1 to Q4 | +0.96 | +0.95 | +4.33 |
| [February 28, 2018](https://www150.statcan.gc.ca/n1/daily-quotidien/180228/dq180228b-eng.pdf) | 2018 Q1 to Q4 | +0.72 | +0.18 | — |
| [February 28, 2019](https://www150.statcan.gc.ca/n1/daily-quotidien/190228/dq190228c-eng.pdf) | 2019 Q1 to Q3 | +2.82 | +2.92 | — |

The first two quarters of 2015 have no comparable release. Keep a feature absent when a required asset is unavailable. All 280 requested historical amounts were published. The date comes from the table's release dimension. The web service timestamp can reflect a later refresh of the entire archive. The province and asset figures in the five archived releases agreed with the corresponding historical table values at published precision, including previous years repeated in later issues.

## One rule, two transitions

For each asset, learn two ratios separately from pairs that have already closed by publication day. Include results published that day. Divide total preliminary estimates by their corresponding total intentions for an execution ratio. Divide total first actuals by their corresponding total preliminary estimates for a revision ratio. Only paired observations with positive denominators qualify. The first ratio includes changes in reporting as well as changes in work. The second measures a change in the estimate for the same survey year. These records cannot identify how much work was cancelled, deferred or reclassified.

For each ratio, give the province's own experience the weight of its number of resolved years and the other nine provinces a fixed weight of two years. This imposed weight gives each side half the influence after two local observations. Use only the available side when the other has no history. With no pairs, retain the published amount. The first issue therefore has no adjustment. No province receives a separate coefficient or a discretionary shock.

1. Multiply the provisional opening by the revision ratio.
2. Multiply the plan by the execution ratio to project the first estimate.
3. Multiply that estimate by the revision ratio to project the first actual.
4. Sum the projected dollar amounts before calculating growth. Within one province and asset a common revision ratio cancels in growth. Across assets and provinces the weights can change.

For 2016 the ten provinces together planned a C$10.87 billion decline. The decline measured from first actuals was C$21.29 billion. Three observable changes account for the extra C$10.42 billion drop.

| Survey year | First estimate less plan | Revision of first estimate | Revision of opening | Surprise in dollar change |
|---|---:|---:|---:|---:|
| 2015 | +0.757 | −1.227 | +7.564 | −8.033 |
| 2016 | −2.855 | −8.789 | −1.227 | −10.417 |
| 2017 | −4.485 | +3.274 | −8.789 | +7.578 |
| 2018 | +6.432 | — | +3.274 | — |

Amounts in C$ billions, rounded separately. Add the first two columns and subtract the opening revision. The same revision reappears as the next year's opening revision with its effect reversed. In 2017 the opening fell far enough to turn a shortfall in spending into faster growth than planned.

## Rolling comparison

The first three numeric columns show total absolute errors as a percentage of spending in that round, before offsetting provincial errors. The last two give mean absolute growth errors in percentage points. For the ten-province sum, first aggregate dollars and then score one growth prediction per year.

| Rule | Opening, 40 | Preliminary, 40 | First actual, 30 | Province growth, 30 | Sum growth, 3 |
|---|---:|---:|---:|---:|---:|
| Repeat provisional opening | 4.21 | 8.58 | 9.33 | 8.85 | 6.89 |
| Published plan | 4.21 | 6.19 | 6.03 | 7.25 | 3.47 |
| All ten pooled | 4.85 | 6.26 | 7.02 | 7.56 | 3.75 |
| Local only | 5.26 | 8.13 | 9.19 | 9.03 | 4.09 |
| Other nine only | 4.85 | 6.29 | 7.35 | 7.82 | 3.81 |
| Partial pooling | 4.76 | 6.66 | 6.96 | 7.45 | 3.84 |

All methods use the same resolved cases per column. The other-nine rule excludes the target province from estimation while retaining its current plan and opening. After removing the shared first issue from scoring, growth error is 7.54 points for intentions and 7.84 for partial pooling over just 20 province-years. Both correctly classified 20 of the full 30 cases as decline or no decline. Always predicting no decline got 19 right. Provinces share shocks, and an annual release carried through several forecast quarters still provides just one annual observation.

| Province | Plan growth error | Partial pooling error |
|---|---:|---:|
| Newfoundland and Labrador | 1.50 | 2.95 |
| Prince Edward Island | 19.60 | 21.07 |
| Nova Scotia | 5.22 | 7.41 |
| New Brunswick | 13.93 | 10.93 |
| Quebec | 3.92 | 4.03 |
| Ontario | 6.20 | 6.58 |
| Manitoba | 7.58 | 7.50 |
| Saskatchewan | 3.71 | 3.40 |
| Alberta | 6.80 | 7.80 |
| British Columbia | 4.01 | 2.79 |

## Reproduce

Run from the repository root with a fresh private directory outside the checkout. The first command requests the historical issue members and bounded values from Statistics Canada's Web Data Service. The next checks request and response hashes offline and reproduces the same outputs.

```sh
python3 -B -m studies.fit.yearahead.provinces "$scratch" --capture
python3 -B -m studies.fit.yearahead.provinces "$scratch"
python3 -B -m unittest studies.fit.yearahead.test_provinces
```

`provinces.json` contains the two quarter-end features in percent. `provinces/diagnostics.json` retains each issue, outcome dates, asset and provincial calls, the decomposition and scores. `provinces/inputs` retains the source responses and request manifests privately. Outcome amounts in diagnostics are for grading only. The historical simulation remains exploratory.
