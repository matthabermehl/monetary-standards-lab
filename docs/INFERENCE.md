# Validation and statistical inference

**Prospective design for H1.** Can a loan that caps payments when income falls reduce hardship while keeping credit available and lenders willing to participate? Four separate checks stand between an interesting mechanism and a defensible result. The program must implement the contract correctly, match relevant behaviour in historical data, support the chosen comparison and estimate it precisely. Passing one check supplies no evidence for the others. No test or registration is claimed here.

## 1. Verify both the simulator and the analysis

Build a small independent implementation from the equations in [Credit](CREDIT.md). Have a second implementer use rational arithmetic for zero-rate cases and high-precision decimal arithmetic otherwise. Share input files, definitions, rounding and shock tapes. Keep the repayment engine, journal and outcome reducers independent of the production code.

- Reproduce the four 1,000-unit loan cases, the 12.25% break-even grid quote, the unpaid withdrawal of 10 and the secured recovery of 75. Publish expected and observed rows, including each quarter's arrears, loss and cash balances. Agreement on terminal totals can conceal an early accounting error.
- Require identical settlement ticks, event order, classifications and counterparty sums. For unrounded real summaries require absolute error at most `1e-10 + 1e-9 × abs(reference)`. Compare the first divergent event. Test zero rates, rounding ties, empty books, early closure, joint shocks and a creditor failure. An unchanged policy with renamed money must reproduce the reference path exactly. Check worker-count and input-order invariance after sorting by immutable IDs.
- Feed both analysis implementations synthetic paired outcomes with known answers. Test exchanged arms, constant differences, missing IDs, a single extreme loss, coincident breaches and zero discordance. Check the binomial calculations by inverting tail sums independently. On small finite populations enumerate repeated samples to check coverage. Inject a duplicated payment and a future-dated signal and require the integrity tests to fail.

Reproduce the [upstream benchmark](UPSTREAM.md) separately. Halve price-grid spacing, double the internal pricing draws, lengthen initialization and increase the synthetic population individually on development worlds. Require each change in mean primary outcomes to fit within the precision budgets below. Investigate persistent changes or declare the conclusion specific to the numerical approximation.

## 2. Keep Canadian evaluation separate from fitting

Assign every observation a reference period, first release date, vintage, unit, coverage, transformation and allowed role. Deposit a dated split manifest before accessing evaluation scores. Identify previously inspected series as retrospective. A historical replay cannot erase prior knowledge of events.

| Canadian periods, where available | Permitted use |
|---|---|
| 1997–2014 | Estimate behaviour, scaling, weights, dependence, initial distributions and benchmark coefficients. |
| 2015–19 | Choose model forms, parameters among training fits, hyperparameters and numerical settings. Archive the full search. |
| 2020–21 | Separate pandemic stress replay after design freeze. Show actual interventions and forecast assumptions separately. |
| 2022–25 | One locked evaluation. Score every eligible origin, including poor forecasts. |

