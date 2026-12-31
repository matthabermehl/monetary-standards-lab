# Canadian training and development

**[Forecast dates, commitments and Canadian purchasing power](rolling/README.md)** · Rolling starts, archived staff forecasts, statistical benchmarks and the failed refit of business imports and foreign demand.

**[Federal and regional budgets, bondholders and housing](fiscal/README.md)** · The new fiat study traces the old investment freeze to both EI and payroll responses. It separates fiscal issuers, follows inherited bonds and tests the effects of foreign liquidity and contractor credit. The recalibration still fails.

**[Public investment, financing and trade](public/README.md)** · The fiat-only study separates public payroll, benefits, procurement and capital, and follows government bonds through maturity. Mean growth moves closer to Canadian history. Public investment collapses and inflation timing deteriorates. Both training fits fail.

**[Housing, population and monetary savings](housing/README.md)** · PR #17 is the last matched monetary comparison. Its fitted fiat model passes training and overstates later growth.

**[Working capital and business recovery](transition/README.md)** · The revised opening keeps all ten firms operating. Uniform fiat inflation moves closer to Canada, while consumption and GDP grow too quickly. [Why the model still fails](transition/search.md) and [what happens when suppliers close](transition/recovery.md).

**[Opening balances and investment decisions](formation/README.md)** · Reconstructing eight quarters of transactions brings the first GDP change closer to Canada. Two modeled construction firms fail, leaving 45.53% of funded equipment orders unfilled in the uniform fiat comparison. [Changing suppliers](formation/routing.md) improves inflation and worsens investment. All 604 settings miss the historical criteria.

**[Continuing credit and production timing](continuity/README.md)** · Established customer credit reduces the opening contraction. Smoother planning improves the quarterly GDP path, but average growth is too high. Broad Canadian investment per worker falls 10.84% while the revised uniform fiat run rises 9.48%. [Trace the payroll rebound and investment decisions](continuity/diagnosis.md).

**[Project renewal and working capital](renewal/README.md)** · The renewal model tracks average Canadian growth closely under uniform shocks. GDP swings too sharply, inflation runs high and investment per worker rises 2.27% as Canada’s nonresidential measure falls 18.58%. [Trace the opening contraction and the fixed-stock investment shutdown](renewal/diagnosis.md).

**[Adaptive expectations and corporate finance](adaptive/README.md)** · The ten-firm model brings average growth closer to Canada but misses inflation and the investment decline. All ten businesses can stop investing together. See [why the averages mislead](adaptive/diagnosis.md).

**[Project cancellations, supplier payments and bank losses](firms/README.md)** · Canada’s investment per worker fell 18.58% in 2014–16. The recalibrated fiat model predicts a 2.98% increase under uniform shocks. A lost order can trigger a default in a stress test, but no firm fails in the main historical replay.

**[Industry investment and supplier orders](network/README.md)** · Canada’s investment per worker fell 18.58% over two years. Five simulated industries produce a 3.56% increase under uniform fiat shocks. Trace the missed contraction through supplier orders, postponed projects and credit decisions.

**[Canada’s 2015–16 investment decline](investment/README.md)** · Direct oil and gas extraction accounted for 85% of the national drop in 2015 and 41% in 2016. The recalibrated model captures a small first-year decline and misses the second. Inflation improves while growth runs too high.

**[Canadian labour and productivity](labour/README.md)** · Measured labour inputs brought average consumption growth closer to Canada’s but worsened the quarterly fit. Real investment per worker fell in Canada and rose in the simulations. Compare the nine specifications and inspect the original control.

**[Shared growing economy](growing/README.md)** · The new model reproduces the selected growth, growth-gap and inflation summaries within retrospective training tolerances. It overstates later growth and inflation. Both monetary systems share production, household, investment, inventory, credit accounting and pricing rules. Funding rates and monetary operations differ. The next sections preserve the earlier control experiment and its rejection.

## Can the stationary fiat economy reproduce Canadian growth?

**It fails this historical check.** None of 136 searched combinations met all four training tolerances on fresh worlds. All simulation paths completed. The dominant discrepancy is economic. In a stationary economy, temporary productivity changes produce almost no average growth. The Canadian series have sustained growth.

