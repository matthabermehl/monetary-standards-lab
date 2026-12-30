# Canadian operating credit, production and inflation expectations

**The revised model reduces the opening contraction and tracks quarterly GDP and inflation more closely. It overstates average growth and still gets the direction of the investment change wrong.** None of the 501 settings tested met the historical criteria. This study leaves G01 open. It provides no ranking of monetary standards.

Read the [transaction trace](diagnosis.md), [methods and reproduction commands](methods.md) and [independent reviews](../../../docs/REVIEWS.md). The [calibration](calibration.json), [15-scenario results](report.json) and [additional shock sensitivity](sensitivity.json) are available separately.

## What changed first?

1. **Opening finance.** The ten firms can start with existing customers, invoices falling due and [conditional operating lines](finance.md). At the same uniform settings, the first simulated GDP change improves from −10.19% to −5.61%. Canada recorded +1.13%. The model falls another 2.39%, then rebounds 7.17% as firms accumulate cash and collect earlier invoices. This happens even though firms plan less production. These three changes alone make the volatility criterion impossible at the selected settings.
2. **Production.** An equipment sale out of stock can raise the next sales forecast and trigger faster restocking at the same time. [Smoothing equipment sales and phasing replenishment](production.md) reduces the standard deviation of the final 63 training growth rates from 1.351 to 0.878 points. Canada recorded 0.640. Both comparisons hold the other rules and parameter values fixed. All 67 changes count toward the official score.

## Did fiat reproduce Canada?

The earlier [renewal model](../renewal/README.md) is rerun with its own parameters on the same new tapes. The updated model is called continuity in the files. Growth rates are quarterly averages from 2015 Q1 to 2019 Q3. Inflation is the average of 19 overlapping four-quarter CPI changes. Investment compares the mean levels per worker in 2016 and 2014.

| Economy | Consumption | GDP | Consumption less GDP | CPI | Investment per worker |
|---|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | +0.118 pp | 1.652% | −10.84% |
| Previous fiat, uniform | 0.536% | 0.422% | +0.114 pp | 2.071% | +2.36% |
| Revised fiat, uniform | 0.770% | 0.746% | +0.025 pp | 1.898% | +9.48% |
| Previous fiat, downturn | 0.621% | 0.527% | +0.094 pp | 2.061% | +4.92% |
| Revised fiat, downturn | 0.733% | 0.698% | +0.034 pp | 1.882% | +7.75% |

