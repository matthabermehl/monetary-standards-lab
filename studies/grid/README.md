# Which financial rules matter when a population shrinks?

We ran **180,586 synthetic cases in sequence**. The growth model supports matched experiments on beliefs. A separate population model measures exposure to mortgage and pension promises. The two models leave open whether a country could sustain essential services under one monetary system and fail under another. In particular, demographic production and pension resources are identical across currencies by construction. This is exploratory development work, outside the historical evaluation windows and the proposed H1 test.

A national currency with a domestic inflation target and a floating BTC rate is **fiat** throughout. The BTC-backed unit carries an explicit redemption rule. A conventional fixed-stock twin checks for accidental effects of renaming Bitcoin. The liquidity, credit and expectations screens verify identical matched outcomes for these twins.

## What changed the answers?

### Lower fertility and mortgage affordability

For each monetary rule, the demographic block crosses all nine other inputs. Among the **9,720 matched fixed-payment comparisons below 2.1 births per woman**, Bitcoin payments took a larger share of wages than fiat payments in **8,838**, and a smaller share in **882**. Every reversal occurs at 0.8 or 1.2 births per woman with zero or negative migration. The maximum burden over the entire path is higher under Bitcoin in all 19,440 fixed-payment comparisons across all fertility rates. Several inputs, including the three pension designs, repeat identical mortgage calculations. These counts depend on our choice of scenarios. They are not probabilities. The CPI-indexed and income-linked contracts each give the same service share across all 19,440 matched pairs by their formulas. There is no price premium for offering indexation in this block.

Consider 1.6 births per woman, zero migration, 1% productivity growth, stable longevity, pay-as-you-go pensions, flexible housing and market credit. At year 100 there are 61 retirees per 100 workers. Employers pay 65% of output as wages. The 20% payroll ceiling leaves 6.33% of the pension promise unpaid in all three cases. The table gives the average mortgage payment as a percentage of wages across 30 annual loan vintages.

| Payment rule | Fiat | Bitcoin | BTC-backed unit | Row numbers in demography.csv |
|---|---:|---:|---:|---|
| Fixed nominal | 13.31% | 17.30% | 13.36% | 68528, 68537, 68546 |
| CPI indexed | 17.22% | 17.22% | 17.22% | 68555, 68564, 68573 |
| Income linked | 19.81% | 19.81% | 19.81% | 68582, 68591, 68600 |

An extreme reversal illustrates the risk in interpreting a low payment ratio. At 0.8 births, negative migration and zero productivity growth, year-100 fixed payments under Bitcoin take 11.30% of wages versus 14.62% under fiat (cases 11 and 2). Output collapses to 5.62% of opening output and both systems miss 63.93% of the pension promise. With spending velocity fixed, fewer goods relative to transaction balances can drive **rising** BTC prices. A lower payment ratio can accompany a much worse economy.

The main funded pension starts empty and collects 12% of payroll while pay-as-you-go can collect 20%. These contribution rules confound a direct comparison. In the matched pension sensitivity, funded plans leave less unpaid in 89 of 360 comparisons and tie in 271. They require a higher final worker contribution in 130 comparisons. The legacy condition also gives the fully funded option an opening transfer worth 130% of opening output. The model has no guarantee that accumulated face values can be cashed out. In the most extreme shrinking economy the reported asset balance exceeds 300 times annual output.

### Expectations and spending

With identical adaptive learning rules, the −2% versus neutral start lowers fifth-year Bitcoin inflation by 2.36 percentage points under either shock law. Damping the inherited belief reduces that gap to about 0.38 points. See cases 12, 16, 20, 24 and 43, 47, 51, 55 in the [belief experiment](expectations.md). On the uniform paths the initial gap still affects year five by about 2.03 points when household rate sensitivity is disabled (14 and 18). Wage setting and pricing transmit beliefs directly.

Of 62 settings, 60 support estimates at years one and five and 48 at year ten. A total of 148 case–world combinations hit the upstream anchor bounds. Each setting uses the same 32 world addresses per shock law. Two −4% stresses exceed the model's anchor range immediately. The other twelve incomplete cases retain their earlier estimates. No averages over survivors replace missing horizons. These are parameter support limits, not bankruptcies.

