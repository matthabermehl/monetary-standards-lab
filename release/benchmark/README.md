# Household credit under stress

**Monetary Standards Lab · Data and methods note · Draft 0.1.1**

In a fictional household cohort, capping loan payments during a downturn and extending maturity reduced unmet food and housing needs from **32.3% to 22.5%**. Two of three needs received a settled loan under either schedule. The cap with extension returned **6.325 reference baskets less than cash custody** when each quarter received equal weight. Discounting later cash flows at a fictional 1% per quarter reversed the sign. The comparison isolates contract mechanics at fixed prices and credit opportunities. It supplies no historical estimate or result about a Bitcoin or fiat monetary standard.

![Four synthetic schedules. The cap plus extension lowers mean shortfall relative to the level loan but loses baskets relative to custody at unit real weights.](figure.svg)

## 1. Credit, housing and investor cash flows

**Design.** Three fictional needs request 100,000 ticks each at origination. A precommitted pool with 205,000 ticks funds two advances in fixed need-ID order and reserves cash for expenses. Each synthetic currency unit has 100 ticks. A reference basket costs 4,000 ticks. The two town households have one and two people. The first earns 5,500 ticks per quarter for eight quarters, 14,500 for eight, then 10,000. The second has zero earnings for 24 quarters and 8,000 thereafter. The outlying household earns 10,000 throughout, receives no loan and faces no rental offers. All three remain in the analysis for 60 quarters.

**Schedules.** The base contract is a zero-coupon level loan that amortizes in 40 quarters. The cap limits required payments to 27% of current verified earnings and allows up to 20 extra quarters. The two other main schedules are a 60-quarter level loan and a 40-quarter income-share loan that scales its base instalment by current earnings divided by 10,000 reference ticks. The controls shorten the capped loan to 40 quarters and remove only the temporary income rebound on the income-share loan. Funded households pay the seller at origination. Subsequent servicing protects cash for essential needs. The pool pays 1,000 ticks at setup, 15 each quarter and 10 per servicing event. The cap and income-share schedules also pay 40 ticks to verify income for each eligible need.

**Hardship and access.** Essential shortfall is the mean share of unmet needs across the original 240 person-quarters, with equal reference weights for food and housing. It follows denied households, displaced owners and borrowers who repaid or defaulted. Funded approval is settled advances divided by all three eligible needs. Each main replay starts with the same cohort and opportunities.

| Schedule | Mean shortfall | Funded needs | Unsold face (ticks) | Unit-weight net baskets | Net baskets at 1% quarterly discount |
| --- | ---: | ---: | ---: | ---: | ---: |
| Level | 31/96 | 2/3 | 0 | −24.245 | −3.1224 |
| Cap with extension | 9/40 | 2/3 | 22,240 | −6.325 | +4.5497 |
| Extension only | 37/120 | 2/3 | 0 | −13.635 | +1.9757 |
| Income share | 9/40 | 2/3 | 68,000 | −17.705 | −1.9756 |
| Cap with shorter expiry | 9/40 | 2/3 | 73,560 | −19.095 | −3.2889 |
| Income share without rebound | 9/40 | 2/3 | 77,000 | −19.955 | −3.9630 |

**A housing path.** Four successive quarters with unpaid amounts open a nonrecourse estate. Under the level schedule, a funded buyer purchases the second home in quarter 6. A bid of 50,000 ticks less 2,000 in sale costs leaves 48,000 for the pool. The two occupants lose housing in quarter 6. They pay the move cost in quarter 25 when earnings and a vacancy are available and receive rental service in quarter 26 after the one-quarter move delay. With the cap, when verified income is zero, the required payment is zero, which avoids triggering default during the unemployment spell under this rule. [Opportunity tape and cash audit](../../studies/cohort/README.md)

**Investor value.** Compare fund distributions with the return of the same contribution under cash custody at quarter 60. Convert each flow to reference baskets at the fixed price and add with unit weights. The capped schedule returns 179,700 ticks against 205,000 in custody, or `(179700 − 205000) / 4000 = −6.325` baskets. The remaining claim of 22,240 ticks has zero proceeds. Costs are deducted through actual cash flows and terminal settlement. The sensitivity divides each dated real flow by `1.01^q`, where `q` is its quarter. Earlier distributions gain weight relative to later custody redemption. This schedule fails the unit-weight custody comparison even though the discounted value is positive. Investor participation was supplied as a fixture assumption. A prospective test needs voluntary subscriptions evaluated against each investor's best accessible alternative.