The earlier uniform fit reproduces the averages for consumption and GDP quite closely. Its quarterly movements are much too large. The revision improves the dated GDP, gap and CPI errors in both searches. The consumption error grows. The [growth decomposition](diagnosis.md#why-did-average-gdp-growth-rise) traces most of the higher average GDP growth to the selected settings.

| Root mean squared error of quarterly mean paths, pp | Consumption | GDP | Gap | CPI |
|---|---:|---:|---:|---:|
| Previous, uniform | 0.558 | 1.736 | 1.758 | 0.565 |
| Revised, uniform | 0.622 | 0.976 | 0.788 | 0.451 |
| Previous, downturn | 0.584 | 1.385 | 1.284 | 0.549 |
| Revised, downturn | 0.607 | 1.065 | 0.940 | 0.425 |

### Survey expectations and Bitcoin

The [50 Canadian business surveys](survey.md) support a learning gain of 0.10 and an anchor weight of 0.511 in this specific calculation. Removing six crisis-period survey responses lowers the estimated weight to zero. The survey asks businesses about the next two years. Applying its response to an annualized next-quarter forecast in both systems is an assumption. The inflation forecast feeds into wages, prices, purchasing decisions and the real cost of funding projects. Realized prices then update beliefs.

Apply the same calibration, rules, dated inputs and shocks to fiat, Bitcoin and a relabelled fixed-stock twin. The latter two match in every history. Their main anchor is −2%, compared with +2% under fiat. The common-prior scenario changes the persistent anchor as well as the initial forecast. The table uses the uniform selection. See [the project decisions](diagnosis.md#why-can-the-bitcoin-outcome-change-so-much).

| Bitcoin assumption | Four-quarter CPI | Investment per worker, 2014–16 | Scored quarters without investment |
|---|---:|---:|---:|
| Survey response, change in bank reserve pressure | −4.43% | +1.52% | 0 |
| Pressure level | −1.28% | +5.83% | 0 |
| No direct pressure term | −4.72% | +3.56% | 0 |
| Common +2% anchor | −1.04% | −13.64% | 0 |
| Earlier learning and credibility | −26.52% | Undefined | 19 |

Under earlier learning, the fixed-stock economy has no investment in 2014 and no project requests in any scoring quarter. The survey response removes that shutdown under both selections. This sensitivity makes forecasts about actual Bitcoin institutions premature.

### Household savings and investment coverage

The [deposit rule](savings.md) initially restricts 22.51% of household balances. Releasing a deposit changes spending authority without creating income. The last positive term balance is in 2010 Q2 for fiat and 2013 Q2 for Bitcoin under both primary settings. No deposits remain restricted in the scoring window. The small effect of the liquidity control there reflects prior history. The model does not sustain the Canadian split between liquid and term deposits.

The opening basket includes housing and public investment. Comparing with [broad real gross fixed capital formation](assets.md) gives Canadian growth of −5.88% in 2015 and −5.27% in 2016, or −10.84% over two years. Lagging employment a quarter gives −10.75%. The previous all-industry nonresidential series gives −18.58%. Both investment coverage and price measurement differ. In the revised uniform fiat run the two annual changes are **+5.65% and +3.62%**. Expansion accounts for 89.5% of the additional 2016 installations. The [installation ledger](diagnosis.md#which-investments-rise) separates replacement and expansion. The five expenditure categories use fixed weights on the same physical stock, so they cannot reproduce the different movements of housing and business equipment.

## What did calibration and the additional runs establish?

The two fiat searches considered 259 and 242 settings. All missed the volatility criteria for consumption, GDP and the gap in both the search and recheck. All 33,312 calibration paths completed. The table gives the selected diagnostics on the fresh training tapes. Each absolute error must be at most 0.20 points, with Monte Carlo standard error at most 0.10, on both original batches.

| Training through 2013 Q4 | Canada | Uniform | Downturn |
|---|---:|---:|---:|
| Consumption growth mean | 0.749 | 0.656 | 0.613 |
| Consumption growth SD | 0.463 | 0.753 | 0.758 |
| GDP growth mean | 0.636 | 0.506 | 0.466 |
| GDP growth SD | 0.639 | 1.449 | 1.452 |
| Gap mean | 0.113 | 0.149 | 0.146 |
| Gap SD | 0.631 | 1.158 | 1.146 |
| Four-quarter CPI mean | 1.940 | 1.966 | 1.911 |
| Four-quarter CPI SD | 0.919 | 0.757 | 0.750 |

**Both searches set all three random shock amplitudes to zero.** Each 128-world run at the revised settings repeats a single trajectory for each arm and scenario. The uniform and downturn labels indicate which search selected the settings. The observed difference comes from the drift chosen along different search paths. Canadian inputs still change over time. All 13,824 scheduled arm histories completed, including the earlier model with its original nonzero disturbances.

The [additional check](methods.md#separate-shock-sensitivity) restores the earlier random amplitudes while keeping the new drift. All 3,072 histories completed, with 128 distinct GDP paths per arm in each of the eight comparisons. The financing and planning effects persist.

| Fiat with earlier shock sizes | Uniform | Downturn |
|---|---:|---:|
| Opening growth, previous finance → full | −10.19% → −5.61% | −10.22% → −5.63% |
| Later training SD, previous planning → full | 1.426 → 0.902 pp | 1.392 → 0.921 pp |
| Mean development GDP growth | 0.730% | 0.661% |
| Mean four-quarter CPI | 1.899% | 1.871% |
| Investment per worker, change between mean levels | +7.37% | +5.53% |
| Smallest individual 2014–16 change | +1.85% | −2.38% |

Eight of 128 downturn histories and no uniform histories in the full sensitivity show a net two-year investment decline. None of these 256 histories falls in both years. The sample extremes are descriptive. This additional check had no role in selecting the fitted parameters.

## Next research priorities

1. Reconstruct the opening deposits, outstanding invoices and scheduled payroll from pre-1997 activity. Test whether the first three transitions still force excess volatility while retaining every scored date.
2. Test how long each buyer can defer replacement, separately from expansion. Compare project returns and cancellations in extraction and exposed suppliers with the direction of the Canadian decline.
3. Investigate the sensitivity of beliefs to the survey horizon, publication lag and crisis years. Establish how persistent the initial monetary anchor should be before treating the absence of a shutdown as robust.
4. Reconcile household deposit stocks with nominal spending and add independently measured asset-specific investment decisions. Preserve the broad series and the narrower cross-check.
