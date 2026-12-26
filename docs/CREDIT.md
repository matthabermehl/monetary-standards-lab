# Who funds the next loan?

This chapter specifies a proposed experiment. Its central question is whether a household or firm can obtain useful financing through a downturn while somebody willingly bears the risk. A lender that rejects every application can report perfect repayment on an empty book. A lender that offers free insurance might disappear before the next cohort arrives.

Run the same contracts under inflation targeting, a fixed-stock monetary control and a Bitcoin standard. Vary custody, credit creation, settlement costs and backstops independently wherever feasible. First give the fixed-stock control and Bitcoin identical rules. Relabelling the unit must leave every real outcome unchanged. Introduce only documented differences in later runs. Nominal incomes, relative prices, credit demand and realized deflation are outputs of the coupled experiment.

## Reproduce a single loan

Start with a quarterly, closed cohort of pre-funded loans. Fix income paths, protected spending, liquid resources and rates. Disable new lending, collateral, bank failures, strategic behaviour and feedback to wages. This isolates contract mechanics. All numerical examples below are synthetic test inputs.

For original principal $L$, effective annual coupon $i$, maturity $N$ quarters and positive baseline quarterly earnings $Y_0$, calculate

$$
r=(1+i)^{1/4}-1,\qquad A=\frac{Lr}{1-(1+r)^{-N}}.
$$

Use $L/N$ at zero and stable logarithm and exponential functions near zero. Require $L>0$, $i>-1$ and positive integer $N$. In the interest-bearing designs, opening balance $B$ already includes past-due amounts. Keep arrears $R$ as a memo field. Let $Y$ be verified nonnegative current earnings and $F$ liquid funds above protected spending, floored at zero.

| Design | New required instalment $J$ | Catch-up rule |
|---|---|---|
| Level | $A$ | Pay outstanding balance at original maturity |
| Income cap | $\min(A,cY)$ | Total payment including arrears capped at $cY$ |
| Income share | $AY/Y_0$ | Collect more when earnings recover, stop at payoff |

1. Compute $D=(1+r)B$ and $O=\min(D,J+(1+r)R)$. For the level contract at original maturity, set $O=D$.
2. Collect $P=\min(F,O)$, additionally bounded by $cY$ for the cap. Set $B'=D-P$, $R'=O-P$. Record forgone scheduled service separately. A permitted reduction leaves more principal outstanding without creating new arrears. Never add arrears to the balance a second time.
3. Close a fully paid claim. In the pilot convention, charge off any remaining balance when $R'\ge 3A$ or the contract expires. The flexible designs accept their normal final required payment, then expire. Distinguish these residual write-offs from missed-payment defaults.

At closure require opening balance plus accrued interest to equal collected cash plus ending balance, explicit relief, realized losses and rounding. Before recovery, move a defaulted claim to a workout account at gross value with a separate allowance. Report gains or losses against that allowance only once.

The exploratory pilot used 40 quarters, a 27% cap, flexible extensions up to 20 quarters and zero recovery. Its expansion comparison used uniform transfers. These are modelling assumptions. In particular, an expanding base with automatic transfers is a separate control from inflation targeting. Preserve the original conventions only as a regression case.

### Deterministic acceptance fixture

At quarter zero a saver advances 1,000 to purchase equipment from a seller. Use hundredths as settlement ticks, a zero coupon, $N=40$, $c=25\%$ and $Y_0=100$. A funded payroll account pays 100 each quarter except 55 in quarters 9–16 and 145 in quarters 17–24. Protect 40 and spend all residual income with the seller each period. No cash carries forward for the borrower. Keep the payroll and seller accounts in the journal.

| Contract | Final quarter | Total collected | Written off |
|---|---:|---:|---:|
| Level | 16 | 320 | 680 |
| Cap, expires at 40 | 40 | 910 | 90 |
| Cap, expires at 60 | 44 | 1,000 | 0 |
| Share, expires at 40 | 40 | 1,000 | 0 |

The level loan accumulates eight shortfalls of 10. Its threshold is 75. Both flexible loans collect 13.75 in the eight low quarters. The share collects 36.25 in each rebound quarter. Repeat with the rebound removed, with income permanently lower and with the threshold raised to four instalments. In that last case, with the original rebound restored, the level loan survives and repays by quarter 40. A one-parameter change can erase an apparent advantage.

For a constant quarterly payment ceiling $M$, the largest balance amortizable within $T$ quarters is $M[1-(1+r)^{-T}]/r$, or $MT$ at zero. With 1,000 outstanding at 1% quarterly and $M=9$, a full payment leaves 1,001. Flag negative amortization and test smaller advances, equity or a funded concession.

## Open the market

Every quarter use immutable application, offer, loan, asset, borrower, creditor, funding-owner and journal IDs. Retain the origination vintage, geography, currency, priority and ownership history. Use integer settlement ticks with a carried fractional remainder and a disclosed final rounding entry. Run a high-precision reference against any optimized implementation.