The separate single-loan illustration uses a 25% cap and a write-off after three instalments' worth of arrears or at expiry, with zero recovery. During its specified downturn, the level loan collects 32,000 ticks on 100,000 and writes off 68,000. The longer cap collects the full principal. The single-loan case has different cash-flow and default assumptions from the cohort. [Worked credit examples](../../docs/CREDIT.md)

## 2. Dated forecasts and candidate Canadian inputs

The synthetic forecast file has two quarterly series, one constant and one linear with gaps. At each of the 20 development origins, both methods use the latest state available 45 calendar days after quarter-end. Persistence holds that level. The AR(1) advances the last available state one quarter at a time using intercept and slope fitted on adjacent training pairs and frozen as of March 1, 2015 UTC. Revisions require both the observation and its adjustment factor to be available. Targets use first available vintages up to December 31, 2019 UTC. Each row uses the same paired origins for both forecasts. A missing state, target or score has an explicit reason. The example supplies no 80% interval width or coverage estimate.

| Synthetic series | Horizon (quarters) | Paired origins | Persistence mean absolute error | AR(1) mean absolute error |
| --- | ---: | ---: | ---: | ---: |
| Constant | 1 | 7 | 0 | 0 |
| Constant | 4 | 4 | 0 | 0 |
| Trend | 1 | 6 | 7/6 | 0 |
| Trend | 4 | 4 | 17/4 | 0 |

Three further outputs illustrate the measurement choices. A fictional CAD 1,000 instalment is equivalent to CAD 833.33 in base-quarter basket purchasing power when the fictional CPI rises from 110 to 132. Two invented household populations preserve the same margins while varying the joint share with secured debt and no liquid buffer from zero to 5/12. The discrepancy table preserves empty observed columns for debt service, arrears, payment relief and debt–liquidity exposure. [Dated forecast and exhibit definitions](../../evidence/baselines/README.md)

| Candidate evidence | Use and present boundary |
| --- | --- |
| Statistics Canada national all-items CPI, table 18-10-0004-01, vector 41690973 | Candidate index for real payments, with monthly national unadjusted values on a 2002 = 100 basis. The separate C04 publisher check covers 18 development-month entries. This note replays only the fictional index and excludes publisher observation values. |
| Statistics Canada debt service, table 11-10-0065-01, and CMHC mortgage delinquency | The relevant comparisons require matched definitions, coverage and denominators. The observed values are missing in the discrepancy report. |
| Survey of Financial Security public-use file, catalogue 13M0006X | Candidate household margins for jointly modelling debt and buffers. The file is excluded from the replay. The artificial populations vary dependence at fixed margins. |
| Confidential balance-sheet records and borrower-level payment relief records | The confidential SFS microdata require authorized access and provider disclosure review. This replay explicitly excludes them and lacks a matched borrower panel for validating the relief mechanism. |
| Reserved stress and evaluation periods | The 2020–2021 stress replay and the 2022–2025 held-out evaluation are outside this note. The prospective historical credit and forecast checks remain untested. |

The Canadian catalog supplies series metadata and provider acquisition instructions. The offline command opens only bundled synthetic fixtures and configuration. It requires no source account, download, raw third-party observations or individual records. Statistics Canada and the other listed providers are credited as candidate data sources. Their inclusion conveys no endorsement. [Source and rights catalog](../../evidence/catalog/README.md) · [Evidence design](../../docs/EVIDENCE.md)

## 3. World-level inference and planning

The H01 example expands one invented outcome template into **32 four-arm worlds** with two eligible needs each. The prospective comparison pairs conventional C and cap-with-extension X in a mature Bitcoin common unit (B) and an inflation-targeting fiat common unit (F). The endpoints are the C–X shortfall difference, the X–C difference in settled needs per eligible household, X investor cash flows above custody per eligible household divided by a fixed training mean request, and the X–C difference in binding-settlement breach. Each complete world contributes one observation to each endpoint per standard. The reducer rejects mismatched cohort identities and blocks inference if an arm is missing. In the fixture, five real baskets above custody divided by two eligible households and a mean request of 50 gives a normalized B investor estimate of 0.05. The support used for the bound is an imposed fixture limit.