### Lending, withdrawals and repricing

- After repayment of 10, a directly funded pool can relend 10 without growing transaction money. A deposit bank with demand of 18 and no default can lend 12.5 under a 2.5% net money ceiling, 12 under a net credit ceiling, 2 under a gross credit ceiling or 10 under the assumed CPI response. Its starting deposits are 100 and loans 80. See liquidity cases 64, 74, 84 and 94.
- After a three-unit loss, the same bank lends only 3. With two previously collected units, recapitalization restores 12.5. An SME guarantee paying 1.5 also restores 12.5, while direct mortgage relief allows 5 (829, 832, 838, 835). The accounting test measures lending capacity and omits future incentives and the value of direct relief to its recipients.
- In both currencies the competitive rate menu funds seven of eight households in normal conditions and four during a funding drought. A simultaneous temporary income shock sends all seven financed borrowers into default under the specified arrears rule (credit cases 306–312 and 618–624). The same scenario can depress lender receipts even when lenders expected a positive return.
- With a 35% rise in the BTC basket price, the issuer runs through 4,000 Treasury ticks defending redemption. It still lacks 8,683 ticks to achieve the 2.5% ceiling. A separate posted-price control hits 2.5% and leaves 241 of 1,000 basket orders unfilled under the assumed rationing rule (money 159–160).

## Experiment register in execution order

Each ID ends in a one-based row number excluding the header. All comparisons use the same accounting and behavioural resolution within a family. The rows span distinct time scales. Do not pool families, weight rows by their counts or describe the separate mechanisms as one calibrated national simulation.

