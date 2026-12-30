# What still fails in training?

**No candidate met the historical criteria.** The selected fiat settings match six of eight targets under both shock laws in both batches. The two misses are consumption and GDP growth volatility. The earlier [formation study](../formation/search.md) also missed both inflation targets across its entire search.

## Confirmation on new draws

The sample covers 67 quarterly changes through 2013 Q4 and 64 overlapping annual CPI changes. Standard deviations describe variation through time within a simulated history. The table averages those statistics across the 32 confirmation histories. The allowed absolute error is 0.20 percentage points, with a separate limit of 0.10 on the Monte Carlo standard error.

| Percentage points | Canada | Uniform | Downturn |
|---|---:|---:|---:|
| Consumption growth, mean | 0.749 | 0.782 | 0.781 |
| **Consumption growth, standard deviation** | **0.463** | **0.824** | **0.808** |
| GDP growth, mean | 0.636 | 0.637 | 0.638 |
| **GDP growth, standard deviation** | **0.639** | **0.862** | **0.866** |
| Consumption less GDP growth, mean | 0.113 | 0.145 | 0.144 |
| Consumption less GDP growth, standard deviation | 0.631 | 0.456 | 0.436 |
| Annual CPI inflation, mean | 1.940 | 1.932 | 1.913 |
| Annual CPI inflation, standard deviation | 0.919 | 0.899 | 0.854 |

The search tested 371 uniform and 379 downturn settings. Including the search diagnostics, 25,280 and 25,696 fiat paths completed. No individual batch passed more than six criteria. The lowest batch mean of within-history consumption growth standard deviations was 0.783 under uniform shocks and 0.778 under downturns. Both exceed the upper limit of 0.663. Some settings satisfy GDP volatility, but doing so costs fit elsewhere. The result concerns these settings and this search. It is not a mathematical impossibility result.

The selected quarterly drift is 0.0035 in both cases. The uniform setting uses technology, demand and cost amplitudes of 0, 0.00225 and 0.003. The downturn setting uses 0.003, 0.0015 and 0. Setting an amplitude to zero removes that source of variation. It does not imply that Canada experienced no shocks of that kind.

## Why consumption varies too much

A [separate diagnostic](volatility.json) reuses the 128 fresh fiat training histories per law from the matched replay. Consumption growth and GDP growth have correlation **0.857 and 0.863**, versus **0.379 in Canada**. The two simulated series move together so closely that their difference can be too stable even though both are individually too volatile.

| Diagnostic | Uniform | Downturn |
|---|---:|---:|
| Consumption growth standard deviation | 0.825 | 0.811 |
| Standard deviation of the mean quarterly consumption growth path | 0.792 | 0.791 |
| Share of consumption variance common to the simulated paths | 92.0% | 94.9% |
| Share of GDP variance common to the paths | 97.7% | 92.5% |
| Direct order indexation, covariance share of consumption variance | 80.7% | 83.5% |
| Lower-income group ends with less than one lot of liquid purchasing power, quarters out of 67 | 2.70 | 2.64 |

The spending rule carries over 84% of the lower-income group's previous purchases and 88% of the higher-income group's. It scales both by aggregate hours and productivity growth. Households also respond to income and cash. The covariance measure includes how the direct scaling term varies with all other determinants. It does not measure the effect of removing that term. The common-path and indexation shares overlap and must not be added together.

## What if the historical inputs are smoother?

Turn off random innovations while retaining the fitted drift and observed external conditions. Replace the specified input with constant compound growth between its training endpoints. This changes production as well as demand. Both selected settings give the same results with their innovations switched off.

| Standard deviation, percentage points | Consumption | GDP | Growth gap | Annual inflation |
|---|---:|---:|---:|---:|
| Canada | 0.463 | 0.639 | 0.631 | 0.919 |
| No random innovations | 0.791 | 0.851 | 0.376 | 0.843 |
| Also smooth hours | 0.537 | 0.605 | 0.263 | 0.643 |
| Also smooth efficiency instead of hours | 0.601 | 0.642 | 0.335 | 0.491 |
| Smooth both | 0.213 | 0.199 | 0.194 | 0.269 |
| Remove the mortgage fund, retain observed inputs | 0.748 | 0.861 | 0.372 | 0.873 |

Smoothing hours brings consumption and GDP variability into range while pushing their gap and inflation farther from Canada. Smoothing both suppresses too much variation across the economy. A better next experiment is to keep production exposed to actual hours and test whether households distinguish temporary income fluctuations from persistent changes. These supplemental results were obtained after selection and did not affect the fit.

[Study results](README.md) · [Definitions and reproduction](methods.md#training-volatility-follow-up) · [Search summary](calibration.json)
