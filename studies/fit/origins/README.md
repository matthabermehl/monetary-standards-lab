# Canadian consumption and GDP development forecasts

This retrospective G01 exercise benchmarks quarterly growth in Canadian real household final consumption expenditure (C) and real GDP at market prices (Y). Results are descriptive for the 2015–2019 development origins. The comparison benchmarks aggregate forecasts and supplies no historical fit of the structural fiat model or the proposed household relief mechanism. Stress and evaluation are outside this exercise.

## Reproduce the calculation

Run from the repository root with Python 3.11 or later. The first command uses invented data. The second requires a separately acquired archive extract. It emits errors, intervals, release timestamps and reasons for excluding individual origins. Use `--summary` to reproduce [development-summary.json](development-summary.json).

```sh
python3 -B -m unittest discover -s studies/fit/origins -v
python3 -B -m studies.fit.origins.score /path/to/growth.csv
```

Supply a CSV headed `series,quarter,released_on,growth_pct`. The quarter uses YYYY-Qn and release day uses YYYY-MM-DD. Each value is `100 × (level[t] / level[t-1] − 1)` from two adjacent levels in the **same** vintage, in percentage points of nonannualized quarter-on-quarter growth. A blank value records a missing observation. The levels in this replay are seasonally adjusted annual rates in the archive's chained dollars. Dividing two levels in the same units cancels the common annual-rate factor.

## Source

Adapted from Statistics Canada, Table 36-10-0431-01, *Vintages of releases of gross domestic product, expenditure-based*. Use Canada (member 1), chained (2017) dollars (1), seasonally adjusted at annual rates (1), household final consumption expenditure (2) and GDP at market prices (30), and release members 9–29 (November 28, 2014 to November 29, 2019). Obtain the coordinates and vector IDs from cube and vector metadata and use the Web Data Service reference-period range endpoint to retrieve each pair of dated vectors from 1997Q1 through its newly released quarter. The first consumption and GDP vectors are 98200365 and 98200673. The final pair is 1105280503 and 1105280479. Derive release days from the cube's release-member labels. The response records' `releaseTime` reflects dissemination of the archived cube. The archived cube was retrieved December 28, 2026 and describes historical vintages using current coordinate labels. This does not constitute an endorsement by Statistics Canada of this product. [Table 36-10-0431-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) · [Web Data Service](https://www.statcan.gc.ca/en/developers/wds) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

See the [capture command and price-base note](../canada/README.md). Table footnote 2 identifies 2007 and 2012 as the historical reference years for the two sets of releases under the current price member.

The extract contains 21 successive release snapshots with one newly observed quarter per series in each after the first. They yield 3,360 vintage-growth cells with common start 1997Q2. For an extract with a missing release, the code can identify the earliest row supplied for a target but cannot certify that it was the publisher's first release. The replay uses the archived vectors and their historical release labels as a retrospective information set.

## Origins and benchmarks

- The C04 training freeze is March 1, 2015 at 00:00 UTC. Each AR(1) uses ordinary least squares with an intercept and adjacent quarterly growth rates from the latest available training vintages. Both fits use the November 2014 vintage, with 70 growth observations from 1997Q2 through 2014Q3 and 69 adjacent pairs. The archived first release for 2014Q4 falls on March 3, 2015.
- Every development quarter is a nominal origin at horizons of one and four quarters. Each information cutoff is 23:59:59 UTC on day 45 after quarter-end. Use the latest published observation for the most recent available reference quarter at or before the origin. Treat date-only publication as 23:59:59 Toronto time. All scored origins here use the immediately preceding quarter's growth. The AR(1) predicts two or five quarters beyond its visible state for the nominal one- and four-quarter horizons.
- Persistence carries that last visible growth rate forward. The zero-growth comparator holds the real level flat. The AR(1) recursively feeds its own growth predictions forward with coefficients frozen throughout development.
- Score the first archived release for the target, available by December 31, 2019 at 23:59:59 UTC. Use common scored origins across all three benchmarks. Bias is forecast minus release. No target at 2015Q1 falls within these horizons because the first origin is 2015Q1. The 2019Q4 outcomes are absent and account for one unavailable target per series at each horizon. A further one and four nominal targets per series fall outside development at the respective horizons.
- The 80% intervals add the inclusive 10th and 90th percentiles of training actual-minus-forecast errors to each forecast. Compute errors for each series, model and effective state-to-target step count on training endpoints with the corresponding lagged growth observation. Require at least ten pairs. The two- and five-step intervals here use 68 and 65 training errors per model, respectively. AR(1) errors use coefficients fitted on that same training window. These are in-sample residual intervals with descriptive coverage on first-release targets. They do not incorporate coefficient uncertainty, publication revisions or correction for overlapping horizons.

## Results

Each score cell gives paired mean absolute error / bias / average 80% interval width / observed 80% coverage. Errors and widths are in percentage points.

| Series | Nominal horizon | Paired origins | Persistence | AR(1) | Zero growth |
| --- | ---: | ---: | --- | --- | --- |
| C | 1 | 18 | 0.297 / +0.004 / 1.351 / 18/18 | 0.292 / +0.174 / 1.116 / 18/18 | 0.565 / −0.565 / 1.116 / 17/18 |
| C | 4 | 15 | 0.395 / −0.001 / 1.501 / 13/15 | 0.294 / +0.153 / 1.111 / 14/15 | 0.593 / −0.593 / 1.111 / 14/15 |
| Y | 1 | 18 | 0.443 / −0.044 / 1.686 / 17/18 | 0.332 / +0.102 / 1.391 / 16/18 | 0.514 / −0.454 / 1.336 / 16/18 |
| Y | 4 | 15 | 0.434 / −0.056 / 2.062 / 14/15 | 0.306 / +0.109 / 1.280 / 14/15 | 0.556 / −0.502 / 1.318 / 14/15 |

AR(1) gives the lowest MAE in these four comparisons. For one-quarter consumption, the MAE difference from persistence is only 0.005 percentage points and AR(1) has the higher mean bias. The three models cover more than 80% of the paired targets in every cell. Each cell has 15 or 18 paired targets and the horizons overlap. These counts describe this exercise's coverage.

The tests check a release later on the origin's calendar day, a late revision designed to change both training and forecasts if admitted early, a revised target paired to its original release, missing first targets, an unfitted AR(1), duplicate observations, impossible chronology and the development embargo. A separate calculation matched all 3,360 same-vintage growth cells against the source levels and all 198 scored forecasts, errors and intervals against the report.
