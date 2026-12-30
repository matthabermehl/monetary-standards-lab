# From a two-year survey to next-quarter inflation

The Canadian Business Outlook Survey fit gives a quarterly learning gain of **0.10** and a two-year response of **0.489136** to learned CPI. Interpreting the survey as an eight-quarter average of the model's own forecasts gives a next-quarter response of **0.567985**, with the other **0.432015** going to the opening anchor. The fixed-weight control uses **0.489136** directly for the next quarter, as in [continuity](../continuity/survey.md). The two interpretations have the same survey loss.

## Which prices and surveys are available?

The Bank of Canada asks managers for the annual CPI rate over the next two years. The replay uses the four rounded response bins, conditional on an answer, for 2001 Q2–2013 Q3. The April 2004 publication already plots inflation expectations from 2001. The retrieved series is retrospective, and the Bank records corrections to survey history in 2022. [Spring 2004 survey, Chart 8](https://www.bankofcanada.ca/wp-content/uploads/2010/04/2004_BOS_EN_Spring.pdf) · [Survey data and vintage notes](https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/)

The date key identifies the interview quarter. The autumn 2013 interviews ran August 26–September 19 and the results came out October 11. Its five archived shares match the release. June CPI was available July 19. September CPI appeared October 18, after both the interviews and the survey release. The winter 2013–14 survey interviewed November 18–December 12 and fell outside the cutoff because the Bank released it January 13, 2014. [Autumn 2013 survey](https://www.bankofcanada.ca/wp-content/uploads/2013/10/bos-autumn2013.pdf) · [Winter 2013–14 survey](https://www.bankofcanada.ca/wp-content/uploads/2014/01/bos_winter2013.pdf) · [June CPI release](https://www150.statcan.gc.ca/n1/daily-quotidien/130719/dq130719a-eng.pdf) · [September CPI release](https://www150.statcan.gc.ca/n1/daily-quotidien/131018/dq131018a-eng.htm)

The main fit uses completed CPI quarters through `t−1` for a survey conducted in quarter `t`. The extra-lag fit stops at `t−2`, retains the same survey dates and treats the older signal as the forecaster's current information. Both use the historical CPI index and the [continuity seasonal correction and category likelihood](../continuity/survey.md#measurement-and-fit). The input levels have been checked against the June 2013 historical table. Individual monthly publication vintages and interview-day information sets were not rebuilt. The sensitivity concerns one extra quarter of CPI availability, with no partial current-quarter price inputs.

The crisis sensitivity omits the six interviews from 2008 Q3 through 2009 Q4 inclusive and retains all available CPI in the learning history. The autumn 2008 bins in the capture match the October release of its August 25–September 19 interviews. The next survey's November–December interviews report a sharp drop in inflation expectations. Dropping these interviews changes the sample used for scoring. CPI from the omitted interval can still influence the remaining forecasts. [Autumn 2008 survey](https://www.bankofcanada.ca/wp-content/uploads/2010/04/bos1008e.pdf) · [Winter 2008–09 survey](https://www.bankofcanada.ca/wp-content/uploads/2010/04/bos0109e.pdf)

## How the horizon changes the forecast

Let `a` be the annual inflation anchor, `L` the learned annual-equivalent CPI rate and `g` the EWMA learning gain. For an opening deviation `d = L − a`, the base next-quarter annual equivalent is `a + r*d`. To project the survey horizon, suppose future realized CPI equals each base forecast, with the reserve term and numerical limits set aside for this projection. Updating after the first hypothetical close produces the new learned deviation `(1−g)*d + g*r*d`. Forecast `h` thus puts weight `r*(1−g+g*r)^(h−1)` on the starting deviation. Solve for `r` so the arithmetic mean of those weights over eight quarters equals the fitted survey response. An arithmetic mean of annual-equivalent rates uses the survey likelihood's linear scale. The survey does not specify a quarterly forecast path or exactly how respondents aggregate it.

| Interpretation of the same survey slope | Next-quarter learned weight |
| --- | ---: |
| Direct application, equivalent to a one-quarter horizon | 0.489136 |
| Four-quarter mean with EWMA feedback | 0.525370 |
| Eight-quarter mean with EWMA feedback | 0.567985 |
| Quarter-eight terminal forecast with EWMA feedback | 0.634694 |
| Eight-quarter mean of directly imposed geometric weights `r^h` | 0.837896 |

The final row makes projected CPI decay directly by `r` each quarter. It implicitly uses full EWMA gain in the projection, whereas the fitted gain is 0.10. With the fitted gain and the eight-quarter mean, the learned deviation decays by a factor of 0.956798 after each forecast-consistent close. The forecast for quarter eight puts 0.416946 on the starting deviation and the initial weight is 0.567985. These are conditional forecast paths. Fresh price observations change the learned state each quarter.

## Training fits and identification

| Fit | Survey quarters | Gain | Two-year response | One-quarter response | Mean loss (nats) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous-quarter CPI | 50 | .10 | .489136 | .567985 | 1.022992 |
| One extra quarter of CPI lag | 50 | .10 | .149204 | .196403 | 1.041407 |
| Omit crisis interviews | 44 | .05 | 1.000000 | 1.000000 | .953881 |
| Extra CPI lag and omit crisis interviews | 44 | .05 | .660128 | .696047 | .973324 |
| Constant survey location, all interviews | 50 | | 0 | 0 | 1.043163 |
| Constant survey location, omit crisis interviews | 44 | | 0 | 0 | .982446 |

Extra lag reduces the improvement over the matching constant-location benchmark from 0.020171 to 0.001756 nats per quarter. Omitting crisis interviews moves the main fit to the upper bound for the response. All 20 main-fit profile points are within 0.004120 nats per quarter of the optimum and imply next-quarter responses between 0.295816 and 0.923431 under the eight-quarter projection. This is a grid sensitivity, with no sampling confidence interpretation. The binned, quota-sampled Canadian firm responses support a weakly identified illustrative rule. They give no direct observation of household or fixed-stock expectations, effective forecast horizon, or the reserve-pressure response.

## Simulation and replay

Use the same gain and next-quarter response in all arms. Opening learned CPI equals the scenario anchor, +2% in fiat and −2% in Bitcoin and the fixed-stock comparator. The opening expectation therefore starts at its own prior before the inherited reserve adjustment. At the first close, the completed-quarter annual equivalent initializes the learned rate. Later closes update it by the gain times the difference between realized and learned inflation. A one-percentage-point increase in an annual-equivalent CPI realization after initialization raises the following base forecast by 0.0568 percentage points under the eight-quarter mapping and 0.0489 under the fixed-weight control, holding the prior state fixed.

Store `1 − r` in the existing belief's credibility field. `beliefs.forecast` applies its usual reserve-pressure adjustment and limits, and renewal's forecast attribution reads the same anchor and learned blend. The fixed-weight control uses the same gain, same opening prior and same close update for each arm. The survey's free location and dispersion are separate from the scenario anchors and are used only for the response likelihood.

Replay validates the original capture's request fingerprints and bounded source dates. It reads the capture outside the checkout and runs offline. All numerical comparisons here use survey training data. The runtime checks use synthetic price observations.

```sh
../.venv/bin/python -B -m studies.fit.formation.survey ../continuity-inputs/survey
../.venv/bin/python -B -m unittest studies.fit.formation.test_survey studies.fit.continuity.test_survey -v
```