Use [rolling forecast origins](https://otexts.com/fpp3/tscv.html) with one- and four-quarter horizons. Freeze coefficients. Update states only with observations then released, identically for competing models. Forecasts may use published pandemic history once available. Future policy, final annual tables, revised seasonal factors, two-sided filters and full-sample imputation can reveal future outcomes. Keep revised-data replays separate. Exclude unavailable observations by the archived coverage rule for every model and publish the missing cells. An absent series cannot validate its mechanism.

Compare Canadian fiat predictions with last-observation and training-fitted AR(1) forecasts for quarterly inflation, real consumption growth, real GDP growth, unemployment and matched mortgage delinquency. For each target and horizon report count, bias, mean absolute error, 80% interval width and coverage, plus errors by origin. For a proposed credit validation gate, require mean absolute error no larger than the better baseline's for both delinquency and consumption growth at each horizon. Also withhold a microeconomic check on payment relief and subsequent hardship, matching population, horizon and outcome definitions. Freeze its target and numerical tolerance before opening the comparison. Without suitable evidence or after a failed gate, withdraw claims of empirical support for the mechanism. Sixteen quarters with overlapping horizons give little evidence about rare crises. Canadian fiat history cannot validate behaviour under global Bitcoin adoption.

## 3. Distinguish weak identification from structural disagreement

Classify parameters as observed, estimated or imposed. Match income transitions, debt-service distributions, liquid buffers, acceptance and arrears by vintage where observed. Reserve distinct series, cohorts or periods for independent tests. Minimize the sum of squared training discrepancies divided by squared prespecified tolerances, averaging within domains before giving domains equal weight. Document tolerances from measurement uncertainty, sampling design and economically relevant discrepancies. Report raw residuals and simulation error alongside the objective.

Use dispersed starts and repeat promising fits on fresh training draws. Recover known inputs from synthetic panels with realistic missingness. Profile the fit by fixing one parameter and refitting the rest. Inspect singular values of the scaled moment Jacobian at several step sizes. Flat profiles, nearly redundant moments or failed recovery motivate a range of admissible values. Retain all searched fits meeting every mandatory training tolerance on independent replay. If none qualify, report model failure. If rival fits reverse H1, report the range of effects and the additional measurement needed to distinguish them. A finite search provides a sensitivity envelope, without guaranteeing sharp identification bounds. See [agent-based calibration under uncertainty](https://www.jasss.org/25/2/1.html).

Screen continuous parameters on development runs using [Morris elementary effects](https://salib.readthedocs.io/en/stable/api/SALib.analyze.html), matched shocks and repeated trajectories. Report mean absolute effects and dispersion for each endpoint. Respect joint feasibility by moving dependent inputs together. Examine interactions near reversals with a finer grid and independent draws. Check screened-out inputs at extreme feasible combinations.

Separately change the equations governing expectations, selection, underwriting, workout, funding and policy. Refit each structure with equal resources. Include a 40-quarter cap without extension and a 60-quarter level loan to separate timing from the cap. Show every admissible structure, including opposite signs. Treat these alternatives, later cohorts, interaction tests, subgroups and H2–H6 as exploratory unless separately registered with their own error control.

## 4. Freeze one four-arm experiment

For each independent world run a Bitcoin standard and a fiat union, each with two separately priced contracts. **C** amortizes at a fixed rate over 40 quarters. **X** caps payments at 27% of verified earnings, with the same base term and up to 20 extra quarters. Fix the term pool's starting resources, cost schedules, underwriting information and investment mandate across arms. Charge each arm its actual verification and servicing costs. The focal pool originates once at quarter zero. Other intermediaries may continue lending. Use the [same primitive draws](COMPUTE.md) across arms, allowing employment, prices, take-up and default to diverge.

The primary comparison tests the **cap and extension together**. A win for the package cannot establish that the cap alone helps. Retain both equal-maturity checks as exploratory and report any reversal.

**Feasibility before inference.** At commitment, each required investor must prefer the offered terms to its best accessible alternative under the stated pricing assumptions. Use only information then available. If a tranche refuses, remove its funds and record any resulting rationing. Retain the world and every eligible need when nobody subscribes. An unfunded pool has zero funded approvals and still incurs binding costs. Never count a comparison financed by a forced subscription as feasible. A realized loss on a voluntary investment remains in the sample.

Freeze a nonempty eligible cohort with one need per household before quotes. Keep discouraged applicants, refusals, displacements and bankruptcies. Follow original people for quarters 1–60 even after loan closure. Define the following numbers within each world and monetary standard. Average worlds with equal weight. All thresholds are proposed design choices in fractions, so 0.0025 means 0.25 percentage points.

| Test | World statistic | Required one-sided bound on its expectation | Maximum distance from estimate to bound |
|---|---|---|---|
| Essential shortfall | S(C) − S(X) | Lower > 0.0025 | 0.00125 |
| Funded approval | A(X) − A(C) | Lower ≥ −0.01 | 0.005 |
| Investor value | Net real flows above custody for X, divided by eligible households and L* | Lower ≥ 0 | 0.0025 |
| Liquidity | I(X) − I(C) | Upper ≤ 0.005 | 0.0025 |

- **S** averages [normalized unmet needs](RESEARCH.md) over original people and quarters with equal weights, equivalent to discount factor one. Fix basket weights before treatment. **A** counts approved advances actually settled at origination divided by all eligible needs. Separately show offers and take-up.
- **V** consolidates the entire funding stack. Compare real investor cash flows net of costs and losses with custody of the same starting funds in the same price path. Use unit real weights as in [Credit](CREDIT.md). Eliminate internal transfers. At quarter 60 include liquidated residual net assets once. Assign zero proceeds to unsold claims, deduct outstanding binding costs and publish open estate counts, face amounts and sensitivity to later recoveries. Report C's value and the X–C difference separately. A pool making no offers still incurs its fixed costs. Check each tranche's willingness to subscribe and sensitivity to saver marginal utility. L* is a fixed positive training estimate of mean requested principal per eligible household in reference baskets.
- **I** equals one for any missed binding pool settlement from commitment through quarter 60, including a committed advance, servicing invoice or declared payout. A rollover supplies no cash. Investors have no par guarantee. A low return alone creates no breach. If both funds cover every possible obligation by construction, prove the invariant and label this constraint mechanically satisfied. Retain its error allocation unused. Make no claim about runnable banks. An observed zero count alone cannot establish that invariant.

### Two checks on investor value

In a one-period synthetic example with unit weights and constant prices, the pool and custody each start with a contribution of 100. The pool returns 105 and custody returns 100. The incremental cash flow is 5. With two eligible households and a training mean request of 50, the normalized statistic is 5 / (2 × 50) = 0.05. The input to normalization already includes the custody subtraction.

Now suppose a subscriber could obtain 110 elsewhere with identical timing and risk. The same offer falls short by 5 despite beating custody. Record the refusal before allocating credit. Positive total surplus across other investors cannot supply that subscriber's funds.

## 5. Determine how many worlds the study needs

Use **32 paired development worlds** for an initial check of computational cost, simulation error and feasibility. Keep them out of confirmation. One world contains all arms and the cash comparisons. No inferential sample size comes from counting households, quarters, loans or inner pricing simulations. For confirmation sample independent, identically distributed worlds from one frozen shock law and calibration. Keep stress oversamples outside that law. Train pricing rules on separate draws so lenders never see future test shocks.

Treat Bitcoin as the lead comparison and fiat as a separate parallel decision. Control family error at 5% across all eight one-sided bounds using [Bonferroni](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm), giving each δ = 0.00625. This permits dependence across arms. Each standard must clear all four thresholds and precision targets for its own H1 claim. A pass in just one standard does not establish a difference between standards.

**Means.** For each of the first three rows subtract the following radius from the sample mean, using sample variance with divisor n − 1 and natural logarithms.

$$
h=\sqrt{\frac{2s^2\log(2/\delta)}{n}}
 + \frac{7R\log(2/\delta)}{3(n-1)}.
$$

Apply [Maurer and Pontil, theorem 4](https://arxiv.org/pdf/0907.3740) to the reflected, rescaled variable. R is the full possible range width, equal to 2 for the first two differences. Derive finite bounds on V before sampling from allowed contracts, costs, recoveries and basket prices. If impossible, stop confirmation. Observed extremes or clipping losses cannot provide those bounds. Even with zero sample variance, the shortfall radius requires at least 21,537 worlds.

**Rare breaches.** Publish the paired 2×2 counts. Let a count X-only breaches and b count C-only breaches. The estimate is (a − b)/n. Use an [exact binomial](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm) upper limit for a out of n minus the lower limit for b out of n, each at tail probability δ/2. Each marginal count is binomial. The union bound makes their difference conservative despite dependence. At a = b = 0 the upper limit is `1 − 0.003125^(1/n)`, about 16.5% at 32 worlds. Separately display absolute risks, loss severity and recovery. Equal catastrophic risks can meet a relative margin.

**Sample size.** Examine powers of two starting at 32. For planning only, use twice the development standard deviations in h. Unless a liquidity invariant applies, add half a count to each of the four cells in the development table to avoid assuming unseen events are impossible. For each discordant cell with count k project `floor(n × (k + 0.5)/34)` events and compute the projected upper limit minus the projected point estimate. Select the first n meeting every precision target in both standards. Publish cost sensitivity to higher discordance.

For example, no discordance in development gives projected risk distances of 0.259 and 0.183 percentage points at 65,536 and 131,072 worlds respectively. Only the latter meets the 0.25-point precision target. This conservative planning heuristic gives no guarantee of achieved precision. Compare with precommitted time and storage ceilings using measured throughput. If unsupported, report infeasibility.

Register the feasible n, code, configurations, seed allocation and analysis in a timestamped public record before generating independent confirmation worlds. Keep decisions hidden until the full batch passes integrity checks. Analyze once. If achieved precision falls short, report inconclusive results without adding draws or relaxing margins. A bound crossing a threshold leaves the proposed benefit unproven. Repeating the analysis at zero, half and double the practical margins describes sensitivity only.

## 6. Account for every run

Publish paired distributions, quantiles, fraction harmed, means and [Monte Carlo standard errors](https://doi.org/10.1002/sim.8086) from world-level standard deviations divided by √n. Distinguish these from uncertainty across data vintages, recalibrated samples and economic structures. For descriptive intervals on medians and quantiles, resample complete matched worlds 2,000 times and label the 2.5th and 97.5th percentiles as pointwise. Flag sparse tails and retain the exact breach analysis. To assess input uncertainty separately, refit using survey replicate weights and time blocks preserving serial dependence.

Keep economic defaults and exits under the declared resolution rules. Report numerical crashes, unresolved markets, invalid supports and missing paths by arm. Replay infrastructure interruptions with identical IDs and code. Any unresolved path blocks confirmation. Show best and worst possible means using the missing observations' support. Never replace difficult seeds or silently condition on completion.

Follow [AEA replication guidance](https://aeadataeditor.github.io/aea-de-guidance/preparing-for-data-deposit). Archive a versioned manifest, data rights and retrieval instructions, environment locks, synthetic fixtures, run commands, resource estimates, every planned comparison and a script mapping raw inputs to published numbers. Require a clean independent rerun. Preserve failed checks and dated amendments. Any outcome-informed redesign starts a new study with fresh evidence.
