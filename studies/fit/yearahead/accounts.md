# What was known at each quarter-end?

The public inputs cover **19 Canadian quarter-ends from 2015Q1 to 2019Q3**. For each issue quarter *q*, the history starts at 1997Q1 and ends at *q* − 1. All 1,539 rows contain all eight real series and CPI. The last four issues lack a complete year of subsequent observations within the development window. They have histories only. The 15 scored years overlap.

At March 31, 2015, a forecaster could read the March 3 release for 2014Q4, but could only estimate 2015Q1. Both endpoints are unknown. The direct equation forecasts annual growth itself. The simulator and staff projections supply both levels. Starting from the last observed quarter takes five steps. The first 2016Q1 release on May 31, 2016 supplies the numerator and the updated 2015Q1 denominator. The level-based growth errors reflect both projections and revisions to the base. This is a retrospective development exercise. The March 3 release postdates the separate March 1 training freeze.

## Measurement

* [Statistics Canada table 36-10-0431-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) supplies national volumes in millions of chained Canadian dollars, seasonally adjusted at annual rates. Use **one vintage** for the entire history at each issue. The archive’s release dimension and footnote determine the price base, 2007 through August 2018 and 2012 from November 2018. Never divide a level from one vintage by a level from another.
* [Archived Canadian CPI](../cpi/README.md) supplies the national all-items index, 2002 = 100, unadjusted. Each quarter averages three monthly indexes. The January 2015 publication certifies the historical levels through 2014Q4 as of February 26, 2015. For 2015 onward the last month's first release completes each quarter. Neither inputs nor outcomes use partial quarters.
* Annual growth in percent is `100 × (level[q+4] / level[q] − 1)`. The gap is consumption growth less GDP growth in percentage points. Use imports as a positive volume. A rise gives positive import growth.
* The main outcomes use both real levels from the first release for *q* + 4. CPI is available earlier, and `released(issue)` gives the day when all targets are available. The separate `revised` calculation holds forecasts and CPI unchanged and takes both real levels from the November 29, 2019 release. This vintage is for rescoring only.

| Key | Public quantity | Bank staff comparison |
|---|---|---|
| Y | Real GDP at market prices | GDP |
| C | Household consumption | Personal consumption includes nonprofits serving households |
| H | Residential structures | Residential investment |
| B | Business nonresidential structures, machinery and equipment | Investment also includes intellectual property |
| M, X | Imports and exports of goods and services | Same categories |
| G | General government final consumption | Government spending also includes fixed investment |
| GI | General government fixed capital formation | No separate projection in the capture |
| CPI | All-items prices | Staff CPI can differ in adjustment or rounding |
| gap | Household consumption growth less GDP growth | Personal consumption growth less GDP growth |

The [Bank staff archive](../rolling/bank.md) became public about five years after each projection. Its quarter label identifies an internal vintage. The precise staff cutoff and information set are unknown. The comparator divides two projections in the **same** vintage, including the staff nowcast as denominator. Missing projections remain absent. The loader also supplies two auxiliary staff histories through *q* − 1 only. `FX` is Canadian dollars per US dollar, the reciprocal of USCANPFX. `U` is the unemployment rate in percent, 100 times URATE. Treat these as retrospective data and exclude both from a public-only forecast.

Staff and public comparisons share keys for convenience. **C, B, G and gap differ in scope.** Use `proxy_actuals` for the separate comparison to broader staff projections. It adds published chained levels for households and nonprofits, business structures and equipment plus intellectual property, and government consumption plus fixed investment, before taking ratios. These sums approximate the staff definitions because chain volumes generally do not add. They cannot establish an accounting identity. The [earlier cross-check](../rolling/bank.md#definitions) quantifies the historical discrepancies.

## Release calendar

The middle columns date the latest complete historical quarter. The rightmost date is the first national accounts release for the target. A dash marks an unscored issue.

| Issue | Accounts available | CPI available | Target | Scorable on |
|---|---|---|---|---|
| 2015Q1 | 2015-03-03 | 2015-02-26 | 2016Q1 | 2016-05-31 |
| 2015Q2 | 2015-05-29 | 2015-04-17 | 2016Q2 | 2016-08-31 |
| 2015Q3 | 2015-09-01 | 2015-07-17 | 2016Q3 | 2016-11-30 |
| 2015Q4 | 2015-12-01 | 2015-10-23 | 2016Q4 | 2017-03-02 |
| 2016Q1 | 2016-03-01 | 2016-01-22 | 2017Q1 | 2017-05-31 |
| 2016Q2 | 2016-05-31 | 2016-04-22 | 2017Q2 | 2017-08-31 |
| 2016Q3 | 2016-08-31 | 2016-07-22 | 2017Q3 | 2017-12-01 |
| 2016Q4 | 2016-11-30 | 2016-10-21 | 2017Q4 | 2018-03-02 |
| 2017Q1 | 2017-03-02 | 2017-01-20 | 2018Q1 | 2018-05-31 |
| 2017Q2 | 2017-05-31 | 2017-04-21 | 2018Q2 | 2018-08-30 |
| 2017Q3 | 2017-08-31 | 2017-07-21 | 2018Q3 | 2018-11-30 |
| 2017Q4 | 2017-12-01 | 2017-10-20 | 2018Q4 | 2019-03-01 |
| 2018Q1 | 2018-03-02 | 2018-01-26 | 2019Q1 | 2019-05-31 |
| 2018Q2 | 2018-05-31 | 2018-04-20 | 2019Q2 | 2019-08-30 |
| 2018Q3 | 2018-08-30 | 2018-07-20 | 2019Q3 | 2019-11-29 |
| 2018Q4 | 2018-11-30 | 2018-10-19 | — | — |
| 2019Q1 | 2019-03-01 | 2019-01-18 | — | — |
| 2019Q2 | 2019-05-31 | 2019-04-17 | — | — |
| 2019Q3 | 2019-08-30 | 2019-07-17 | — | — |

## Reproduction

Prepare the [Bank and expenditure archives](../rolling/README.md#reproduce-the-comparison) and the [CPI cache](../cpi/README.md#replay) outside the repository. Use Python 3.12 with Poppler’s `pdftotext`. From the checkout root, set the three paths and run the following checks.

```sh
python -B -m unittest studies.fit.yearahead.test_accounts -v
python -B - "$scratch/bank-cache" "$scratch/releases" "$CANADA_CPI" <<'PY'
from pathlib import Path
from statistics import mean
import sys
from studies.fit.yearahead import accounts

bank, releases, cpi = map(Path, sys.argv[1:])
h, observed, staff = accounts.load(bank, releases, cpi)
later = accounts.revised(releases, cpi)
proxies = accounts.proxy_actuals(releases)
assert observed.keys() == staff.keys() == later.keys() == proxies.keys()
print(len(h), sum(map(len, h.values())), len(observed), sum(map(len, staff.values())))
for key in observed["2015Q1"]:
    print(key, round(mean(abs(observed[t][key] - later[t][key]) for t in observed), 3))
PY
```

Two captures reproduced the same histories, outcomes, projections and proxies. The four counts were 19, 1,539, 15 and 135. Chaining the [rolling study’s quarterly growth](../rolling/targets.py) within the corresponding release reproduced each real annual growth rate to within 0.000001 percentage points. Across 15 issues, mean absolute revisions were 0.218 points for GDP, 0.233 for household consumption, 2.469 for business structures and equipment and 2.633 for government fixed investment.

Adapted from Statistics Canada national accounts and CPI releases and Bank of Canada staff projections. The analysis is the research project’s own. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Bank of Canada terms](https://www.bankofcanada.ca/terms/)
