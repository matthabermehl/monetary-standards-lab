# Do US demand and market prices give Canada advance warning?

**Keep the indicators separate from the Canadian forecast.** Combining US GDP, US imports, the Canadian dollar and oil reduced the average GDP error by 0.080 percentage points against the domestic lag regression over 43 quarters. It missed all nine contractions, issued one false contraction warning and lost its advantage after 2021. The same set detected six of 16 export declines with nine false alarms. A constant historical mean made smaller export errors overall.

## What a forecaster could see

At the end of quarter *q*, forecast Canadian real GDP and goods and services export volume growth from *q* to *q+1*. Neither endpoint is available at issue. Take both levels from the [Statistics Canada edition](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) first reporting *q+1*. The domestic predictor is the same series' first published growth in *q−1*. Every growth rate is a percentage change, without annualization. This short horizon is distinct from [the year-ahead call](../signals/README.md).

- The Philadelphia Fed archives [US real GDP](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/routput) and [real imports](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/rimp) by vintage month. Use only the quarter-end month's column, with both levels from that column. Use the latest common quarter up to *q−1*. For the 2003 Q4 and 2025 Q4 issues the archives required *q−2*. A missing column stops the run. Vintage months give no precise announcement hour.
- Take the mean of the first two monthly averages in *q* relative to the corresponding two in *q−1*. This leaves a month for publication. The [Federal Reserve exchange rate](https://fred.stlouisfed.org/series/EXCAUS) rises when the Canadian dollar weakens. [EIA WTI](https://fred.stlouisfed.org/series/MCOILWTICO) measures US dollars per barrel at Cushing. We use the published monthly series because the daily WTI download had gaps. These market histories can contain later corrections. Their historical publication dates are assumed, so any specification using them is a retrospective approximation. No daily quote enters a fit.
- Fit each equation once by least squares with an intercept on 66 targets from 1998 Q3 through 2014 Q4. Use the Canadian 2014 Q4 edition issued March 3, 2015 for all training labels and domestic lags. This was available before the first issue on March 31, 2015. For subsequent issues take each new domestic lag from its own edition. Compare the fitted domestic equation with the same equation refitted with each indicated addition. Include the training mean and an unchanged last reading as controls. No coefficients update during scoring.

## First estimates from 2015 Q2 to 2025 Q4

Each cell shows GDP / exports. Mean absolute errors are in percentage points. Signs compare growth with zero. Changes compare growth with the last known rate in *q−1*, so a change can span two quarters. A tie earns no directional credit.

| Inputs | Error, 43 | Error excluding 2020–21, 35 | Error in 2022–25, 16 | Signs / 43 | Changes / 43 |
|---|---:|---:|---:|---:|---:|
| Training mean | 0.934 / 2.310 | 0.340 / 1.505 | 0.353 / 1.589 | 34 / 27 | 32 / 30 |
| Last reading | 1.542 / 3.913 | 0.440 / 2.447 | 0.412 / 2.848 | 27 / 19 | 0 / 0 |
| Domestic | 0.964 / 2.399 | 0.320 / 1.562 | 0.302 / 1.703 | 33 / 25 | 32 / 30 |
| Add US GDP | 1.034 / 2.577 | 0.421 / 1.533 | 0.468 / 1.546 | 33 / 21 | 29 / 31 |
| Add US imports | 0.926 / 2.430 | 0.338 / 1.528 | 0.358 / 1.693 | 35 / 23 | 30 / 29 |
| Add both US releases | 0.968 / 2.556 | 0.398 / 1.531 | 0.433 / 1.590 | 33 / 23 | 30 / 31 |
| Add CAD per USD | 0.960 / 2.418 | 0.301 / 1.541 | 0.323 / 1.804 | 32 / 21 | 34 / 35 |
| Add WTI | 0.921 / 2.436 | 0.304 / 1.513 | 0.356 / 1.738 | 35 / 24 | 32 / 32 |
| Add both prices | 0.926 / 2.417 | 0.299 / 1.504 | 0.337 / 1.737 | 35 / 22 | 32 / 32 |
| Add all four | 0.885 / 2.382 | 0.302 / 1.448 | 0.330 / 1.741 | 33 / 24 | 33 / 33 |

The combined model beat the domestic equation on 23 GDP and 24 export observations, falling to seven of 16 for each in 2022–25. During the eight stress quarters its GDP error fell from 3.783 to 3.436 and its export error rose from 6.061 to 6.467. The exchange rate alone improved export change calls from 30 to 35 while worsening the sign count and point error. US imports include purchases from Canada. Common shocks and correlated indicators prevent a causal interpretation. These periods are exposed and the comparisons exploratory. No specification was selected for adoption.

## December 31, 2026 reconstruction

In the December vintage, US Q3 real GDP grew 1.054% and imports grew 4.487%. October–November averaged CAD 1.41685 per USD and USD 95.725 per barrel, up 1.178% and 16.482% from July–August. The last available [daily exchange quote](https://fred.stlouisfed.org/series/DEXCAUS) was 1.4339 on December 24 and [WTI](https://fred.stlouisfed.org/series/DCOILWTICO) was 80.90 on December 29. Daily dates indicate observation, without establishing publication by quarter-end.

Canada's November 30 release showed Q3 GDP growth of 0.545% and export growth of −0.618%. For 2027 Q1 the domestic equations imply 0.598% and 0.382%. Adding all four implies 1.117% and 1.526%. These are unscored diagnostics reconstructed January 2, 2027. The later sample gives little reason to rely on that larger estimate.

## Repeat the test

Use the [rolling release archive](../rolling/README.md) in `$early` and the [2020 Q1 onward volume captures](../signals/acquire.md#historical-volume-checks) in `$volumes`. Set `$scratch` to a private directory outside the checkout. Capture into a new folder and preserve it for offline use.

```sh
python3 -B -m studies.fit.pulse.external capture "$scratch/market" "$early" "$volumes" --latest 2026Q4 > "$scratch/new.json"
python3 -B -m studies.fit.pulse.external replay "$scratch/market" "$early" "$volumes" --latest 2026Q4 > "$scratch/replay.json"
cmp "$scratch/new.json" "$scratch/replay.json"
python3 -B -m unittest studies.fit.pulse.test_external -v
```

For a new quarter, extend the volume captures first, change the quarter and use fresh destinations. Check the latest reference dates against the publishers. New captures can revise historical prices. Retain the original manifest and compare by issue. The grading endpoint stays at 2025 Q4. The output includes coefficients, inputs, issue and release dates, forecasts, first estimates, errors, decline detection and false alarms. Neither this calculation nor its refresh modifies an issued forecast or opens the annual grade.