| Order | Family | Cases | Conditions and limits |
|---:|---|---:|---|
| 1 | [Expectations](expectations.md) | 62 | Two shock laws, persistent, deterministic, fading and adaptive beliefs, common and asymmetric starts, spending and scarcity channels |
| 2 | [Credit](credit.md) | 936 | Bank, term pool, direct, collateralized DeFi, equity, revenue and competing menus. Fixed, extended, 27% and 8% caps, shares, indexed and declining schedules |
| 3 | [Currency and lender choice](#choice) | 40 | Joint access, friction, funding drought, income shocks and offer pricing |
| 4 | [Transfers](liquidity.md#re-lending-by-pure-transfer) | 10 | Pure recycling of direct or pooled cash at five demand levels |
| 5 | [Bank liquidity](liquidity.md) | 1,840 | Defaults, withdrawals, five credit rules and five protection uses plus idle controls |
| 6 | [Money](money.md) | 190 | National fiat, direct BTC, fixed and fractional convertibility, 2% or 2.5% expansion with six distribution rules, CPI and currency choice |
| 7 | [Transition](#switching-and-exit) | 24 | Vote, private credit, redemption budget and inherited debt |
| 8 | [Venture](#productive-investment-and-resources) | 40 | Capital availability, four financing institutions plus choice, success and failure |
| 9 | [Resources](#productive-investment-and-resources) | 72 | Durability, settlement energy, service, emissions, rebound, repair and waste |
| 10 | [Reference](#simple-cohort-control) | 36 | Original age-80 experiment and nominal claim controls |
| 11 | [Demography](demography.md) | 174,960 | Complete 6 × 4 × 5 × 3 × 3 × 2 × 3 × 3 × 3 × 3 cross, including years 50, 100 and 150 |
| 12 | [Pensions](demography.md#matched-pension-sensitivity) | 1,080 | Contribution ceilings, legacy claims, longevity held stable |
| 13 | [Mobility](mobility.md) | 1,296 | Housing, job risk, protection, downturns, inherited assets and responsive births and moves |

### Choice

The [credit study](credit.md) supplies offers and household values. A borrower can use fiat, BTC or both, with a one-time 0, 50 or 300 utility-tick hurdle on BTC under joint access. Lenders compare the same opening endowment held in the best accessible currency through quarter 60. Opening parity is one. Deterministic price paths are public. Each loan's receipts remain in the chosen denomination through the horizon. Assess downside in every repayment state against the best cash alternative before pricing. Expected excess nets risk and liquidity charges. Actual excess compares raw terminal purchasing power. The common budget is 36,000 ticks or 24,500 in drought. Bank reserve room is 21,000 or 11,400 and binds before bank capital. Nonbank budgets match the single-currency tests. Ties break by borrower preference, lender excess and stable label order. Denials include voluntary refusal. All financed borrowers choose the BTC denomination in the 24 joint-access cases. This depends on the imposed price paths and terminal holding rule. This is a contract choice with no secondary currency trading or FX clearing.

### Switching and exit

Use the [J03](../../lab/adoption/README.md) four-quarter example with 18 legacy ticks at the redemption window and lock 14 or zero. Inherit a two-tick legacy or converted claim or one basket, due at quarter 2 with write-off at 3. Switch voting and private merchant credit separately. Unmet redemptions include eligible but unfilled requests. The top share includes institutions. The vote also changes invoicing and can activate a budgeted benefit. In the ample case holders exchange away their adopted balances without restoring a way to buy goods on the adopted rail. Full redemption alone cannot assure delivery.

### Productive investment and resources

Use the existing [I04](../../lab/venture/README.md) project with a 20-tick capital need, exit forecasts of 50 or 150, liquid funding or just 10 per potential payer, and common shares, preferred shares, a loan, founder funds or competition. A funded loan with a failed milestone liquidates for 7 and loses 13. An unfunded project cannot deliver a service. The distinct [I03](../../lab/footprint/README.md) cases compare repairable and sealed machines, average and marginal grids, 0, 60 or 120 extra import units, with and without a parts or waste constraint. CO₂e change uses sealed fiat with no extra imports as reference under the same grid factor. The paired rail column isolates the extra payment footprint. Withhold a saving comparison on service loss or untreated waste. Case 58 breaks even on CO₂e at equal service. These short examples do not estimate lifetime impacts.

### Simple cohort control

Start with one unit per age through 79, all surviving through 79, no migration and half female. Ages 25–34 have 1.4, 2 or 2.4 lifetime births evenly over ten years. Workers are 20–64. Measure year 40 or 80 with 0% or 1% productivity growth. Pension cost is half current output per worker for each retiree. An inherited fixed payment starts at 20% of output per worker. Compare constant aggregate nominal spending with 2% or 2.5% price growth. This illustration uses replacement fertility of 2.0. The main study uses 2.1 with survival loss and different wage and pension rules.

## Reproduction

Install the existing reference environment in the [project instructions](../../README.md). Use the growth model from the separate reviewed development branch as an input. Its source and parameter digests guard the economic equations used for this experiment. From a checkout containing that commit and the grid, with a new path outside the project for outputs, run

```sh
base=$(mktemp -d)
git archive 2eba473a62b3d793c8480fa671c1353dfe0c30d3 studies/fit/growing | tar -x -C "$base"
export GROWTH_SOURCE="$base"
python3 -B -m unittest discover -s studies/grid -t . -v
python3 -B -m studies.grid run "$base/results"
python3 -B -m studies.grid verify "$base/results"
python3 -B -m studies.grid.report "$base/results" > "$base/report.json"
diff studies/grid/report.json "$base/report.json"
```

The first run used Python 3.12.16, the project NumPy environment, and revision `7cdd926`. The serial runner writes the entire design before the first calculation and consumes the saved conditions once in order. Each result file has the condition columns and outcomes. The completion record verifies order, unique conditions, row counts, family hashes and time ranges. Repeating the run requires a fresh directory. An unexpected execution error halts the run. A modeled rejection or an unsupported estimation horizon remains in its assigned row. Use `design` with a different output path to inspect inputs without running experiments. The [summary](report.json) contains output digests excluding machine-specific timing. Exact binary64 renderings can vary across platforms. Compare the numerical fields and failure flags if a hash differs.
