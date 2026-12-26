# Reference forecasts and first exhibits

Run these from the repository root with Python 3.11 or later.

```sh
python3 -B tools/plan.py verify C04
python3 -B evidence/baselines/score.py
python3 -B evidence/baselines/exhibits.py
python3 -B evidence/baselines/spot_check.py --live
```

The tests and first two exhibits and scoring commands are offline. The CPI spot check requires curl and the network. It contacts the fixed Statistics Canada development endpoint and outputs the comparison count and checksum. It does not save or print observation values.

## Frozen synthetic score

Both baselines use the same latest published quarterly state at each origin. An origin cutoff closes 45 calendar days after quarter-end, in UTC. Persistence holds the last available level. The AR(1) fits an intercept and a lag coefficient by least squares on adjacent, jointly observed quarterly training pairs. A constant training series uses an intercept equal to the constant and a zero coefficient. Other cases with no lag variation or fewer than two pairs have no AR(1) score. The AR(1) advances one step per calendar quarter from the state quarter to the target. A stale state remains visible in the output.

Coefficients use eligible training observations available by March 1, 2015 UTC and are frozen thereafter. The fixture spans a small synthetic subset of the protocol's 1997–2014 training and 2015–2019 development windows. Each of the 20 development origins appears at both horizons. Annual and quarterly release ages and dates outside those windows are never used as model inputs. A seasonal factor must be identified by version and available before it affects an observation. The effective availability date is the later of the observation and its factor. The challenge test adds a large raw revision with a late factor and verifies that the earlier forecasts and fitted coefficients are identical.

Targets use the first available vintage, including its factor if applicable, frozen by December 31, 2019 UTC. Missing first vintages, unavailable state, targets already known at origin, and targets outside development are separately labeled. No imputation fills an unavailable target. Paired bias and mean absolute error use exactly the same scored origins. Bias is forecasts minus realizations. The per-origin rows preserve errors, vintage times and missingness. The scores carry null 80% interval width and coverage because these short deterministic examples supply no useful empirical uncertainty estimate. A future empirically scored run needs a frozen interval estimator and a matched release archive.

| Series | Horizon | Paired origins | Persistence MAE | AR(1) MAE |
| --- | ---: | ---: | ---: | ---: |
| Constant | 1 | 7 | 0 | 0 |
| Constant | 4 | 4 | 0 | 0 |
| Trend | 1 | 6 | 7/6 | 0 |
| Trend | 4 | 4 | 17/4 | 0 |

At the first origin the trend state is 14. Persistence predicts 14 at both horizons, and the AR(1) predicts 15 and 18. Both models predict seven for the constant series. These computations verify the reference methods on fictional input. They do not establish forecast accuracy for Canadian inflation, consumption growth, GDP growth, unemployment or arrears. No stress or evaluation observations were used.

## First exhibit tables

- **Fixed payment.** A fictional CAD 1,000 instalment costs 1,000.00 in 2016 Q1 reference-basket dollars and 833.33 in 2016 Q2 using the C01 synthetic CPI movement from 110 to 132. Actual earnings, scheduled debt service, arrears and reset exposure are marked unavailable alongside those two dates.
- **Liquid buffers.** The C03 fixture has either zero or CAD 6,000 in liquid assets. Dividing by an illustrative CAD 2,000 monthly needs budget gives zero or three months. The table reports household-weighted shares by structure, tenure and income. Person weights, post-obligation balances and historical dependence are unavailable. The assumptions and alternatives are deliberately visible so those ranges cannot be confused with household estimates.
- **Validation gaps.** The discrepancy grid includes the C02 synthetic scheduled debt-service ratio and the count delinquency bounds. It records missing actual values and uncertainty and explains which claims require each comparison. The payment-relief behavioural test remains a gap.

## Publisher CPI comparison

Adapted from Statistics Canada, *The Daily*, Consumer Price Index releases dated May 20, 2016, October 20, 2017, January 26, 2018, July 20, 2018, April 17, 2019, and October 16, 2019. The comparison uses 18 reference months from April 2015 to September 2019. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

| Publisher release | Reference months |
| --- | --- |
| [May 20, 2016](https://www150.statcan.gc.ca/n1/daily-quotidien/160520/t001a-eng.htm) | 2015-04, 2016-03, 2016-04 |
| [October 20, 2017](https://www150.statcan.gc.ca/n1/daily-quotidien/171020/t001a-eng.htm) | 2016-09, 2017-08, 2017-09 |
| [January 26, 2018](https://www150.statcan.gc.ca/n1/daily-quotidien/180126/t001a-eng.htm) | 2016-12, 2017-11, 2017-12 |
| [July 20, 2018](https://www150.statcan.gc.ca/n1/daily-quotidien/180720/t001a-eng.htm) | 2017-06, 2018-05, 2018-06 |
| [April 17, 2019](https://www150.statcan.gc.ca/n1/daily-quotidien/190417/t001a-eng.htm) | 2018-03, 2019-02, 2019-03 |
| [October 16, 2019](https://www150.statcan.gc.ca/n1/daily-quotidien/191016/t001a-eng.htm) | 2018-09, 2019-08, 2019-09 |

The archived Daily tables and the Web Data Service are two Statistics Canada dissemination paths. The independent table reading provides the frozen comparison digest. The script reuses the A02 date, vector, coordinate and scale checks, then compares the checksums of sorted ASCII lines in the format `YYYY-MM=integerTenths` with an LF after every line. It refuses a changed index value, unsupported code, missing month, or different series. The comparison only tests the selected unadjusted Canada all-items values, vector 41690973, index 2002=100. It does not confirm other releases, first-release GDP or labour vintages, missing items, detailed price components or historical forecast performance. [Statistics Canada CPI catalogue](https://www150.statcan.gc.ca/n1/en/catalogue/1810000401) · [A02 source and rights inventory](../catalog/README.md)
