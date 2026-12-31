# Archived Bank of Canada staff forecasts

The [staff projections archive](https://www.bankofcanada.ca/rates/staff-economic-projections/) records the historical data and projections available to Bank of Canada staff at each vintage. Staff use several models, other information and professional judgment. The resulting projections are a benchmark for this exercise. The archive is released about five years after the projections were made. [Champagne, Poulin-Bellisle and Sekkel, 2018, section 2 and appendices A–B](https://www.bankofcanada.ca/2018/10/staff-working-paper-2018-52/)

## Dates and coverage

The capture includes exactly 39 vintages from 2010 Q1 through 2019 Q3. Each Valet request selects one vintage's named series and limits reference periods to 1996 Q1 through 2019 Q3. The 1996 levels supply growth denominators. All quarterly GDP growth series start in 1996 Q2 and all year-over-year CPI series start in 1997 Q1. The last historical reference period in each vintage is the preceding quarter.

Use the vintage quarter as an origin label. The publisher usually prepared projections around quarter-end after the preceding quarter's national accounts release. Valet provides the vintage quarter and observation dates. The precise internal completion day and full staff information set are unavailable. In particular, an observation for the vintage quarter is a **nowcast**. A one-quarter-ahead forecast targets the subsequent quarter. All comparisons end at the 2019 Q3 reference period.

The 2015 Q1 vintage incorporates the public GDP release of March 3, 2015. It reproduces the release's 2014 Q3 and Q4 levels of 1,757,162 and 1,767,784 million chained 2007 dollars at annual rates. That release follows the study's March 1 training freeze. It can inform a same-vintage forecast comparator. It remains outside the frozen fitting data. The 2015 Q1 staff nowcasts are 0.06422% quarter-on-quarter for real GDP and 0.25519% for real personal consumption. [Statistics Canada's March 3 real expenditure table](https://www150.statcan.gc.ca/n1/daily-quotidien/150303/t150303a002-eng.htm)

| Series | Earliest acquired vintage |
|---|---|
| Real and nominal GDP, GDP deflator, staff investment and government expenditure, exports and imports, output gap, CPI, unemployment, USD per CAD, staff projection Bank Rate | 2010 Q1 |
| Inventory investment and five-year federal yield | 2011 Q1 |
| Personal consumption, its deflator and residential investment | 2011 Q2 |

The archive contains 54,269 levels with no interior gaps in the acquired series. Some early vintages bundle components into a different aggregate. The replay leaves unavailable stand-alone series absent. The longest forecast path has twelve observations including the nowcast. The final origin has only a nowcast within the permitted reference-date window. Coverage reports identify each history and projection range independently.

## Definitions

Use `bank.load(cache)[vintage][reference][measure]` to read derived measures. Keys use `YYYYQn`. Fit an autoregression to the rows with `reference < vintage` to use the staff-vintage historical series. Score against independently selected actual releases at common targets. Quarter-on-quarter and year-over-year growth use the ratio of levels in the same vintage, minus one, times 100. Level ratios cancel the common annualization and index scales. A gap remains missing if either leg of the ratio is absent.

`bank.load_levels(cache)` exposes the original Decimal levels keyed by Valet abbreviations. Inventory investment retains its sign and the published level. The rate level keys retain decimal fractions, so 0.07 denotes 7%. Output gap retains the staff log difference and the nominal exchange rate gives US dollars per Canadian dollar. The staff projection rate records the Bank Rate path used by staff, which may differ from the actual Governing Council decision. [Bank of Canada series descriptions](https://www.bankofcanada.ca/rates/staff-economic-projections/#data)

The consumption measure is `real_personal_consumption_growth_qoq`. The government and business measures retain the label `staff`. Their closest available expenditure-account comparisons use sums of published chained components. These are approximations because chain volume components are generally non-additive. Do not use them to manufacture an exact GDP identity or subtract chained imports from chained exports and interpret the result as an exact contribution to GDP growth.

| Bank measure | Corresponding Daily comparison | Mean absolute difference in growth | Maximum difference |
|---|---|---:|---:|
| GDP, exports, imports, housing | Same component | Below 0.000001 pp each | Below 0.000001 pp |
| Personal consumption | Households plus nonprofits serving households | 0.000508 pp | 0.001670 pp |
| Government expenditure | General government final consumption plus fixed capital formation | 0.003336 pp | 0.023273 pp |
| Investment | Nonresidential structures, machinery and equipment plus intellectual property | 0.026012 pp | 0.059140 pp |
| Investment | Nonresidential structures, machinery and equipment without intellectual property | 0.316770 pp | 1.358112 pp |
| Investment | Total gross fixed capital formation | 1.110427 pp | 2.700576 pp |

These are 19 independent cross-checks of the **last historical quarter** in each 2015 Q1–2019 Q3 staff vintage against the corresponding first-release Daily table. They measure differences in timing and scope before the nowcast. They do not summarize forecast accuracy. The discrepancies in 2015 Q3 and Q4 staff vintages for inventory investment are about $3.1 billion at annual rates in the checked real basis. Preserve the staff series and the separate official release without forcing one to match the other. [The Daily vintage archive in this repository](../vintages/README.md)

## Local reproduction

The two independent Valet captures match byte for byte for all 39 responses and replay identical level panels. Each local manifest records the URL, capture time, byte count and SHA-256. The study uses verified raw files outside Git.

```sh
python3 -B -m unittest studies.fit.rolling.test_bank -v
python3 -B -m studies.fit.rolling.bank /path/to/private/bank-cache --fetch
python3 -B -m studies.fit.rolling.bank /path/to/private/bank-cache
python3 -B -m studies.fit.rolling.bank_crosscheck /path/to/private/bank-cache /path/to/private/daily-cache --summary
```

Use a new directory for a second capture. The offline commands verify the archive before reporting coverage or comparing the contemporary releases. The final command requires the [previously captured, checksum-verified Daily releases](../vintages/README.md#offline-reconstruction).

Adapted from Bank of Canada staff economic projections distributed via Valet, retrieved December 31, 2026 UTC, and Statistics Canada's archived real expenditure tables. This is the research project's analysis. [Bank of Canada terms](https://www.bankofcanada.ca/terms/) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
