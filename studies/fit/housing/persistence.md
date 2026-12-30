# How much growth comes from extrapolating efficiency?

**Extending the fitted trend into 2014–19 explains most of the average GDP growth error in these two simulations.** Removing it also makes inflation too low. The experiment changes the path of one input after the training cutoff and lets the economy respond. It cannot tell us whether a real trend broke in 2014.

[Measured inputs](../renewal/measurement.md) already include hours, employment, multifactor productivity and labour composition. The search fits an additional multiplicative efficiency increment every quarter. That increment can compensate for mistakes elsewhere, such as capacity, utilization, relative prices or the composition of production. All jointly passing settings add 0.50–0.60% per quarter. Suppressing the increment for the entire training period would be a different experiment.

## Stopping the increment after 2013

Keep the selected parameters, completed history through 2013 Q4 and all 128 dated paths under each law. From 2014 Q1 use only the measured efficiency inputs and the existing random shocks. Apply this change equally to fiat, Bitcoin and its fixed-base twin. Compare the same 19 quarterly growth rates and four-quarter inflation rates from 2015 Q1 to 2019 Q3. Growth of real business output per hour is the mean of four-quarter changes. The model excludes occupied shelter from this productivity proxy.

| Economy | Consumption | GDP | Growth gap | GDP per person | Annual inflation | Output per hour |
|---|---:|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | 0.118 pp | 0.125% | 1.652% | 0.201% |
| Uniform fiat, continue | 1.100% | 0.988% | 0.112 pp | 0.689% | 1.354% | 2.494% |
| Uniform fiat, stop | 0.553% | 0.431% | 0.122 pp | 0.133% | 0.921% | 0.584% |
| Downturn fiat, continue | 1.054% | 0.946% | 0.108 pp | 0.647% | 1.298% | 2.289% |
| Downturn fiat, stop | 0.564% | 0.449% | 0.115 pp | 0.152% | 0.904% | 0.565% |
| Uniform Bitcoin, continue | 0.862% | 0.798% | 0.064 pp | 0.499% | −5.116% | 2.079% |
| Uniform Bitcoin, stop | 0.375% | 0.281% | 0.094 pp | −0.016% | −5.586% | 0.248% |
| Downturn Bitcoin, continue | 0.838% | 0.759% | 0.079 pp | 0.460% | −5.129% | 1.894% |
| Downturn Bitcoin, stop | 0.392% | 0.297% | 0.096 pp | −0.001% | −5.562% | 0.231% |

Removing the extra growth factor cuts average quarterly GDP growth in fiat by 0.557 points under uniform draws and 0.497 points under downturn draws. The matched Monte Carlo standard errors are 0.001 and 0.002 points. The corresponding inflation changes are −0.432 and −0.395 points. Small simulation errors say little about the historical plausibility of the cutoff. The Canadian observations represent a fiat economy. The fixed-base numbers describe the same change in assumptions in a hypothetical economy.

## The timing still matters

Root mean square errors of mean fiat paths against the 19 dates are in percentage points.

| Rule | Consumption | GDP | Gap | Inflation |
|---|---:|---:|---:|---:|
| Uniform, continue | 0.699 | 0.934 | 0.695 | 0.518 |
| Uniform, stop | 0.425 | 0.813 | 0.764 | 0.855 |
| Downturn, continue | 0.659 | 0.907 | 0.704 | 0.545 |
| Downturn, stop | 0.419 | 0.785 | 0.742 | 0.866 |

Even after the intervention, the GDP path misses typical dates by much more than the error in average growth. The gap's dated fit worsens under both shock laws. Real investment per worker falls 7.52% under uniform shocks and 6.61% under downturn shocks between 2014 and 2016, closer to the 10.84% Canadian decline. Its components still disagree. In the uniform experiment, real residential investment per worker falls 11.65% while Canada's rises 6.47%. Business structures and equipment fall 6.84% against a 23.25% Canadian decline.

These figures come from an additional 1,536 histories, including 768 reruns of the primary comparison. No paths failed. The experiment was added after calibration and retains the original selection. A future rule for persistence needs evidence observable before the forecast, such as sector-level capital services, output per hour, vacancies and utilization. Choosing an end date to match realized growth would reuse the development outcomes.

[Results](persistence.json) · [Code](persistence.py) · [Methods](methods.md) · [Training search](search.md)
