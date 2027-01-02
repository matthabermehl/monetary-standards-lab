# What can the timing and wording of disclosures tell us?

**Keep the one-year forecast and add a separate estimate of revisions.** Knowing which release was coming helped forecast the size of revisions. A national figure published with the provincial accounts improved estimates of revised quarterly growth. Neither predicts activity a year in the future. Project schedules helped at individual facilities but lost that advantage on the provincial account. The tested political and language indicators did not earn a national adjustment.

This is an exploratory study of already examined years. We kept the [original forecast](../signals/README.md), its ranges and the separate population scenario. No historical evaluation was reopened for grading. Separate computational and economic reviews checked release dates, matched outcomes and sensitivity to interpretation. These are internal checks. The original calibration and credit tests remain open.

## Five large revisions and the two recent comparisons that fell short

We compared 57 successive quarterly editions spanning November 2012 to November 2026. A major event means that the mean absolute change in the previous 12 published year-over-year real GDP growth rates was at least 0.25 percentage points. The [full history](vintages.md) includes all 56 events. Five of 14 autumn releases qualified, against zero of 42 others. Counting any single historical change that large instead identifies 17 events. The threshold is a retrospective convention.

| Q3 accounts release | Mean absolute revision, 12 quarters | Earlier provincial release | Change in displayed Canadian annual growth | Earlier industry news, signed mean over 12 quarters | Days by which annual federal report led release |
|---|---:|---|---:|---:|---:|
| 2020-12-01 | **0.321** | Nov 9 | +0.2 | +0.026 | 1 |
| 2021-11-30 | 0.221 | Nov 9 | +0.1 | −0.030 | 14 days late |
| 2022-11-29 | **0.2505** | Nov 8 | +0.5 | −0.0003 | 33 |
| 2023-11-30 | **0.290** | Nov 8 | +0.4 | −0.00003 | 37 |
| 2024-11-29 | **0.406** | Nov 7 | +0.3 | +0.014 | 18 days late |
| 2025-11-28 | **0.510** | Nov 6 | +0.4 | −0.002 | 21 |
| 2026-11-30 | 0.089 | Nov 5 | 0.0 | −0.002 | 24 |

Changes are in percentage points. These signals have different targets and dates. Do not add them. In particular the provincial figure describes the preceding calendar year, the fiscal signal concerns a March year end and industry growth is on a different accounting basis.

- **[Timing](vintages.md)** reduced mean error in the predicted magnitude of the next revision from 0.082 to 0.039 points in 44 successive forecasts. The 2024 and 2025 autumn releases explain 84.6% of the net and 70.2% of the gross movement in the previous study's 12 growth outcomes.
- **[Provincial accounts](lead.md)** carried a shared national estimate 21–25 days before each 2020–26 Q3 edition. Across four quarters per event the absolute error fell from 0.296 points with no change, or 0.255 with a historical adjustment, to 0.128 with the annual headline. All seven annual updates were upward before rounding. Six earlier announcements coincided with national revisions. The autumn calendar and the later release provide two different kinds of information.
- **[Monthly industry updates](industry.md)** preceded 47 quarterly releases. For the latest common quarter their direct use raised error from 0.127 to 0.137. For 44 signed averages over 12 quarters the calendar alone slightly beat calendar plus industry news. Industry data missed the scale of the 2024 and 2025 changes.
- **[Federal administrative evidence](administrative.md)** arrived in time in four major events. All four changes in expenses were positive and two matched the direction of the corresponding real government consumption revision. They gave the same GDP directions as always predicting an increase. Missing the deadline for the Annual Financial Report does not rule out other fiscal information.

## What the extra information bought

Each row compares the same outcomes at the same cutoffs within that study. Results cannot be pooled across units. Publication dates are historical evidence and may be proxies for first availability. A document with no update can also reflect an expired milestone or an incomplete archive.

| Target and sample | Earlier information | Additional information | Mean absolute error before → after |
|---|---|---|---:|
| [BC facilities](public.md), 73 measured project-years | Financial pace and cap | Start and completion dates | C$28.70m → C$18.23m |
| Whole BC health capital account, seven years | Same financial forecast | Project schedules | C$108.71m → C$182.87m |
| [Three provinces and three cities](politics.md), 23 reports on 13 outcomes | Financial history | Fiscal timing, scheduled elections and turnover | 8.14% → 8.33% |
| [Company sales growth](company.md), 18 forecasts | Unchanged sales | Management warnings | 29.69 → 28.09 pp |
| [Canadian business investment](national.md), 31 forecasts | Financial history | Survey language | 6.183 → 6.347 pp |
| [Canadian GDP](national.md), 31 forecasts | Financial history | Survey language | 2.779 → 2.895 pp |

Three facilities provided 90% of the project gain. Of five still-listed projects losing a dated milestone in the next budget narrative, four deadlines had already passed. The one remaining case involved a later finish. A general penalty for silence is unsupported. The turnover coefficient depends on a single Toronto contrast. Excluding two resource-exposed companies reversed the small company gain.

[Matching funding announcements](funding.md) identified 437 first appearances, 250 parallel entries and 51 later repeats among 738 mentions in ten deliberately overlapping lists. A first appearance need not be new money. [Quarterly spending](politics.md) shows strong fiscal seasonality in some cities. Fiscal incentives, construction seasons and invoice timing remain competing explanations. The financial records cannot establish a motive for repeated publicity or sparse updates.

## Use and verification

The [national comparison rules](design.md) kept a matched financial benchmark and required transfer to the actual forecast target. Neither language adjustment passed. The [revision watch](watch.md) uses only the two demonstrated measurement signals. It reissues the unchanged core and returns revision information separately. No new election, announcement or sentiment multiplier enters the prospective growth projection.

Use Python with NumPy. Each linked study documents its data, release history, checks and replay commands. The public materials include derived errors, the dated survey codebook and the forecast rules. Source captures and working ledgers stay outside the repository. Some hand-coded project panels require the original register to reproduce the exact sample. Run the offline tests with `python3 -B -m unittest discover -s studies/fit/disclosure -t . -v`.

Adapted from [Statistics Canada](https://www.statcan.gc.ca/en/terms-conditions/open-licence) and the other cited sources. No endorsement is implied.
