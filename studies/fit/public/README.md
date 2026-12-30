# Canada’s public economy and the investment decline

**The new fiat model fails historical validation.** Its average consumption and GDP growth move closer to Canada in 2015–19. The growth gap changes sign, annual inflation is worse quarter by quarter and the model stops delivering public capital. A plausible total investment decline conceals errors in each major component.

[Estimates and paired controls](report.json) · [Calibration and rejected settings](calibration.json) · [Reproduction](reproduction.md) · [Last matched monetary study](../housing/README.md)

## What a province decides

A provincial hospital belongs to a public portfolio. An increase in population raises requested capacity. The project joins a 12-quarter preparation queue. On its due date it needs a budget and a supplier. Delayed work carries forward. It never faces an oil-price return hurdle or a test of equipment collateral. A petroleum producer instead weighs expected sales, commercial returns, oil exposure and collateral. Housing developers use vacancy, rents, prices and mortgage costs. Borrowers still compete for resources.

This distinction concerns the decision and funding rules. The simulation groups health with other provincial services and uses consolidated federal financing, including grants for provincial delivery. It has no separate provincial yield curves, patient queues or estimates of hospital output per bed. More infrastructure raises the modeled capital stock. Current service volumes depend on funded hours and depreciation, with constant labour quality.

The [public staffing and budgets](services.md) cover federal, provincial, education and local employers. Government pays wages, employer benefits and procurement, and transfers income through simplified employment insurance, old-age and child programs. [Private investment](projects.md) continues through the firm and bank accounts. A supplier can receive public orders even when its own expansion is unattractive.

## Backtest

The comparison uses the same 128 shock histories for each specification within a law. The previous fiat model is rerun using its own saved settings. Consumption and GDP are mean quarterly real growth rates. Inflation is mean four-quarter growth in the consumption deflator against all-items CPI. The 19 dates run from 2015 Q1 to 2019 Q3. Growth rates use first-release Canadian observations. Productivity, wages, investment and fiscal series are revised references.

| Measure | Canada | Previous fiat, uniform | Public model, uniform | Public model, downturn |
|---|---:|---:|---:|---:|
| Household consumption | 0.540% | 1.097% | 0.487% | 0.486% |
| GDP | 0.422% | 0.988% | 0.564% | 0.563% |
| Consumption growth less GDP growth | +0.118 pp | +0.109 pp | −0.077 pp | −0.077 pp |
| Inflation | 1.652% | 1.377% | 1.462% | 1.468% |
| Business output per hour, annual growth | 0.201% | — | 1.117% | 1.109% |
| Real pay per hour, annual growth | 0.685% | — | 0.558% | 0.545% |

The two labour measures use new definitions here. The previous model is shown only for comparable outcomes. Across uniform draws, root mean squared errors of the average quarterly path fall from 0.696 to 0.590 percentage points for consumption, 0.932 to 0.724 for GDP and 0.695 to 0.677 for their difference. The inflation error rises from 0.532 to 1.053 points. A closer average inflation rate can coexist with much worse timing.

### The investment mix matters

Every series divides the year's actual installations by average employment **in the same four quarters**. Decisions still use lagged labour inputs. The former timing convention moves Canada's decline from −10.84% to −10.75% and the new uniform simulation from −10.17% to −10.08%. This accounts for very little of the old discrepancy.

| Real investment per employed person, 2014 to 2016 | Canada | Previous fiat, uniform | Public model, uniform | Public model, downturn |
|---|---:|---:|---:|---:|
| All fixed investment | −10.84% | −5.07% | −10.17% | −10.26% |
| Residential | +6.47% | −8.85% | −8.21% | −8.56% |
| Business structures and equipment | −23.25% | −4.78% | −10.72% | −10.80% |
| Government | +0.01% | −1.56% | Undefined | Undefined |

No reference history has a positive 2014 public investment base. Treating a zero-to-zero path as zero growth would falsely suggest a match to Canada's nearly flat public spending per worker. The total can still be computed. Switching off the private oil response alone moves the uniform total from −10.17% to −0.06% and housing from −8.21% to +4.45%. The commercial shock spills into housing through common suppliers, incomes and financing.

## Why public projects stopped

In the uniform reference, new public plans average 3.23% of GDP at current quotes. Actual investment averages **zero**. Public wages, household transfers and operating purchases take precedence, and finite bond demand limits the remaining funds. Deferred projects reappear at later auctions. Summing those repeated funding requests would count some projects many times. Closing arrears average 1.295 million model lots. These lots have no direct Canadian dollar interpretation.

