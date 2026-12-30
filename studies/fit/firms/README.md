# Can supplier failures explain Canada’s investment downturn?

**The new fiat model still misses the contraction.** Real non-residential investment per worker fell 18.58% in Canada from 2014 to 2016. With separately financed firms the simulated change was **+2.98%** under uniform shocks and **+2.93%** with occasional downturns. Every one of the 128 primary fiat histories under each shock law grew over those two years.

The model now transmits the loss of a customer through a supplier's payroll, debt and bank. The [stress test](#how-one-lost-order-can-reach-another-borrower) demonstrates the mechanism. **No business failed in the primary replay.** A rule that can produce a credit contraction under stress does not explain the Canadian episode on its own.

## Where the model misses

| Real investment change from 2014 to 2016 | Canada | Prior fiat | New fiat | New fiat, downturns |
|---|---:|---:|---:|---:|
| Extraction | −49.10% | −20.66% | −30.33% | −30.54% |
| Construction | −20.26% | +5.27% | +8.27% | +8.18% |
| Manufacturing | −17.02% | +8.14% | +12.61% | +12.60% |
| Transportation and warehousing | −6.15% | +22.30% | +16.43% | +16.31% |
| Remaining industries | −6.89% | +10.14% | +11.17% | +11.19% |
| **National investment per worker** | **−18.58%** | **+3.54%** | **+2.98%** | **+2.93%** |

Industry rows show annual totals by buyer. The national row adjusts for employment. The first two simulated columns use uniform shocks. The prior column reruns the [consolidated industry model](../network/README.md) with its previous calibration on the new worlds. This accounts for the small difference from the earlier published results. For new uniform fiat, the simulated 5th to 95th percentile range was +2.55% to +3.40%. The two annual averages were +0.54% in 2015 and +2.43% in 2016, against −9.65% and −9.88% in Canada.

The comparison changes when we hold the four macro parameters constant. The prior model at the **new** settings gives +1.04% under either law. Moving to separate firms at those settings adds 1.94 percentage points under uniform shocks and 1.88 points with downturns. Relative to the previous calibration the differences are −0.56 and −0.38 points. The small improvement between releases therefore cannot be credited to the extra mechanisms.

## Growth, inflation and calibration

| Average over 2015 Q1–2019 Q3 | Consumption | GDP | Gap | Inflation | GDP error | Inflation error |
|---|---:|---:|---:|---:|---:|---:|
| Canada | 0.540 | 0.422 | 0.118 | 1.652 | — | — |
| Prior fiat, uniform | 1.151 | 1.111 | 0.039 | 1.680 | 0.993 | 0.339 |
| New fiat, uniform | 1.281 | 1.244 | 0.037 | 0.984 | 1.116 | 0.782 |
| New fiat, downturns | 1.284 | 1.245 | 0.039 | 0.984 | 1.116 | 0.782 |

Consumption and GDP are quarterly real percentage changes, without annualization. Their difference is in percentage points. Inflation is the four-quarter CPI percentage change. Errors are the root mean square deviations of the mean simulated path at the 19 actual dates, in points. Figures are rounded independently. Growth remains too fast, the gap too narrow and inflation too low. Both dated errors increased relative to the earlier uniform fit.

**None of 559 candidate records passed** the [calibration criteria](fit.md). The searches completed 37,312 fiat histories including profile and diagnostic runs. Both selected settings use quarterly drift 0.0045 and zero additional technology and cost volatility. Demand volatility is 0.00075 under uniform shocks and 0.001125 with downturns. Solutions on lower bounds warrant caution. Measured productivity and hours still vary.

Fresh training histories passed five of eight checks under each law. The uniform setting gives quarterly consumption growth dispersion of 0.753 points against 0.463, GDP growth dispersion of 1.114 against 0.639 and average inflation of 1.698% against 1.940%. The downturn setting misses the same three targets. The model is an exploratory diagnostic. Historical validation and monetary ranking remain open.

## From an investment plan to a bank loss

The [quarterly model](model.py) has one representative business in each of five industries. Each owns inventory, capital, deposits and loan obligations. Opening investment shares determine installed capital and demand for final goods. Opening sales including investment orders allocate production capacity, inventory, loans and cash. Every plant uses the same wage and price process. A plant's productive capacity scales with effective hours to the power 0.75 and its own capital to the power 0.25, normalized to its opening sales. Managers forecast from prior sales, capacity and stocks. Operating capacity is measured before debt service, so an unexpected exit removes today's output and next quarter's capacity.

