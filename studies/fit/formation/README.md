# Canadian opening balances and investment decisions

**The first simulated GDP change is now close to Canada's. The fiat model still fails the historical test.** It overstates growth, misses the second year of the investment decline and predicts deflation in 2015–19. The most consequential finding is that equipment orders keep going to suppliers that closed in 1995. Redirecting those orders at the switch improves inflation and worsens growth and investment.

[Opening transactions](opening.md) · [Investment breakdown](investment.md) · [Supplier experiment](routing.md) · [Calibration failures](search.md) · [Methods and reproduction](methods.md) · [Independent reviews](../../../docs/REVIEWS.md)

## How closely does fiat track Canada?

Consumption and GDP are average quarterly real growth from 2015 Q1 through 2019 Q3. The gap is consumption growth less GDP growth. CPI is the average of the 19 overlapping four-quarter changes. Investment measures the change in broad real fixed investment per worker from 2014 to 2016. Both sets of previous settings were rerun on the matched tapes.

| Economy | Consumption | GDP | Growth gap | CPI | Investment per worker |
|---|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | +0.118 pp | +1.652% | −10.84% |
| Previous fiat, uniform | 0.770% | 0.746% | +0.025 pp | +1.898% | +9.48% |
| Revised fiat, uniform | 0.916% | 0.800% | +0.115 pp | −2.281% | +1.24% |
| Previous fiat, downturn | 0.733% | 0.698% | +0.034 pp | +1.882% | +7.75% |
| Revised fiat, downturn | 0.914% | 0.778% | +0.136 pp | −2.377% | +0.57% |

The uniform run gets the growth gap close because it overstates consumption and GDP growth by almost the same amount. Comparing each quarter with the observed date gives a more useful picture. The GDP and gap errors improve under both shock laws. The consumption and inflation errors grow.

| Root mean squared error of quarterly mean paths, pp | Consumption | GDP | Gap | CPI |
|---|---:|---:|---:|---:|
| Previous, uniform | 0.622 | 0.976 | 0.788 | 0.451 |
| Revised, uniform | 0.708 | 0.863 | 0.491 | 3.978 |
| Previous, downturn | 0.607 | 1.065 | 0.940 | 0.425 |
| Revised, downturn | 0.697 | 0.846 | 0.490 | 4.071 |

## What changed?

### 1. Eight quarters of transactions before scoring

The run-in uses [1995–96 Canadian activity](prehistory.md). Firms pay workers, collect invoices, carry debts and order equipment before the first scored quarter. The first three GDP changes under uniform shocks average +1.01%, +0.87% and +2.89%, compared with −5.61%, −2.39% and +7.17% in the previous fit. Canada recorded +1.13%, +1.29% and +1.02%. The first four changes account for 17% of the revised training variation, down from 65%. The full standard deviation falls from 1.45 to 1.06 points. The final 63 changes remain too volatile at 0.99 points against Canada's 0.64.

But the [opening cash allocation](opening.md) also closes both modeled construction firms before 1997. The corporate cash-to-revenue ratio funds only 0.223 quarters of modeled payroll. A broader payroll denominator gives 0.607 quarters and keeps all ten firms active. The two sources cover different populations. Even after the run-in, simulated cash and invoices depart from the observed scale. Corporate cash is 0.663 quarters of simulated sales versus a 1996 Q4 historical ratio of 0.163. Unpaid trade claims are 0.005 versus 0.459 for broader receivables and accrued revenue.

### 2. Replacement, expansion and the supplier network

Firms can delay [replacement starts](projects.md) while the equipment keeps wearing out. Suppliers adjust expansion to their exposure to extraction buyers. Simulated extraction investment falls 38.57% under uniform shocks. Total investment per worker falls 2.55% in 2015 and rises 3.90% in 2016. Canada recorded −5.88% and −5.27%. The [buyer ledger](investment.md) shows that expansion and replacement at exposed suppliers offset the decline.

In the primary uniform fiat run, **45.53% of funded equipment orders go unfilled**. All of them go to the two inactive suppliers. At the same settings, [redirecting those orders once](routing.md) raises inflation to +1.215% and investment growth to +8.78%. It also changes the share supplied in-house. This is a follow-up prompted by the development result. It leaves the original calibration unchanged.

### 3. Expectations and the fixed-stock comparison

A [two-year business survey](survey.md) implies a next-quarter response of 0.568 to learned inflation under a forecast path that updates each quarter. A direct transfer gives 0.489. One extra quarter of lag in the survey fit reduces the estimate to 0.196. Omitting the crisis interviews raises it to 1.0. The data provide weak evidence about the short horizon. Changes in reserve pressure also affect forecasts. Wage, price, spending and investment decisions feed back into later beliefs.

Both economies use the same ten-firm starting design, prehistory, decisions, credit tests, shocks, settlement order and learning rules. Fiat starts from +2% and Bitcoin from −2%. These anchors persist. A common +2% control changes the initial belief and the ongoing anchor. Uniform shocks give the following results.

| Expectation assumption | Fiat CPI | Bitcoin CPI | Bitcoin investment per worker |
|---|---:|---:|---:|
| Eight-quarter survey projection | −2.28% | −8.82% | +7.79% |
| Direct survey weight | −1.73% | −7.95% | +7.00% |
| Additional lag in estimation | −0.42% | −5.91% | +0.58% |
| Omit crisis interviews | −2.91% | −11.31% | −22.38% |
| Common +2% anchor | −2.28% | −4.76% | +1.63% |

The relabelled fixed-stock twin matches Bitcoin in all 6,400 main comparisons. This verifies equal treatment under a label change. Neither the Canadian fit nor the survey establishes how people would behave in a Bitcoin economy.

### 4. Household saving and five investment categories

[Renewing term deposits](savings.md) keeps restricted balances in the model. Under uniform shocks, the average of the training histories' median term shares is 34.3%, against 56.6% in the Canadian data. Total deposits cover 0.76 quarters of purchases against 2.44. Reclassifying household money cannot supply the missing deposits. In the development period, the average median term share is 22.6% with renewal and zero under the earlier rule.

The [five category responses](assets.md) alter expansion intentions and divide each delivered lot exactly once. There is still a common physical stock and price. Simulated business structures and equipment rise 2.61% per worker while Canada's fall 23.25%. This composition discrepancy remains unresolved.

## Evidence and next decisions

All 604 candidates missed four historical tolerances in both batches. All 19,200 matched histories completed. The full model gives 128 distinct development GDP paths per arm and shock law. Each earlier continuity selection has zero shock amplitudes and produces only one distinct path. G01 remains open. This study supports no ranking of monetary standards.

The next priorities are to measure **working capital against a consistent sales and payroll population** and to test **supplier replacement with capacity, delays and switching costs**. Then measure how much inventory and unused capacity duplicate the same price signal, and test the household balance sheet and asset-specific capital stocks against their own data. Keep the next search separate from these retrospective comparisons.

[Calibration](calibration.json) · [20-scenario replay](report.json) · [Separate supplier check](routing.json) · [Study plan](../../../docs/exec-plans/completed/canada-formation.md)
