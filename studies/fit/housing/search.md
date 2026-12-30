# Which settings reproduce the training averages and volatility?

**110 of 641 candidates met all eight criteria in both batches.** The [previous study](../transition/search.md) found no joint pass in 750 candidates. The search here varies the efficiency trend and three shock amplitudes. The detailed housing and foreign-investment assumptions are held fixed during selection.

| Fiat search | Candidates | Pass first batch | Pass second batch | Pass both | Simulations including sensitivity calculations |
|---|---:|---:|---:|---:|---:|
| Uniform | 374 | 63 | 88 | 58 | 25,280 |
| Downturn | 267 | 57 | 62 | 52 | 17,760 |

All simulations finished. Each candidate faced 32 search histories and 32 separate confirmation histories. The search also evaluates nearby parameters to see whether the data distinguish them. Each batch uses 67 changes from 1997 Q2 through 2013 Q4 for real consumption, GDP and their difference, and 64 annual price changes. The limits are 0.20 percentage points for each absolute error and 0.10 points for each Monte Carlo standard error.

## The selected settings

| Confirmation statistic, percentage points | Canada | Uniform | Downturn |
|---|---:|---:|---:|
| Consumption growth, mean | 0.749 | 0.865 | 0.820 |
| Consumption growth, standard deviation | 0.463 | 0.617 | 0.619 |
| GDP growth, mean | 0.636 | 0.753 | 0.711 |
| GDP growth, standard deviation | 0.639 | 0.758 | 0.778 |
| Consumption less GDP growth, mean | 0.113 | 0.112 | 0.110 |
| Consumption less GDP growth, standard deviation | 0.631 | 0.554 | 0.578 |
| Four-quarter inflation, mean | 1.940 | 1.839 | 1.796 |
| Four-quarter inflation, standard deviation | 0.919 | 0.905 | 0.869 |

The standard deviations summarize volatility over time within each history. The largest confirmation error is on consumption volatility under both laws. The largest confirmation simulation standard errors are 0.055 and 0.069 points. Both occur for average inflation. A separate replay using independently downloaded inputs reproduced the selected candidates' means, residuals and simulation standard errors for all 128 search and confirmation histories.

| Parameter, fraction per quarter | Selected uniform | Range among joint passes | Selected downturn | Range among joint passes |
|---|---:|---:|---:|---:|
| Efficiency drift | 0.00550 | 0.005–0.006 | 0.00500 | 0.005–0.006 |
| Technology amplitude | 0.00075 | 0–0.00450 | 0.00300 | 0–0.00450 |
| Demand amplitude | 0 | 0–0.00225 | 0 | 0–0.00225 |
| Cost amplitude | 0.00675 | 0.00375–0.00825 | 0.00600 | 0.003–0.009 |

The ranges describe the tested settings. A zero demand amplitude removes that random shock in the selected replay. Household demand still responds to conditions. The [calibration](calibration.json) flags weak identification under both loss weightings. Several combinations of technology, cost and demand changes fit these same targets. The data also leave the assumed investor preferences untested by this search.

The drift compounds on top of a [separately constructed efficiency contribution](../renewal/measurement.md). Under the selected settings the extra factor alone grows 2.22% or 2.02% per year. The production function also depends on utilization, hours and installed business assets. No one-to-one mapping connects drift to official output per hour. The [persistence check](persistence.json) ends this adjustment in 2014 without changing the training histories.