The draft protocol allocates a tail probability of 0.00625 to each of eight one-sided bounds. It uses a full-support empirical Bernstein radius for means and separate exact binomial limits for the X-only and C-only breach counts. In the **computed fixture analysis**, neither arm breaches in any row. The upper bound on the paired adverse difference is still **16.495 percentage points**, from `1 − 0.003125^(1/32)`. Both the 0.5-point liquidity margin and the 0.25-point precision requirement fail. Establishing that a breach is impossible would require a separate proof.

In the **hypothetical planning calculation**, the code doubles fixture standard deviations, smooths each breach cell by half a count, and projects precision across powers of two. Its liquidity distances of 0.259 points at 65,536 worlds and 0.183 points at 131,072 worlds put the latter first within all draft precision targets. A separate illustrative table with one X-only and one C-only breach would give 0.311 points at 131,072, above the precision limit for that endpoint. The planner uses invented inputs and yields no measured development-world throughput or feasible confirmation sample size. A real run would require a frozen shock law, feasible voluntary funding, verified economic support for the investor bounds, measured compute and storage budgets, and preregistration before confirmation worlds are generated. [Draft inference protocol v0.2](../../docs/INFERENCE.md)

## 4. Claim register

Claim IDs and versions in the [machine-readable manifest](manifest.json) tie these statements to their sources, revisions and output fields.

| Claim | Status in this draft | Finding or limitation |
| --- | --- | --- |
| K01-01 | Exploratory synthetic result | The cap package lowers cohort shortfall with the same settlements. The extension-only and shorter-cap paths expose sensitivity to the contract design. |
| K01-02 | Failed fixture criterion | Capped fund cash falls below custody at unit real weights. The relative timing effect appears under an imposed discount rate. |
| K01-03 | Exploratory synthetic result | The AR(1) reproduces scored synthetic trend targets. Forecast gaps remain visible. |
| K01-04 | Failed fixture criterion | With 32 invented paired worlds and zero breach discordance, the liquidity margin and precision checks still fail. |
| K01-05 | Hypothetical projection | The synthetic planning assumptions reach projected precision at 131,072 worlds. A different breach pattern can exceed the endpoint's precision limit. |
| K01-06 | Unsupported | The replay supplies no matched borrower evidence for a causal effect of payment relief. |
| K01-07 | Untested | The held-out forecast and empirical credit validation gates were not run. |
| K01-08 | Untested | H1, investment feasibility and differences between monetary standards await a separately designed and verified experiment. |

## 5. Independent replay

From the root of a clean copy of this revision, run with Python 3.11 or later. The standard library suffices. Use a scratch directory because the command writes the two named files there.

```sh
python3 -B -S -m release.benchmark.replay --output-dir /tmp/credit-benchmark
```

- `results.json` includes the versioned claim ledger and exclusions, cohort summary and housing dates, C04 per-origin forecasts and reference exhibits, and H01 fixture bounds and hypothetical projections. D05 retains exact fractions for unit-weight baskets and shortfall. Discounted basket results are rounded to eight decimal places in JSON.
- `figure.svg` is drawn from the cohort output. `cmp release/benchmark/figure.svg /tmp/credit-benchmark/figure.svg` checks equality with the [figure in this note](figure.svg).
- `python3 -B tools/plan.py verify K01` exercises the replay twice with different Python hash seeds. It compares both artifacts byte for byte and checks the figure, housing chronology, synthetic forecast scores, restricted-data exclusions and liquidity calculations. The focused prerequisite checks are `python3 -B tools/plan.py verify D05`, `python3 -B tools/plan.py verify C04` and `python3 -B tools/plan.py verify H01`.

The prerequisite source tree is `2542e0b71b3d5391588550183502c1cd4a74d2c1`. The manifest records the corresponding implementation revisions. Use the Git revision containing this note to identify the complete replay. The data and examples were developed in the Monetary Standards Lab, with Codex assistance on this replay and note. An independent AI reviewer reproduced the six schedules, forecast scores, figure and planning calculations from a clean export. External editorial review, an author conflict-of-interest declaration and expert endorsement remain outstanding. Record any correction against its claim ID and version alongside the source change, impact and verification evidence. Reuse requires checking project and provider terms. [Project reuse status](../../README.md#reading-guide)


**Revision 0.1.1** · The first replication found that the joint debt and liquidity exhibit used fixed endpoints. The replay now calculates both from the weighted household cells. The fixture still gives 0 and 5/12. Changing the weights in a regression test produces 1/6 and 2/6. The correction changes no reported comparison. See the [replication record](../../docs/REVIEWS.md).