1. [Service debt](bank.md) before extending fresh credit. A missed installment closes that firm permanently. The bank collects its available cash and writes down unpaid principal. Surviving applicants face both asset limits and common bank capacity. Capital erosion can also raise the next spread.
2. [Screen proposals](projects.md) by expected return and financing hurdle. Replacement and expansion have separate queues. Insolvency or sufficiently adverse returns cancel intentions. Others can expire or be deferred. The lagged oil response applies only to extraction. The previous sales and lien limits still apply to authorized projects.
3. Pay wages from each producer's own cash. [Settle supplier invoices](market.md) using paid output and available stocks. Each external delivery transfers a matching payment. Own production uses goods without an invoice. Households and government pay the sellers of final goods. Reconcile every firm and the consolidated economy in whole lots and integer currency ticks.
4. A lost order reduces supplier receipts. Its effect on unsold stock and realized sales feeds back into output, payroll and later plans. A supplier with inadequate cash may miss the next loan payment. Its unsold inventory stays in the estate and its capital depreciates without generating collateral recoveries.

The [Canadian asset mix](../network/suppliers.md) determines proxy trading relationships. Individual firms, invoices, failure rates and project returns were not observed. Large representative firms cannot capture substitution among many suppliers in the same industry.

## Which constraints actually bound?

During 2015–16 under uniform fiat shocks, firms proposed 2,980,549 lots on average and installed 2,972,061. The backlog shrank by 1,137 lots, 1,066 expired and project limits removed 8,560, all in extraction. These are rounded means. No return-based cancellation, cash shortfall on approved orders or physical delivery shortage occurred. The 90-quarter primary fiat replay had about 158,940 expiries on average and zero permanent return cancellations. Across the full set of firm scenarios only the single-return variant triggered return-based cancellations, all outside 2015–16.

Every primary fiat history experienced a working-capital collateral constraint in the episode. None encountered the bank-wide capacity ceiling. The average uniform fiat spread reached 4.91% over the episode as lending grew relative to equity. The model had no realized loan losses. A wider spread here cannot be attributed to bad debts.

| Project rules at fixed settings | Fiat, uniform | Fiat, downturns |
|---|---:|---:|
| Primary, separate queues and permanent exits | +2.98% | +2.93% |
| Pool replacement and expansion at the lower return | +0.73% | +0.70% |
| Let surviving firms wait indefinitely from opening | +0.03% | −0.13% |
| Suspend cancellation and expiry only in 2015–16 | +3.04% | +2.99% |

These are 2014–16 investment changes per worker. Removing permanent exits from the start changes the history leading into 2014, including the comparison base. Suspending exits only in the episode changes growth by about **+0.06 points** under either law. Overdue intentions can expire at the start of 2017. This last control and the one-year expectations control below were added after inspecting the first replay. All earlier results are preserved.

## How one lost order can reach another borrower

The [synthetic example](stress.py) concentrates a construction supplier's orders in a single large extraction customer. The supplier has little working cash and substantial debt relative to pledgeable assets. An assumed earlier distribution has reduced bank equity. Within each monetary regime the only change across the two starting states is a sharp fall in the customer's outlook.

Under fiat, the customer cancels 145,000 lots. The construction supplier loses 146.16 billion ticks of sales after paying the same first-quarter wages. Its remaining 0.80 billion cannot cover the next 4.44 billion interest bill. Payroll stops. The bank writes off 289.99 billion in principal, retains some interest and closes with 92.12 billion of equity against 355 billion in the control. Another solvent business receives 6.53 billion less than its collateral-eligible request. The spread rises to 6.20% against 3.29% in the control.

The same transmission occurs in both fixed-base arms. **Deferral alone** gives identical aggregate paths over these three quarters. Lost near-term cash explains the default in this example. The distinction between permanent cancellation and postponement has no additional effect over that short window. The stress was constructed to test the mechanism. These amounts are simulated ticks with no Canadian dollar interpretation.

## Why the Bitcoin result depends on expectations

Fiat, Bitcoin and a second fixed-stock label use the same code, shocks, wages, corporate accounts, repayment rules, project queues and failure treatment. Fiat has the policy rate rule and issuer advances. Both fixed-stock labels use the same reserve constraint and scarcity-sensitive rate. Every pair of fixed-stock histories matched exactly. Only fiat was fitted. Prices and household spending feed realized conditions back into later plans in all three arms.

| Bitcoin expectation anchor | Investment per worker, uniform | With downturns |
|---|---:|---:|
| −2% throughout | −0.17% | −0.45% |
| −2% for four transitions, then +2% | −24.50% | −22.50% |
| +2% throughout, matching fiat | −22.60% | −23.30% |

The anchor enters each quarter alongside realized inflation and the ratio of loans to reserves. The one-year case switches in 1998 Q2 and preserves the earlier history. No case imposes actual inflation. Under the persistent negative anchor the uniform Bitcoin model averaged −2.79% annual inflation over the 19 development observations. Fiat results are unchanged across the three runs.

A large change in the simulated Bitcoin path follows from a change in how long expectations persist. Canada provides an observed fiat history only. Matching one Canadian investment decline with an alternative monetary system cannot validate it. Empirical evidence on expectations, actual cancelled projects, firm liquidity and customer concentration would help distinguish the competing histories.

[Reproduce the study and inspect sources](fit.md) · [Calibration](calibration.json) · [Report](report.json) · [Internal reviews](../../../docs/REVIEWS.md)
