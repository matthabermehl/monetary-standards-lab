# Canadian business inflation expectations

The Bank of Canada Business Outlook Survey supports an illustrative quarterly learning gain of **0.10** and an anchor weight of **0.510864**. The fit uses 50 quarterly surveys published by the end of 2013. It scores all four response ranges without assigning point expectations to firms. The gain profile is nearly flat and the anchor weight moves to a boundary when the crisis-period surveys are omitted.

## Sources and information dates

The survey interviews senior managers at approximately 100 Canadian firms. Its inflation question covers the annual CPI rate over the next two years. Chart 20 reports the shares expecting below 1%, 1–2%, 2–3%, or above 3%, and the share without an answer. Valet returns these five bins from 2001 Q2. The date keys identify reference quarters. The 2013 Q3 survey was interviewed August 26–September 19 and released October 11. The 2013 Q4 survey was interviewed November 18–December 12 and released January 13, 2014, so it is outside the capture. The Bank notes corrections to historical survey data in 2022. The capture is a retrospective survey vintage with a pre-2014 publication cutoff. [Bank of Canada survey data and vintage notes](https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/) · [Autumn 2013 release](https://www.bankofcanada.ca/wp-content/uploads/2013/10/bos-autumn2013.pdf) · [Winter 2013–14 release](https://www.bankofcanada.ca/wp-content/uploads/2014/01/bos_winter2013.pdf)

The CPI input contains 222 Canadian all-items monthly index levels, from January 1995 through June 2013, in Statistics Canada vector `41690973`. The WDS response includes archive release timestamps as late as 2021. All 222 values agree to the reported tenth with the June 2013 historical release, published July 19. That verifies the levels against an archive issued by the cutoff. Individual month-by-month first-release vintages were not rebuilt. The regression uses no CPI from the reference survey quarter. The latest CPI input was published July 19, 2013, before the interviews for the final survey began. [Statistics Canada June 2013 Table 5](https://www150.statcan.gc.ca/n1/pub/62-001-x/2013006/t040-eng.htm) · [June 2013 initial release](https://www150.statcan.gc.ca/n1/daily-quotidien/130719/dq130719a-eng.pdf)

## Measurement and fit

Average the three monthly levels to obtain a quarterly index. Subtract a seasonal term from each completed quarter's log price change. Estimate that term using the preceding four occurrences of the same calendar quarter. For each of those observations, subtract one quarter of its trailing four-quarter log price change from its log one-quarter change. This estimates the recurring seasonal movement using only older indices. Convert the corrected quarterly change to a decimal rate `r` and update the filter with annual equivalent `(1+r)^4 - 1`. The first corrected observation, 2000 Q1, initializes the filter. A survey in quarter `t` uses the filter through quarter `t−1`.

For each candidate quarterly gain, use a logistic distribution with a common scale and location that shifts linearly with the filtered rate. Estimate a free location at the mean filtered rate, a positive dispersion and a weight between zero and one on departures from that mean. The probability of each category is the logistic interval mass at the published cut points of 1, 2 and 3 percentage points. Both tails are open-ended. Normalize the four rounded substantive shares by their sum and minimize their mean cross-entropy in nats, weighting quarters equally. This is a loss on published shares. Quota-sampled firms, rounding and variation in sample composition limit a sampling-uncertainty interpretation. The gain grid spans .05 to 1.00 in steps of .05, with a separately fitted constant-location comparator. The profiled numerical bounds are 0–4 pp for location and .05–5 pp for dispersion.

| Fit | Quarters | Quarterly gain | Anchor weight | Location (pp) | Scale (pp) | Mean loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Adaptive survey fit | 50 | .10 | .510864 | 2.175642 | .349860 | 1.022992 |
| Constant location | 50 | 0 | 1.000000 | 2.172848 | .359127 | 1.043163 |
| Omit 2008 Q3–2009 Q4 survey responses | 44 | .05 | 0.000000 | 2.212479 | .317952 | .953881 |

All 20 adaptive profile points are within 0.00412 nats per quarter of the best point. A gain of .35, the inherited value, yields a fitted anchor weight of .858332 and a loss of 1.026262. Pronounced changes in the estimated anchor weight trade off against small changes in loss. The omitted-crisis check retains the dated CPI history and removes only the six survey scores. Its loss is calculated on a different sample. These comparisons show weak separate identification of the two coefficients.

## Simulation use

Use the estimated anchor weight and gain in all three arms. At opening, initialize the learned rate at the scenario prior, +2% for fiat and −2% for both fixed-stock labels in the main comparison. Before each quarter's transactions, compute `anchor + (1 - anchor_weight) * (learned - anchor)` in annual decimal units. The reserve signal and numerical bounds apply after computing this base. At close, record the completed quarter's annual-equivalent CPI and its error against the forecast. The first realization initializes learned inflation. Each later realization moves it by `gain * (realized_annual - learned)`. The anchor weight stays constant. The fitted survey location and scale enter the survey likelihood only.

The survey observes beliefs about a two-year horizon. The simulator uses the fitted response as a proxy for how its annual-equivalent next-quarter belief reacts to a completed CPI observation. The calibration gives no estimate for the reserve signal, household beliefs, or beliefs under fixed settlement reserves. A constant weight is a parsimonious comparison with the inherited feedback from forecast error to credibility. The coefficients are conditional on the survey population, horizon, lag and price transformation.

## Replay

From the checkout with Python 3.11 or later, capture into a new directory outside Git. The CLI checks series identity, date coverage, values and units before writing the capture. Replay validates both request URLs, UTC retrieval times, byte counts and SHA-256 hashes and runs without network access.

```sh
../.venv/bin/python -B -m studies.fit.continuity.survey capture ../continuity-inputs/survey
../.venv/bin/python -B -m studies.fit.continuity.survey replay ../continuity-inputs/survey
../.venv/bin/python -B -m unittest studies.fit.continuity.test_survey -v
```

The December 30, 2026 retrieval recorded these raw response hashes. Retain the captures outside Git.

| Source | SHA-256 |
| --- | --- |
| Bank of Canada Valet response | `e45437e014f7873d989f8662d00cca8814e61294018e632bd17d39fce5efbbb0` |
| Statistics Canada WDS response | `d7ade205ace17a181c810491f0b90505b74e96befab5d7654cf368e42bb4bd76` |