1. **Open and service.** Freeze published indices and information sets. Credit cleared income, meet withdrawal requests, reserve protected expenditure and service existing claims in priority order, pro rata within rank. Resolve or freeze distressed accounts before underwriting. New same-period proceeds cannot cure arrears. A separate refinance transaction must retire the old claim atomically.
2. **Apply.** The [real economy](REAL-ECONOMY.md) supplies mutually exclusive options for each need, including repair, new or used purchase, rent, waiting, firm investment and housing. Pass invoice, liquid contribution, purpose, asset ID, structure and land values where applicable, verified income history, other obligations and forecast cash flows. Compute the requested advance as invoice less contribution. Preserve self-finance and doing nothing.
3. **Quote and accept.** Return either a reason-coded denial or dated payment rules, fees, contingencies, pledge, reset, default, prepayment and maturity terms. Compare expected discounted household utility including service, consumption, default consequences and lost liquidity. Firms compare expected discounted owner proceeds after costs and limited liability. Use [the common timing and legal priority](INSTITUTIONS.md). Use the same preferences and forecast information across money regimes. Choose the highest feasible value, preferring no new liability on ties. Re-evaluate with the next feasible offer after rationing.
4. **Fund and close.** Reserve cash, capital and unique liens before commitment. Settle the chosen invoice and transfer title together. Release rejected reservations. Start service next quarter. Mark remaining assets, distribute actual collections, reconcile and publish the next information set. Record unfunded orders so lost service and production can feed back into demand.

## Make lenders compete

Segment applications by observable purpose, geography, leverage, payment burden and verified income volatility. Freeze cut points on training data. Borrowers know their private earnings risk and project quality. Lenders infer population mixtures from past observable outcomes, respecting censoring. Give them a separate training ensemble for conditional scenarios. Never pass realized test shocks, future prices or individual hidden types into offers.

For each candidate offer simulate the financing institution with and without the incremental loan to a common valuation date, with identical scenario draws. Use quarter 60 for the focal cohort. Apply the [terminal rule](INFERENCE.md) to open claims and check a longer run-off with recovery bounds. Use a continuation policy learned on training draws for any future quotes inside the valuation. Never call the price solver recursively. Recheck selected offers on separate validation draws and report selection optimism. For the H1 benchmark compare with fee-adjusted base custody. Also require subscriptions to beat available alternatives for each investor. Record failure of that stronger check. General pricing runs use the best accessible liquid asset. Convert distributions and residual wealth to the investor’s consumption basket. Define

$$
V=\sum_s p_s\sum_{t=0}^{H}m_{s,t}\left(C^{\rm lend}_{s,t}-C^{\rm outside}_{s,t}\right).
$$

Here $C$ includes investor contributions as negative flows, actual payouts and terminal liquidation equity exactly once. Count funding costs, verification, servicing, delayed recovery and insolvency through the underlying journal. Begin with unit weights $m=1$ and then use saver marginal-utility weights $m_{s,t}=\beta^t(C^{\rm ref}_{s,t}/C^{\rm ref}_0)^{-\gamma}$ from a positive reference consumption path. Publish both. Holding zero-yield nominal cash already captures its purchasing-power change. Adding deflation again as a separate hurdle would double count it.

Use the following discrete competitive pricing approximation.

