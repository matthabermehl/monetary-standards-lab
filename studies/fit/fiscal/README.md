# Why Canadian public investment stalled

**The revised fiat model pays for some construction again. It still fails Canadian validation.** It gets average consumption growth very close, yet GDP growth is too fast and the gap between them has the wrong sign. Its federal treasury retires all its bonds while regional projects wait for funding. Both shock distributions pass two of eight training checks. [PR #18](../public/README.md) passed three. Keep both failures.

[Reproduction and scope](reproduction.md) · [Annual accounts](accounts.json) · [Reference calibration](calibration.json) · [Paired results](report.json) · [Earlier stress calibration](stress-calibration.json) · [Stress results](stress-report.json)

## What stopped the projects in PR #18?

An earlier experiment switched off two automatic responses together. To tell them apart, rerun that model at its own settings, turning off each response separately. Benefits and tax collection continue in every case. The interventions remove only the response to slack in the business sector.

| PR #18 with the same uniform shocks | Public investment as a share of GDP | Quarters with no deliveries out of 19 |
|---|---:|---:|
| Original responses | 0.00% | 19 |
| Hold the EI multiplier at one | 1.90% | 0 |
| Hold the effective market payroll rate at 32% | 0.42% | 6.12 |
| Hold both constant | 2.90% | 0 |

In that model, low utilization raised EI payments and lowered payroll tax rates. Salaries, benefits and operating purchases came before construction. EI had the larger effect on the cash left over. The joint change added 0.58 percentage points beyond the sum of the two separate changes. The downturn experiment gives 0.60 points. These are interactions inside the model. They do not establish that actual Canadian EI displaced construction.

The revision uses a [lagged employment-per-person signal](programs.md). It explains only 7.7% of variation in the log EI share of GDP in training. EI still averages 1.60% of simulated GDP against 0.82% observed. The [independent payroll check](payroll.md) puts broad household income tax and social contributions at 31.48% of all-industry compensation. The denominator and revenue coverage differ from the model's private payroll. That ratio cannot validate the assumed response to business slack.

## What changed for a province?

A hospital and an oil project have different approval and funding rules. Now the hospital also has to fit within the regional treasury's cash and credit. The federal grant is a federal payment and a regional receipt. It disappears on consolidation. Each treasury must pay interest and retire or refinance maturing securities before it can spend on projects. The [issuer ledgers](issuers.md) begin with observed book stocks and assumed maturity ladders. Only federal auctions can receive central-bank bids.

| Share of nominal GDP | Canada | Revised model, uniform |
|---|---:|---:|
| Government consumption | 20.79% | 19.60% |
| Federal grants to provinces and territories | 3.88% | 4.02% |
| Federal fixed capital | 0.46% | 0.76% |
| Other general government fixed capital, by subtraction | 3.37% | 0.33% |
| Total public fixed capital | 3.83% | 1.09% |
| Federal bonds outstanding / annualized GDP | 26.61% | 0.00% |
| Provincial and territorial issuer bonds / annualized GDP | 33.67% | 43.71% |

The regional budget includes education and municipalities. Provincial and territorial fixed capital alone averaged 1.76% of GDP. The broader residual is the closer spending comparison. Historical federal fixed capital can be negative, including in 2014 Q2 and 2019 Q2. Simulated deliveries cannot. The [source definitions](sources.md) and [annual comparison](accounts.json) distinguish expenditures from appropriations and book value from contractual face.

In 2016, federal grants were 3.90% of Canadian GDP versus 4.08% simulated. Nonfederal fixed investment was 3.32% versus 0.39%. Under the earlier operating-first priority, regional capital disappears in all 19 scored quarters. Giving scheduled projects a share of remaining funds restores 0.33% of GDP on average. At the old 13% broad levy, even shared priority delivers only 0.014% regionally. The reference uses the prior 19% sensitivity. Neither rate has been estimated as a statutory tax.

New public plans average 3.82% of GDP. A queue of roughly 1.46 million model lots remains at the end, all regional. A deferred project can return to the auction repeatedly. Adding those requests would vastly overstate new spending. The model has ample federal revenue relative to its assigned responsibilities and too little regional funding. This also makes the 0% central-bank share in the comparison period a poor guide to the actual importance of the Bank of Canada.

## What the backtest gets right and wrong

Each column uses 128 matched histories per shock distribution. The window covers 2015 Q1 through 2019 Q3. Consumption and GDP are mean quarterly real growth rates. Inflation compares four-quarter growth of the simulated consumption deflator with Canadian CPI. Investment uses the change in annual real installations per employed person from 2014 to 2016.

| Measure | Canada | PR #18, uniform | Revised, uniform | Revised, downturn |
|---|---:|---:|---:|---:|
| Consumption | 0.540% | 0.486% | 0.539% | 0.539% |
| GDP | 0.422% | 0.562% | 0.686% | 0.687% |
| Consumption growth less GDP growth | +0.118 pp | −0.076 pp | −0.148 pp | −0.148 pp |
| Inflation | 1.652% | 1.460% | 0.955% | 0.953% |
| Annual business productivity growth | 0.201% | 1.123% | 1.083% | 1.085% |
| Annual real hourly wage growth | 0.685% | 0.558% | 0.644% | 0.647% |
| Total fixed investment per worker | −10.84% | −10.24% | −5.19% | −5.12% |
| Residential | +6.47% | −8.48% | −6.96% | −7.03% |
| Business structures and equipment | −23.25% | −10.75% | −5.84% | −5.71% |
| Government | +0.01% | Undefined | +20.03% | +20.49% |

All annual investment comparisons use employment from the same year. Using lagged employment would give Canada −10.75%. PR #18 has a zero public investment base. Its reported change remains undefined.

The uniform quarterly path errors for consumption and GDP improve from 0.590 and 0.726 percentage points to 0.554 and 0.694. Errors for the gap and inflation worsen from 0.677 and 1.055 to 0.920 and 1.233. The PR #18 comparison uses fresh shocks, so it differs slightly from the older report. With the revised fitted parameters but the PR #18 engine, consumption growth is already 0.545%. The closer average cannot be credited to splitting the budgets alone.

## Why housing still falls

| Uniform intervention | Residential per worker | Business structures and equipment per worker |
|---|---:|---:|
| Revised reference | −6.96% | −5.84% |
| Remove oil impulse and collateral from the commercial screen | −5.76% | +5.97% |
| Remove bank collateral haircut only | −6.86% | −5.82% |
| Remove both | −5.87% | +6.95% |
| Restore the pooled repair veto | −2.80% | −1.75% |
| Give residential work first claim on receipts | +2.52% | −5.28% |

The [commercial screen](projects.md) moves business investment substantially. The bank collateral change alone moves housing by about a tenth of a point. In the reference, residential requests fall from 250,492 to 222,168 lots and approvals from 242,888 to 220,704. Actual deliveries fall from 191,108 to 180,172. Across private firms, financing denials rise from 75,204 to 91,705 lots. Physical supplier shortfalls are zero in those two years. A common borrower prevents separate attribution of each denied lot to housing or equipment.

**Residential priority changes the base.** The model then delivers 170,199 lots in 2014 and 176,279 in 2016. Growth turns positive while the 2016 level stays below the reference. The priority applies from the beginning of the experiment and changes earlier stocks, maintenance and credit. It cannot establish that a priority rule introduced in 2015 would have helped.

## Foreign funding and inventories

The first [foreign cash rule](external.md) mistook a desired portfolio share for the share of each new trade payment to retain. It could retain 100% and stop exports. All eight training checks failed under both distributions. The documented amendment limits new saving to a fraction of the gap to a cash balance. After refitting each design, quarterly GDP volatility in uniform confirmation fell from 5.60 to 0.94 percentage points, against 0.64 in Canada.

Foreign investors take 45.16% of gross issuance in the revised uniform run, including principal exchanges. Their net purchases average only 0.50% of GDP. New bids depend on returns and expected currency changes. The reference assumes willingness to roll eligible principal separately. The refusal scenario removes both kinds of support while keeping the outstanding obligations. In all 256 histories without foreign bids or renewals, federal debt service clears in 2002 Q1 but the treasury then cannot pay its mandatory grant. The run stops. Suspending principal exchanges alone leaves fresh bids possible and all 256 histories complete. This vulnerability depends on the model’s opening debt, forced payment order and limits on domestic bids. It cannot establish that Canada would have faced the same shortfall.

Imports average 35.05% of GDP. The [end-use diagnostic](import_use.md) assigns 5.49% of GDP to consumption goods, 5.29% to capital goods, 15.07% to intermediate goods and 9.20% to the residual. These are proxies. The underlying trade engine still settles the full amount through household budgets. The reclassification changes no output, installed capital or cash. Separating actual buyers and input costs remains important for inflation.

Inventories finish at 3.10 times quarterly market production, up from 1.97 in the matched predecessor. Inventory change contributes 0.167 percentage points to average quarterly real GDP growth. A rising inventory can support measured output even when goods are not being sold to households.

## Decision

The only training checks passed are the mean consumption–GDP growth gap and mean inflation. Uniform fresh training growth is 0.007% for consumption and −0.116% for GDP, against 0.749% and 0.636%. Eliminating the selected 0.4% quarterly supplementary efficiency drift after 2013 reduces later uniform GDP growth from 0.686% to 0.477%, but consumption growth falls to 0.315%. No retrospective control replaces the fitted reference.

Investigate the disappearance of federal debt and the regional operating burden first. Compare income and sales tax assignments, local revenues, social insurance funds and opening maturities before estimating new borrowing rules. Trace the excess inventories by supplier and explicitly finance imported business inputs. The [frozen monetary experiments](../../../PLAN.md#bitcoin-experiments-at-pr-17) stay on hold. G01 remains open.
