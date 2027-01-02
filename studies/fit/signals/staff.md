# How much of the 2008 downturn did Bank staff see a year ahead?

**None of the seven forecasts called any of the five negative annual growth rates.** Bank staff had the smallest mean absolute error over the twelve crisis forecasts, 2.116 percentage points against 2.323 for constant 2% growth. Both got the direction relative to the latest reported year right eight times. The five negative outcomes overlap and describe one crisis.

The horizon matters. The [2008 Q4 staff projection](https://www.bankofcanada.ca/valet/observations/SWP-GDP2008Q4/json?start_date=2008-10-01&end_date=2009-12-31) anticipated a 1.35% decline by mid-2009, then a rebound to 0.23% above the starting level by year-end. [Statistics Canada's March 1, 2010 release](https://www150.statcan.gc.ca/n1/daily-quotidien/100301/dq100301-eng.pdf) put the annual change at −1.21%. The year-ahead miss includes overestimating the recovery.

## First releases

| Forecast | Earlier MAE, 20 issues | Crisis MAE, 12 issues | Crisis RMSE | Crisis bias | Faster or slower, /12 | Adjacent changes, /11 | False declines |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bank staff | 0.651 | 2.116 | 2.689 | +1.953 | 8 | 6 | 0 |
| Constant 2% | 0.750 | 2.323 | 2.866 | +1.613 | 8 | 0 | 0 |
| Last annual growth | 0.999 | 3.711 | 4.186 | +0.125 | 0 | 3 | 4 |
| Expanding mean | 1.096 | 3.039 | 3.740 | +2.759 | 4 | 6 | 0 |
| Last 20 annual rates | 0.808 | 2.820 | 3.356 | +2.075 | 6 | 4 | 0 |
| Direct regression, ridge | 1.130 | 3.177 | 3.668 | +2.211 | 4 | 3 | 0 |
| Direct regression, ordinary least squares | 1.307 | 3.392 | 3.804 | +1.807 | 4 | 3 | 1 |

Earlier forecasts cover 2002 Q1 through 2006 Q4. All twenty first-release outcomes were positive. Crisis forecasts cover 2007 Q1 through 2009 Q4, including the recovery. Errors are percentage points. Bias measures forecast minus first release. The final three columns refer to the crisis forecasts. Direction compares each forecast and outcome with the same annual rate known at issue. Adjacent changes compare successive forecasts for different targets with successive first releases. Flat forecasts receive no directional credit. Over 2007–08 issues alone staff averaged 2.884 points of error against 2.952 for 2%. For the four 2009 forecasts of 2010 growth those errors were 0.579 and 1.065.

| Issue quarter end | Latest GDP publication | Target | Staff growth | First growth | First publication |
|---|---|---|---:|---:|---|
| 2007-03-31 | 2007-03-02 | 2008 Q1 | 2.74% | 1.65% | 2008-05-30 |
| 2007-06-30 | 2007-05-31 | 2008 Q2 | 2.81% | 0.67% | 2008-08-29 |
| 2007-09-30 | 2007-08-31 | 2008 Q3 | 2.32% | 0.53% | 2008-12-01 |
| 2007-12-31 | 2007-11-30 | 2008 Q4 | 1.88% | −0.71% | 2009-03-02 |
| 2008-03-31 | 2008-03-03 | 2009 Q1 | 1.76% | −2.13% | 2009-06-01 |
| 2008-06-30 | 2008-05-30 | 2009 Q2 | 2.45% | −3.23% | 2009-08-31 |
| 2008-09-30 | 2008-08-29 | 2009 Q3 | 1.25% | −3.19% | 2009-11-30 |
| 2008-12-31 | 2008-12-01 | 2009 Q4 | 0.23% | −1.21% | 2010-03-01 |
| 2009-03-31 | 2009-03-02 | 2010 Q1 | 1.23% | 2.21% | 2010-05-31 |
| 2009-06-30 | 2009-06-01 | 2010 Q2 | 3.46% | 3.40% | 2010-08-31 |
| 2009-09-30 | 2009-08-31 | 2010 Q3 | 3.82% | 3.44% | 2010-11-30 |
| 2009-12-31 | 2009-11-30 | 2010 Q4 | 4.11% | 3.21% | 2011-02-28 |

## Information and limits

* Each [Bank staff vintage](https://www.bankofcanada.ca/rates/staff-economic-projections/) supplies both projected real GDP levels. Growth is 100 times the ratio of the q+4 projection to the q nowcast, less 100. The quarter end labels the issue. Exact staff completion dates are unknown. Bank staff had access to within-quarter news. Their projections were released to researchers with a five-year delay and differed from Monetary Policy Report forecasts. [Champagne, Poulin-Bellisle and Sekkel, section 2](https://www.bankofcanada.ca/wp-content/uploads/2018/10/swp2018-52.pdf)
* Simple forecasts use only the same vintage's GDP levels from 1997 Q1 to q−1. Annual rates start in 1998 Q1. The recent mean uses up to 20 quarterly observations of annual growth. Both [direct regressions](../yearahead/model.py) estimate annual growth five quarters after the observed annual rate. Each fit includes only target rates already known by q−1. The ridge penalty equals the number of fitting pairs on a standardized regressor. The initial 2002 Q1 regression has only 11 pairs, rising to 31 by 2007 Q1. All specifications are reported without selecting one from crisis scores. The separate [Daily replay](crisis.md) averages first prints beginning in 2003, so its mean uses a different history.
* Each scored annual change uses the two levels printed together in the first [Statistics Canada release](../vintages/releases.json) for q+4. For example the [2008 Q2 forecast](https://www.bankofcanada.ca/valet/observations/SWP-GDP2008Q2/json?start_date=2008-04-01&end_date=2009-06-30) missed the [2009 Q2 result](https://www150.statcan.gc.ca/n1/daily-quotidien/090831/dq090831-eng.pdf) by 5.68 points. The 27 overlapping last historical annual rates agree with the Daily to within 0.000042 percentage points. The largest difference occurs in the 2007 Q2 vintage, where both levels differ slightly from the [May 31 release](https://www150.statcan.gc.ca/n1/daily-quotidien/070531/dq070531-eng.pdf). Preserve both sources. Earlier releases for the first five historical checks fall outside the Daily capture. The retrospective exercise provides no independent validation of the simulation.

## Reproduction

Use the [Daily capture](crisis.md#reproduce) for 2003 Q1 through 2010 Q4. For a fresh capture run the first two commands with private directories outside the checkout. The last two commands run offline. The module checks source identities and writes issue records and scores to the Bank capture folder.

```sh
python3 -B -m studies.fit.signals.crisis /private/path/daily --fetch
python3 -B -m studies.fit.signals.staff /private/path/staff /private/path/daily --fetch
python3 -B -m studies.fit.signals.staff /private/path/staff /private/path/daily
python3 -B -m unittest studies.fit.signals.test_staff -v
```

Adapted from [Bank of Canada](https://www.bankofcanada.ca/terms/) staff projections and [Statistics Canada](https://www.statcan.gc.ca/en/terms-conditions/open-licence) releases. Calculations and interpretation are the authors' own.
