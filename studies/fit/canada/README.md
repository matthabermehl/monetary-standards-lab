# Which Canadian figures were available?

The November 28, 2014 release supplies 71 national quarterly volume levels from 1997 Q1 to 2014 Q3. The [training cutoff](../../../evidence/baselines/score.py) of March 1, 2015 misses the March 3 release of Q4. The same-release ratios of adjacent levels give 70 quarterly growth rates per measure.

| Training measure | Mean growth (%) | Sample standard deviation (percentage points) |
|---|---:|---:|
| Real household final consumption expenditure | 0.747512 | 0.456830 |
| Real GDP at market prices | 0.634984 | 0.626963 |

## Reproduce the release panel

Run from the repository root. The live command needs curl, network access to Statistics Canada and a new directory outside the repository. The second command replays the cached responses offline. Retain the original directory for replication.

```sh
scratch=$(mktemp -d)
python3 -B -m studies.fit.canada.panel "$scratch/capture" --live
python3 -B -m studies.fit.canada.panel "$scratch/capture"
python3 -B -m unittest studies.fit.canada.test_panel
```

The [capture report](report.json) gives the retrieval times, response digests and summary of the December 28, 2026 retrieval. The local manifest records each request body or URL and response digest. A later retrieval may reflect a new table edition. Compare the manifests and repeat the concept and release checks before replacing any results. A local digest detects accidental changes since capture. It does not authenticate the publisher.

The fixed [request plan](panel.py) verifies geography, members, labels, unit, scaling, frequency and active series. It rejects missing or repeated periods and unusable flags. A raw period can name the last month of the same quarter. Queries request 1997 onward and stop at the last reference period in each historical release, with no reference data beyond 2019. Each growth rate in `growth.csv` is 100 times the ratio of adjacent quarterly levels less 100. C denotes consumption and Y denotes GDP. These seasonally adjusted annual rates, in millions of chained dollars, enter only as within-series ratios. The file has 3,360 entries across 21 overlapping historical releases. It contains repeated estimates of many quarters.

The vintage member gives the historical date. The WDS row timestamp records later dissemination. The release member alone does not establish the first publication of older quarters in the November 2014 snapshot. Footnote 2 of table 36-10-0431 overrides the 2017 base in the price member's name. Our historical releases use 2007 prices through August 2018 and 2012 prices starting in November 2018. Never divide levels from different vintages or add chained volumes.

## Revised-only diagnostic

`revised-only.csv` covers 1997 Q1 to 2019 Q4 in the current edition. It is excluded from historical estimation and forecast scoring. It reports real growth, all-items unadjusted CPI and seasonally adjusted unemployment for Canada, age 15 and over. The latter two series use equal monthly weights. CPI inflation compares a three-month mean to the mean four quarters earlier. Missing initial lags remain empty.

Divide national household debt payments by disposable income before interest, with both in millions of current dollars at seasonally adjusted annual rates. Repeat for the mortgage portion using the same income denominator. Verify payment totals against obligated principal plus interest, allowing for rounding. All 92 quarterly ratios for each series reconcile to within 0.005 percentage points in this capture. This check measures internally consistent national aggregates. It supplies no borrower-level payment distribution, loan vintages, credit refusals, delinquency or hardship evidence.

Adapted from Statistics Canada, [GDP release vintages](https://doi.org/10.25318/3610043101-eng) (December 7, 2026), [GDP expenditures](https://doi.org/10.25318/3610010401-eng) (November 30, 2026), [debt service indicators](https://doi.org/10.25318/1110006501-eng) (December 11, 2026), [CPI](https://doi.org/10.25318/1810000401-eng) (December 14, 2026) and [labour force characteristics](https://doi.org/10.25318/1410028701-eng) (December 4, 2026). This does not constitute an endorsement by Statistics Canada of this product. [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Web Data Service](https://www.statcan.gc.ca/en/developers/wds/user-guide)