| Uniform scenario | Public investment / GDP, 2015 Q1–2019 Q3 | Quarters with zero public investment out of 19 | Total investment per worker, 2014–16 |
|---|---:|---:|---:|
| Canada | 3.83% | 0 | −10.84% |
| Reference | 0.00% | 19 | −10.17% |
| Share the remaining budget with scheduled projects | 1.28% | 0 | −11.83% |
| Raise the assumed collection rate on prior spending from 13% to 19% | 2.95% | 0 | −7.16% |
| Remove the activity response of both EI and payroll tax rates | 2.90% | 0 | −7.59% |
| Combine higher collections, shared project priority and a foreign cash buffer | 2.99% | 0 | −9.04% |
| Same combination without Bank of Canada purchases | 2.86% | 0 | −13.30% |
| Same combination without foreign bids | 2.99% | 0 | −9.87% |

The effective collection rates are assumptions about omitted tax bases. The shared-budget and foreign cash sensitivities were added after observing the reference shortfall. They retain the frozen parameters and do not qualify as new validation evidence. Budget priority alone can change the result even with unchanged tax rules. The combined scenario still misses the asset mix, with residential investment down 10.11% and business structures and equipment down 9.74%.

### Who buys the bonds?

[Five-year bonds](bonds.md) fund a consolidated issuer. Domestic and external investors spend existing Canadian-dollar deposits. The Bank of Canada takes a bounded primary allotment against new reserves. Principal, coupons, remittances and refinancing settle through the cash accounts. The previous Canadian simulation had bank advances. Its separate fiscal prototype did not supply buyers to the Canadian backtest. The current 1997–2019 experiment excludes post-2019 secondary-market purchase programs.

Under uniform shocks, the average distribution of new issues in the scored quarters is 85.05% domestic, 14.95% central bank and under 0.001% foreign. The trade account usually spends its Canadian dollars immediately. Reserving 10% of current import receipts for the following quarter raises the foreign share of gross issuance to 13.19%. With both budget changes added, the corresponding shares are 71.68%, 15.45% and 12.86%. These are simulated auction flows. Actual outstanding debt includes securities issued before the study, different securities and issuers. No opening historical debt is imputed here.

## Labour, trade and prices

For 2015–18 the [revised labour accounts](sources.md) put government at 19.23% of jobs and 18.14% of hours. The uniform model gives 22.14% and 21.64%. A job differs from a unique employed person. Model market hours adjust for actual production relative to capacity. The market proxy includes a small nonbusiness residual. Wages combine public and private pay, exclude supplementary benefits and use the [consumer deflator](volume.md). These [labour statistics](statistics.md) are approximations.

The uniform model puts government consumption at 19.43% of GDP against 20.79% on the revised Canadian measures. Its contribution to average quarterly real GDP growth is 0.074 points, including 0.040 from operating purchases, 0.043 from public labour and −0.009 from public depreciation. Transfers change purchasing power and do not enter production directly.

[Trade](trade.md) includes separate energy, other and international education orders, a moving CAD quote and paid imports. The foreign cash constraint nearly forces balanced trade. Exports and imports both average 36.18% of nominal GDP in the reference. Modeling every import through household budgets overstates direct household exposure to foreign prices. The deflator uses rental-equivalent shelter. The price signal influencing the next policy decision and inflation beliefs now uses that same consumer basket after the opening transition.

## Training failure and next steps

Neither of the two 48-setting searches has an admissible candidate. Both select the same diagnostic setting. Each passes three of eight checks on search, confirmation and fresh training histories. The passes are GDP growth volatility and both moments of the consumption–GDP growth gap. Uniform training growth averages 0.311% for consumption and 0.171% for GDP against 0.749% and 0.636% in Canada. The model also misses consumption volatility, mean inflation and inflation volatility. Holding quarterly efficiency drift at zero after 2013 reduces later uniform GDP growth from 0.564% to 0.139%. The fitted drift still matters.

The next tests should separate the tax and EI responses, estimate their bases independently, and check provincial capital appropriations and annual operating budgets against separate observed series. Test a longer-lived external portfolio and split imported consumption, equipment and intermediate inputs. Investigate inventory accumulation and the spillover from commercial credit to housing. Preserve the failed reference in each comparison.

G01 remains open. No evaluation sample was accessed. The [Bitcoin experiments remain at PR #17](../../../PLAN.md#bitcoin-experiments-at-pr-17). This study supports no comparison across monetary regimes.