1. Start with **one design at a time**. Evaluate the full posted-price grid per lender and segment. Initial diagnostic grid for effective annual coupons runs from −2% to 30% in 25 basis-point steps. Reject invalid schedules. Expand boundaries and halve spacing in robustness runs. For contingent contracts search the fee, share or purchase discount instead. Report boundary hits.
2. At every price recompute take-up, behaviour, composition and portfolio value conditional on accepting. Include the induced change in funding costs and capital needs. Test all intervals because returns can fall as rates rise. This is the selection problem in [Stiglitz and Weiss](https://pages.ucsd.edu/~aronatas/project/academic/Stiglitz%20credit.pdf).
3. Post the lowest feasible price with nonnegative $V$ and sufficient investor participation. For competing menus, hold rival quotes fixed, evaluate unilateral alternatives and update lenders in stable rotating order. Recompute borrower choices and funding. Stop when no quote changes and allocations repeat. Recheck each winning quote against the final accepted pool. Try low and high initial quotes. Record cycles, multiple solutions and failure to converge after 100 sweeps separately. Claim only a fixed point of these rules.
4. Clear indivisible loans by precommitted lottery within equal-risk cells, subject to funding and exposure limits. Compare regional exposure ceilings of 100% and 50% of committed lending capacity. Reprice the marginal block after capacity changes. Separate no applicants, rejected underwriting, willing borrowers without a viable price, exhausted capacity and numerical failure. A market with no viable loan supply is an admissible outcome.

**Price test.** A one-year advance of 100 returns principal plus interest with probability 0.9 and zero otherwise. Pay 1 in servicing cost at maturity even on default. With unchanged prices, unit weights and a cash alternative of 100, break-even is $101/90-1\approx12.22\%$. A 12% maximum leaves no viable quote. A quarter-point grid extending higher first clears at 12.25%, assuming unchanged demand and sufficient funds.

## Test who absorbs risk

| Institution | Funding and constraint | Failure treatment |
|---|---|---|
| Segregated custody | Customer base balances remain fully available. Charge a disclosed custody fee. No lending from custody balances. | Return titled assets separately. A service outage can delay access. |
| Term pool | Investors commit existing money through maturity plus workout. Advance at most settled subscriptions less reserved costs. Allocate units by contribution. | Investors receive actual net collections pro rata. No promise of par redemption. |
| Deposit bank | A new loan creates a matching deposit. Transfers across banks settle in base reserves. Require minimum post-trade equity to risk-weighted assets and liquid reserves to runnable deposits. | Mark losses against equity, then subordinated funding, then uninsured deposits pro rata. Record unresolved claims. |

For a first bank test use unit loan risk weights, a 10% capital floor and 20% reserve floor as experimental settings. A bank starting with reserves 30, loans 80, deposits 100 and equity 10 may book 10 of loans and deposits. If that deposit transfers to another bank, closing reserves are 20, loans 90, deposits 100 and equity 10. The receiving bank adds reserves and deposits of 10. A subsequent fully external advance of 1 violates the reserve floor absent funding. Same-bank principal repayment extinguishes matching loan and deposit balances. Interest is income. A charge-off destroys creditor value without deleting an unrelated deposit. Check against the [Bank of England’s balance-sheet explanation](https://www.bankofengland.co.uk/quarterly-bulletin/2014/q1/money-creation-in-the-modern-economy).

Let savers compare liquid custody, deposits and term units under withdrawal needs, fees, default and lost access. Start with 5% portfolio-weight increments summing to one. Maximize expected discounted consumption utility, keeping the household transaction reserve liquid. Clear subscriptions and deposit offers jointly with loan quotes. Include the cost of attracting bank equity. Start with zero promised deposit interest. Then let banks choose the cheapest funding mix meeting settlement and capital tests on a 25 basis-point deposit grid from 0% to 10% annually. Include a zero-volume choice. Neither pool units nor reserve backing count again as spendable household money.

### Runs, collateral and resolution

Use separate withdrawal waves within a quarter. First request 10%, 30% or 60% of runnable balances, locally or globally. Then replace forced waves with depositor decisions comparing immediate withdrawal net of switching costs against expected payout given lagged disclosed losses, observed queues and a common noisy signal. Update beliefs between waves. Vary signal precision, sequential random service versus pro rata settlement, and geographic correlation. [Diamond and Dybvig](https://doi.org/10.1086/261155) motivate this liquidity experiment.

Meet withdrawals from reserves, committed funded lines and executed asset sales to cash-constrained buyers in that order. Revalue remaining identical assets at cleared prices in a mark-to-market sensitivity. Freeze unpaid claims and stop originations when liquidity fails. Distinguish positive liquidation equity with missed payments from insolvency. Compare no rescue, a finite premium-funded insurer and regime-permitted emergency lending with priced collateral. Show funding sources, insurer subrogation, exhausted limits and losses to taxpayers or money holders. Never issue extra fixed-stock units.

**Run test.** Request 30 from the bank holding 20 in reserves. Without buyers or lines, 10 remains unpaid despite 10 in book equity. In a separate run, a buyer pays 10 for loans carried at 12. Withdrawals clear, book equity falls to 8 and 78 of loans remain. The 70 of remaining deposits require 14 in reserves. Suspend new lending until both reserve and capital floors hold.

In the mature loan model, age unpaid required amounts oldest first. Track delinquency, cure, legal default, contractual expiry, restructuring and accounting write-off separately. Start with two consecutive quarters of unpaid obligations triggering workout, test one and four, and separately vary the expiry rule. Freeze interest in workout. After a configurable delay, sell collateral to the highest funded bid supplied by the goods or housing market. If unsold, retain title in the estate and retry next quarter. Record displaced housing or equipment service. Deduct documented resolution costs, pay secured claims in lien order, then unsecured creditors pro rata from remaining estate funds, then owners. In a nonrecourse arm, release the collateral surplus to the borrower and discharge the deficiency. In a recourse arm, permit capped collections from future unprotected earnings for an explicit term. Report open estates at horizon separately.

**Recovery test.** A sole secured claim of 100, funded sale of 80 and costs of 5 yield recovery of 75 and a nonrecourse loss of 25. A bank with 10 equity and 6 subordinated debt loses both buffers and imposes 9 on uninsured depositors absent insurance. A pool passes the 25 to investors. Verify that neither treatment creates settlement money.

## Alternative financing experiments

- **Reset and index controls.** Separate the amortization horizon from the rate commitment. Test 100-quarter amortization with repricing every 20 quarters against a locked coupon. Use the prevailing origination quote for that risk segment at reset, with a precommitted fallback to the prior coupon if supply vanishes. Recalculate the annuity on the remaining balance and term. Separately, keep a loan ledger in consumption baskets, converting each payment with the last released local price index. Compare both with nominal loans at equal initial lender value by replacing the zero hurdle with the benchmark lender surplus per unit advanced.
- **Regional relief.** Multiply the instalment by the ratio of lagged regional payroll per working-age resident to its mean over the preceding four published quarters, clipped to [0.7, 1]. Begin after five observations, freeze the denominator on first activation and resume rolling after eight quarters. Compare deferral, principal forgiveness equal to permitted relief and insurer payment of the difference funded by advance premiums. Limit credits to remaining debt. Measure mismatches between individual need and index relief. Cross local versus national triggers with local versus diversified ownership and synchronized shocks. [Greenwald, Landvoigt and Van Nieuwerburgh](https://business.columbia.edu/faculty/research/financial-fragility-sams) obtained different fragility outcomes for local and aggregate house-price indexation. Replicate their [published model](https://github.com/timlandvoigt/FinancialFragilityWithSAM) separately before generalizing to payroll.
- **Performance-linked equipment finance.** Trial a payment of half the conventional instalment plus 10% of positive verified operating earnings, capped at the remaining agreed total. Track that total separately from amortizing debt. First set the total to 115% of principal and expire after twice the conventional term, with residual loss to investors. Reprice the cap thereafter. A [Kenyan bicycle-finance experiment](https://ora.ox.ac.uk/objects/uuid%3Afcd2343f-a0bc-435c-bd9d-13084f88725f/files/szg64tn41n) motivates this design. Re-estimate participation for repair shops and manufacturers.
- **Reporting and effort.** Compare payroll verification, self-reporting and external indices. Allow hiding 0%, 10% or 25% of eligible income. Choose the highest expected borrower value after concealment cost, audit probability, correction and collectible penalties. Hidden income stays in the goods and tax ledgers. Cross audit rates with costly effort choices that affect actual earnings. Compare private versus observable risk types and strategic surrender versus inability to pay.
- **Startups.** Compare founder savings, amortizing credit and risk-bearing equity for identical proposals. Offer outside investors stakes from 5% to 95% in five-point increments. Accept the smallest stake covering the investor hurdle if founder value exceeds the best alternative. A new investment $K$ at pre-money valuation $V_0$ buys $K/(V_0+K)$. Dilute existing owners proportionally. Test staged funding with a second tranche conditional on an audited product milestone and fresh investor participation. If unfunded, allow downsizing or closure. Pay creditors first at exit, then equity pro rata. Separately test a nonparticipating preference paying the greater of invested capital or converted share, capped by residual proceeds. [Kaplan and Strömberg](https://www.nber.org/papers/w7660) document distinct cash-flow and control rights. For 20 invested at a pre-money value of 80, test an exit with residual proceeds of 50. Common equity pays 10 and the preference pays 20. Track failed attempts and foregone innovations alongside successful exits.

## Calibration and release checks

Fit Canadian opening income, liquid assets and debts jointly using the weighted [Survey of Financial Security](https://www150.statcan.gc.ca/n1/en/catalogue/13M0006X). Match origination leverage and debt service using [Bank of Canada definitions](https://www.bankofcanada.ca/rates/indicators/financial-stability-indicators/notes-on-the-financial-stability-indicators/). Hold out later [CMHC delinquency series](https://www.cmhc-schl.gc.ca/professionals/housing-markets-data-and-research/housing-data/data-tables/mortgage-and-debt/mortgage-delinquency-rate-canada-provinces-cmas). Match coverage and days past due explicitly. Three unpaid quarterly instalments and 90 days past due are different measures. Use [Ganong and Noel’s US modification evidence](https://doi.org/10.1257/aer.20181243) as an external test of immediate payment relief versus equal-value later relief.

Pair shocks by actor and date. Compare common coupons, equal lender value and endogenous offers. Independently switch extension rights, recovery, fees, income verification, funding, geographic diversification and nominal versus index-adjusted earnings normalization. Report approvals per eligible need, consumption shortfalls, completed repairs, material use, time to payoff, balance-weighted losses, default counts, investor returns versus custody, bank failures and regional transfers. Show vintage distributions and uncertainty across independent worlds. Keep failures to clear and unobserved future recoveries visible. A design advances only with reconciled counterparty ledgers and disclosed trade-offs for borrowers, savers and excluded applicants.
