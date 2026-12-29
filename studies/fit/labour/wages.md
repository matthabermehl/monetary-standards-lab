# Canadian real hourly wages

The wage measure is the average usual hourly wage of employees aged 15 and over at their main jobs, before tax and including tips, commissions and bonuses. It covers all industries, genders and work schedules in the Labour Force Survey Canada aggregate, which excludes the territories. The purchasing-power adjustment uses the national all-items Consumer Price Index (CPI). Both sources are unadjusted for seasonality. [Employee wages, Table 14-10-0063-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410006301) · [CPI, Table 18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401)

| Measure | Table | WDS coordinate | Vector | Units |
|---|---|---|---:|---|
| Average hourly wage | 14-10-0063-01 | `1.2.1.1.1.1.0.0.0.0` | 2132579 | Current dollars per hour |
| All-items CPI | 18-10-0004-01 | `2.2.0.0.0.0.0.0.0.0` | 41690973 | Index, 2002 = 100 |

Compute monthly purchasing power as `100 × nominal hourly wage / CPI`, then take a simple mean over the three months of each calendar quarter. The measure includes shifts in the composition of employees and omits self-employment income and employer contributions. Comparing the same quarter across years helps account for seasonal variation. Statistics Canada flags a wage level shift from a survey-processing change in 2006. Treat growth spanning that break cautiously. CPI also enters the study's inflation comparison, so the real-wage check and inflation check share a denominator.

The WDS capture covers January 1997 through September 2019, with 273 months per vector and 91 complete quarters. The wage rows in this capture have January 24, 2025 dissemination timestamps and the CPI row timestamps range from 2007 through 2023. Use these revised observations for retrospective comparisons. The timestamps do not establish when each value first became available. [WDS user guide](https://www.statcan.gc.ca/en/developers/wds/user-guide)

## Reproduce

From the repository root, choose a new cache directory outside the checkout. Create the parent directory before running the capture. The capture resolves the table metadata and vectors before it requests the fixed historical slices. The cache keeps the original WDS replies, request parameters, retrieval times and SHA-256 fingerprints. A later capture can reflect revisions.

```sh
python3 -B -m studies.fit.labour.wages /path/to/private/wages
python3 -B -m studies.fit.labour.wages /path/to/private/wages --offline
python3 -B -m unittest -v studies.fit.labour.test_wages
```

The reference capture was retrieved December 29, 2026 UTC. Its `levels.json` SHA-256 is `7748a84c182aa02c36ae45803c2a2fdb8d363a16ee1b5e69292a1c31fb2d2233`. The opening and closing quarters reproduce at 17.35754 and 20.69567 constant dollars per hour. For both quarters, the twelve monthly inputs agreed across WDS, date-restricted table CSV and SDMX XML. An independent rational-arithmetic calculation from the table CSV also matched both quarterly results. For CSV, use `downloadDbLoadingData-nonTraduit.action` with the full table ID, explicit start and end dates and one selected member for each dimension. For SDMX, use the product ID and the selected member IDs separated with dots, and bound the request with `startPeriod` and `endPeriod`. [Table CSV examples](https://www.statcan.gc.ca/en/developers/tips) · [SDMX user guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

Adapted from Statistics Canada, Tables 14-10-0063-01 and 18-10-0004-01, January 1997 through September 2019. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
