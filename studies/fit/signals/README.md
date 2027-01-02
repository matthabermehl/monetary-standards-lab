# What did a year of growth look like on release day?

**The population experiment helped predict the first estimate of Canadian GDP growth. A flat 2% forecast did better after revisions.** Adding the simulation's change in growth to the simple forecast failed the later test. Keep the simple forecast and the population scenario separate while collecting new releases.

## A test with the forecasts fixed before scoring

At the end of each quarter *q*, the last available national accounts covered *q−1*. Predict the percentage change in real GDP from *q* to *q+4*. Both levels are unknown. Read both from the first release covering *q+4*, then from the same February 27, 2026 edition for all targets. This is a four-quarter growth rate, distinct from annual average growth.

The [dated design](lock.md) and fixed equations preceded retrieval of the later evaluation data. We [recorded the forecast ledger](forecast-seal.md) before grading the two windows once. No calls were lost. In the main window, 12 quarterly forecasts issued in 2022–24 predict growth ending in 2023–25. Bias is forecast minus observation. MAE is mean absolute error in percentage points. A turn here means the direction of the change in annual growth since the preceding forecast, with no credit for a tie.

| GDP method | First MAE | First bias | Revised MAE | Turns / 11, first | Inside 80% range / 12, first | Separate 2021 MAE |
|---|---:|---:|---:|---:|---:|---:|
| Simple core | 0.953 | +0.913 | 0.744 | 6 | 12 | 3.857 |
| Last published growth | 1.530 | +0.724 | 1.422 | 5 | 10 | 10.045 |
| Frozen autoregression | 1.120 | +0.846 | 0.970 | 5 | 10 | 6.790 |
| Fixed 2% | 0.838 | +0.693 | 0.684 | 0 | 12 | 3.907 |
| Rolling simulation | 0.859 | −0.748 | 1.359 | 8 | 12 | 4.651 |
| Core plus one change | 0.979 | +0.838 | 0.809 | 5 | 10 | 3.255 |
| Core plus deviation from previous four | 1.021 | +0.799 | 0.806 | 6 | 9 | 3.239 |
| Simulation with population trend | **0.486** | −0.170 | 0.814 | 7 | 12 | 3.910 |

The core lost to 2%. Only the population experiment beat both the core and every benchmark on first estimates. The improvement over the rolling simulation came mainly from getting average growth closer. It got one fewer turn right. Its error was smaller than the fixed forecast's on nine first estimates and on three revised estimates. **All 11 growth rates that could be revised rose** by the common edition. The last observation is itself the first release. Average measured growth went from 1.31% to 1.92%. This diagnostic does not supply advance knowledge of the revisions.

The 12 overlapping observations contain no GDP contractions. The last column is a separate test of four forecasts issued during 2020 for the rebound in 2021. It cannot measure advance warning of the initial collapse. The core missed all seven business investment declines and all eight residential investment declines in the main window. Its GDP ranges averaged 3.83 points wide at nominal 80% and 10.84 at 95%. All 12 first estimates fit in both. These common historical ranges are imprecise guides to risk. Neither their coverage nor the model rankings establish reliability in a new regime.

Inspect [each GDP error and release date](gdp-errors.csv) and [all losses and direction counts](measures.csv). Y is GDP, C household consumption, B business structures and equipment, H residential investment, G government consumption, GI government fixed investment, X exports, M imports, CPI all-items inflation and gap consumption growth less GDP growth. The relative direction compares each forecast with the last published annual rate. CPI uses the same unadjusted series for both editions.

## What changed our interpretation?

1. **Predicting a change.** On 14 [development comparisons](combine.md), adding the simulation's change improved the turn count from five to ten but raised absolute error from 0.735 to 0.812 points. A model can predict a slowdown and make an existing underestimate worse. Neither correction earned a place in the later core.
2. **Explaining low growth.** The [error breakdown](bias.md) traced almost the entire shortfall to the simulated endpoint. The original input froze total population after 2013. [Paired experiments](mechanism.md) extended the earlier population trend of 1.011% a year. In eight matched worlds this raised growth by 0.885 points. Public spending plans contributed 0.581 points, housing needs 0.292 and their interaction 0.012. Raising public staffing limits alone did nothing. Housing investment error grew. This identifies how the simulator works. It cannot establish the effect of immigration or explain the timing of the Canadian recovery in 2017.
3. **Detecting recessions.** The [2008–09 reconstruction](crisis.md) and [archived Bank staff forecasts](staff.md) missed all five overlapping contraction targets in one crisis. Treat the timing and expiry of forecasts as important evidence in their own right.
4. **Monitoring releases.** Run the [quarterly forecast](live.md) and [monthly checks](monthly.md) in separate private folders. [Dated acquisition](acquire.md) and the [forecast log](monitor.md) preserve updates and distinguish late reconstructions from timely calls. Monthly CPI, real manufacturing sales and the overnight target inform reviews without changing the frozen forecasts. Check commitments, fiscal execution and industry evidence separately.
5. **Protecting the next test.** The main and stress outcomes above have been used. Shared annual macroeconomic targets must be tracked as exposed in any later study. Further changes need fresh releases for confirmation. This study leaves the outstanding calibration criteria, formal credit challenge and monetary experiments unchanged.

## Reproduce the annual comparison

Use a fresh private folder outside Git. The reported calculation used Python 3.12.16 and NumPy 2.3.5. Prepare the [earlier real releases](../yearahead/accounts.md#reproduction) under `$scratch/releases` and the 14 [fiscal input paths](../fiscal/reproduction.md) as positional arguments in the stated order. Follow the [historical volume checks](acquire.md#historical-volume-checks) and [price archive](prices.md#reproduction) with `$scratch/volumes` and `$scratch/prices`. For foreign exchange use the Bank of Canada's [noon and daily series](https://www.bankofcanada.ca/2017/03/bank-canada-begins-publishing-new-foreign-exchange/) through 2024 Q3. These historical series may include corrections. The public-input simulation uses household consumption and unadjusted CPI in place of the earlier staff inputs.

```sh
umask 077
python3 -B - "$scratch/fx" <<'PYTHON'
from pathlib import Path
import sys
from studies.fit.signals.projection import exchange
exchange(Path(sys.argv[1]), "2024Q3", capture=True)
PYTHON
python3 -B -m studies.fit.signals.panel forecast "$scratch" "$scratch/locked" "$@" --releases "$scratch/releases" --jobs 4
```

For an independent replication, inspect the saved forecast ledger and seal before the one grading step below. Skip grading for an already scored directory. The final command only exports previously calculated results into a new directory. A replication of known outcomes is a reproducibility check.

```sh
python3 -B -m studies.fit.signals.panel grade "$scratch" "$scratch/locked"
python3 -B -m studies.fit.signals.tables "$scratch/locked" "$scratch/aggregate"
python3 -B -m unittest discover -s studies/fit/signals -t . -v
```

Adapted from Statistics Canada and Bank of Canada data. The analysis and forecasts are the authors' own. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Bank of Canada terms](https://www.bankofcanada.ca/terms/)