| Real quarterly growth | Canadian mean (%) | Sticky mean (%) | Flexible mean (%) | Canadian SD (pp) | Sticky SD (pp) | Flexible SD (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Household consumption | 0.7475 | 0.0052 | 0.0065 | 0.4568 | 0.5700 | 0.6194 |
| GDP | 0.6350 | 0.0052 | 0.0065 | 0.6270 | 0.5700 | 0.6194 |

The simulated entries are fresh-world averages at the minimum initial equal-domain loss for each price rule. Both minima used a productivity innovation half-width of 0.023 and a wage slope of 0.9, at the top of its search range. These are rejected candidates. Across all fresh batches the mean growth rate never reached 0.01% for either series. The [discrepancy report](canada/fit-summary.json) gives the signed residuals, simulation errors, loss profiles and singular values.

An additional [fixed-candidate replication](canada/replication.py) held both rejected minima fixed and used 64 new training histories per rule (42101–42164, paired across rules). Mean quarterly growth was 0.00138% with sticky prices and 0.00165% with flexible prices. Monte Carlo standard errors were 0.00088 and 0.00107 percentage points respectively. No individual history reached 0.02% average growth. This post-fit check assesses simulation noise at two fixed settings. It leaves the original selection and verdict unchanged.

## Historical evidence

The [Statistics Canada vintage panel](canada/README.md) uses 70 nonannualized quarterly changes in real household consumption and GDP, from 1997 Q2 through 2014 Q3. The November 28, 2014 vintage is the last before the March 1, 2015 cutoff. It describes a single training information set. Use [the dated archive](vintages/README.md) to study first estimates. It records 91 quarterly issues and keeps the older, broader personal spending concept separate. Across 21 shared releases, 42 growth rates computed from adjacent volumes agree exactly. A further 210 quarterly rates agree within the published half-step of 0.05 percentage points. These are two publication routes from the same producer.

A [development replay](origins/README.md) of simple forecasts uses all releases through November 2019. It compares persistence, AR(1) and flat levels at one and four quarters. It uses the state actually available after 45 days. The 2019 Q4 release is unavailable at the scoring cutoff. The reported forecast errors belong to those simple models. No structural model advanced to a frozen forecast challenge.

## What went into the search

- The [fiat benchmark](../../benchmarks/independent/fiat/README.md) produces a single perishable good. Measure the actual volumes bought and produced. These are deliberately narrow proxies for national expenditure and GDP. There is no government demand, investment, net trade or nominal deflation of survey spending in this experiment.
- Estimate the half-width of uniform productivity innovations from 0.002 to 0.030 and the wage response from 0.1 to 0.9. Impose the other reference settings. Start the economy at steady productivity, then multiply the last deviation by 0.8 and add a fresh innovation each quarter. Use training study 1, global actor and peer 0, innovation channel 1 and slot 1 at times 1–70. The first level anchors the first growth observation. Worlds 42001–42004 guide the search and 42005–42008 independently recheck every candidate. These are short diagnostic batches with uncertain Monte Carlo errors.
- Fit the mean and sample standard deviation of each series. Impose a 0.20 percentage point discrepancy limit per moment and a 0.10 point ceiling on each simulation standard error. A persistent 0.20 point quarterly miss amounts to about 0.8 points of growth in a year. The same limit on quarterly volatility allows a substantial fraction of either observed standard deviation. The simulation ceiling reserves half this discrepancy budget for simulation error as a separate screen. These are retrospective diagnostic choices. They have no status as publisher uncertainty estimates or registered tests.
- Average squared scaled residuals within consumption and GDP. Weight both domains equally, then double the weight on consumption. Run three dispersed starts for each rule and weighting. Search by 25% and 12.5% of each range. Profile each coordinate at five fixed values plus the anchor with two nuisance starts and a 25% step. Recheck all 73 sticky and 63 flexible proposals on fresh worlds. The [search engine](search/README.md) retains misses, budgets and rival parameter vectors. The local scaled Jacobians at steps of 4%, 2% and 1% of each range have effective rank one under the declared simulation error threshold for both price rules. The data and this finite exercise cannot identify both coefficients.

## Would adding trend fix the problem?

After observing the failure, multiply each real level by the same time-varying index growing at the training GDP geometric rate of 0.633045% per quarter. This accounting sensitivity changes neither orders nor settlement. At gross trend factor H, each quarterly percent growth g becomes `H × g + 100 × (H − 1)`. Standard deviations and both Monte Carlo errors scale by H. Do not use this check to reclassify any original fit.

| Price rule | Pass initial batch | Pass fresh batch | Pass both |
|---|---:|---:|---:|
| Sticky | 12 | 15 | 10 |
| Flexible | 14 | 17 | 14 |

The trend can make the four summary figures look plausible. Yet every unit produced on every completed historical simulation path was sold to households. Simulated consumption and output growth were identical in each quarter. A common trend preserves that identity. In the Canadian training vintage the standard deviation of consumption growth minus GDP growth was **0.6173 percentage points**. In five of 70 training quarters, growth even had opposite signs. In 2009 Q2, for example, real household spending rose 0.690% as GDP fell 0.905%. The [training figure](canada/figure.py) renders all 70 observations against the equal-growth line. This additional diagnostic was selected after the initial run. Distinguishing investment, inventories and other final demand is a priority for the next specification. The current evidence cannot support a policy counterfactual.

## Reproduce

Set up the [reference Python environment](../../README.md#reference-implementation) and install Poppler's `pdftotext`. Keep the four captures in a dedicated directory outside the repository. Run the first block once with network access. All releases used for estimation and development precede 2020.

```sh
umask 077
scratch=$(mktemp -d)
export CANADA_WDS="$scratch/wds" CANADA_DAILY="$scratch/daily"
export CANADA_CPI="$scratch/cpi" CANADA_SHARES="$scratch/shares"
python -B -m studies.fit.canada.panel "$CANADA_WDS" --live
python -B -m studies.fit.vintages.daily --cache "$CANADA_DAILY" --fetch
python -B -m studies.fit.cpi.archive --cache "$CANADA_CPI" --fetch
python -B -m studies.fit.shares.nominal "$CANADA_SHARES" --live
```

Run the following offline. The full G01 command repeats the panel construction, archive cross-check, development scores, recovery suite, stationary rejection and [shared-model search](growing/README.md#selection-and-reproduction). The [experiment](canada/experiment.py) writes all candidates, profile diagnostics, draws, budgets and input fingerprints to `all-fits.json` in the WDS directory. Use fresh directories to preserve earlier runs.

```sh
python -B -m studies.fit.origins.score "$CANADA_WDS/growth.csv" --summary
python -B -m studies.fit.canada.experiment "$CANADA_WDS"
python -B -m studies.fit.canada.figure "$CANADA_WDS"
python -B -m studies.fit.canada.replication
python -B tools/plan.py verify G01
```

A successful replay reproduces both the stationary rejection and the narrower growth fit. The G01 research gate remains open. The model lacks the historical distribution of household income, liquid buffers, mortgage vintages, credit exclusions and subsequent hardship required to support borrower claims. No pandemic or evaluation observations enter the analysis. A discovery search for the missing 2019 Q4 publication surfaced a 2020 release in snippets. No 2020 source page was opened or used. The inventory stops in November 2019.

## Can six synthetic quarters distinguish the rules?

This is the synthetic recovery exercise for G01. A known, invented country generates the observations. The exercise asks which other rules on a finite grid could have produced the same record. It makes no use of Canadian data and leaves historical calibration open.

## Design fixed before the replay

- Run the [country fixture](../../lab/country/README.md) for six quarters with its documented price, wage and expectation responses of 1/10, 1/5 and 1/4. Use the conventional fixed-stock label K. No fiat policy or rate feedback is active.
- Cross each coefficient's zero, reference and doubled value. Keep all 27 combinations, including observational ties. Compare each with the same dated innovations. A single favourable starting point cannot remove rivals from this grid.
- Use [addressed draws](../../lab/draws/README.md) in training worlds 41001–41004 for the search and 41005–41008 for an independent replay. In each quarter, global shock slot zero makes one of three workers unavailable with probability 1/4. Actor and peer are zero. Keep the opening bond bid and other defaults. Generate both targets and candidates from that world's own inputs.
- First observe factory output each quarter. Then add total payroll in even quarters and the transaction CPI when the reference basket trades. One output unit, one payroll tick and one CPI tick are the respective reporting units. Average squared differences within each series and give the observed series equal weight. No noise is added. Only exact matches qualify. The reporting units describe an arithmetic test and have no standing as empirical tolerances.
- A missing observation never becomes a zero. The comparison checks whether the basket trades in the same quarters and specifies payroll dates independently of simulated outcomes. A missing required series or different coverage cannot count as agreement. Recheck every initial match against new training worlds and retain all survivors. Do not fit on replay results.

## What distinguishes the models?

Run from the repository root using the reference Python environment.

```sh
python -B -m studies.fit.recovery
python -B -m unittest studies.fit.test_recovery
```

| Information available | Exact matches among 27 candidates | Still exact on new inputs |
|---|---:|---:|
| Six quarters of output | 6 | 4 |
| Output, three payroll observations and transaction CPI where available | 1 | 1 |

The four search histories have different labour availability. **All four produce the same observations under the reference rules.** The fourth replay history is the first to lack a third worker in quarter one. That change separates two rivals on output. The other four candidates remain indistinguishable on that series alone.

For example, the factory produces 9, 6, 7, 2, 1 and 1 goods in the first history. Turning off the wage response preserves that sequence but changes second-quarter payroll from 320 to 304 ticks. Turning off the expectation response instead preserves both output and observed payroll but changes third-quarter transaction CPI from 328 to 336 ticks. In the last three quarters no full basket trades, so CPI remains missing.

The exact match uses the same model family and known shocks that generated the data. A unique match within this grid provides no guarantee of identification between grid points, under measurement error or in an actual economy. These simulations cannot stand in for the required Canadian training vintages, a comparable fiat policy, empirical tolerances, alternative structures and estimation diagnostics. The separate historical check above uses the fiat benchmark and a larger set of moments.
