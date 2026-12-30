# Adaptive expectations and Canadian corporate finance

**The new fiat model fails the historical check.** It brings the later averages for GDP and consumption growth closer to Canada. Inflation moves farther from the dated observations, consumption growth falls below GDP growth and the investment cycle becomes unstable. The strongest clue is that all ten firms can stop investing at once. [Trace the shutdown and the price feedback](diagnosis.md).

The experiment adds [adaptive beliefs](beliefs.md), [measured corporate finances](finance.md), [trade and exchange-rate inputs](trade.md) and [firms of different sizes](market.md). Fiat and fixed stock use the same ten businesses, bank, households, project decisions, production, credit, trade inputs and learning rule. The starting inflation priors and monetary institutions differ. See the [methods and commands](methods.md), [calibration](calibration.json) and [complete summary](report.json).

## How closely did fiat follow Canada?

| 2015 Q1–2019 Q3 | Consumption | GDP | Gap | CPI | GDP error | CPI error |
|---|---:|---:|---:|---:|---:|---:|
| Canada | 0.540 | 0.422 | +0.118 | 1.652 | — | — |
| Previous five firms, uniform | 1.281 | 1.244 | +0.037 | 0.990 | 1.116 | 0.777 |
| Five firms at new settings, uniform | 0.862 | 0.926 | −0.065 | −0.134 | 0.934 | 1.838 |
| Ten firms, uniform | 0.780 | 0.962 | −0.182 | 2.369 | 0.943 | 3.101 |
| Ten firms, downturns | 0.425 | 0.478 | −0.052 | 6.934 | 0.854 | 5.632 |

Consumption and GDP are mean quarterly real growth rates in percent. The gap subtracts GDP growth from consumption growth in percentage points. CPI is mean four-quarter inflation in percent. Errors are root mean square deviations of the mean simulated path across the 19 dated observations, in percentage points. Each row uses the same 128 worlds for its shock distribution. The previous benchmark was replayed on these draws, so its figures differ slightly from the [original study](../firms/README.md). Changing the four macro settings alone already lowers the earlier model’s GDP error. The new mechanisms cannot take credit for all the improvement.

**Neither calibration passed.** The 230 uniform and 229 downturn candidates generated 30,816 fiat histories including diagnostic runs. None passed all eight criteria in search and recheck. On 128 fresh training histories the uniform setting passed zero of eight and the downturn setting passed only the mean growth gap. The previous five-firm settings passed five under either distribution.

| Training, through 2013 Q4 | Canadian mean | Uniform mean | Downturn mean | Canadian SD | Uniform SD | Downturn SD |
|---|---:|---:|---:|---:|---:|---:|
| Consumption | 0.749 | −0.056 | −0.198 | 0.463 | 0.950 | 0.869 |
| GDP | 0.636 | −0.553 | −0.485 | 0.639 | 2.219 | 1.738 |
| Growth gap | 0.113 | +0.497 | +0.287 | 0.631 | 1.713 | 1.351 |
| CPI | 1.940 | −2.139 | −2.324 | 0.919 | 4.220 | 3.934 |

Only fiat enters the search. The uniform diagnostic uses quarterly drift 0.002 and technology, demand and cost shock scales of 0.006, 0.003 and 0.00225. The downturn setting uses −0.002, 0.012, 0.001875 and 0.00675. Its first two parameters lie on opposite bounds. The optimizer stops at 2013 Q4, but the inherited household conversion assumption used observations through 2014 Q3. This is revised-history diagnosis.

## The investment denominator matters

Canadian nonresidential investment per worker fell **18.58%** from 2014 to 2016. The model has a broader investment category. Compare its estimates in two ways.

| Fiat specification | Paths with positive 2014 investment | Mean growth on those paths | Median growth | Growth of mean levels, all paths |
|---|---:|---:|---:|---:|
| Adaptive, uniform | 107/128 | +14.97% | +10.34% | +36.23% |
| Adaptive, downturns | 127/128 | +0.64% | −0.42% | −0.32% |

All paths completed. **Zero investment is a model outcome.** Percent change is undefined when the starting level is zero. The last column divides the average 2016 level per worker by its 2014 counterpart and subtracts one. This weights larger bases more and retains restarts. Under uniform shocks 11 of the 21 zero-base worlds had resumed investment by 2016. A single positive-base world rose 410.05%.

Every uniform fiat path had at least four quarters of zero investment before 2014. The 21 zero-base worlds later averaged GDP growth of 3.27% and CPI inflation of −8.12%. The other 107 averaged 0.51% and +4.43%. The larger construction supplier had exited by the end of 2014 in 104 of those 107 paths and in none of the zero-base paths. The pooled means hide dramatically different economies.

| Contributions to 2014–16 investment growth per worker, points | Canada | Uniform, 107 | Downturns, 127 |
|---|---:|---:|---:|
| Extraction | −10.99 | +1.76 | −0.13 |
| Construction | −0.41 | +0.18 | +0.23 |
| Manufacturing | −1.29 | −0.27 | +0.25 |
| Transportation | −0.51 | +1.45 | +0.10 |
| Other industries | −4.03 | +13.10 | +1.43 |
| Employment denominator | −1.35 | −1.25 | −1.25 |

These are contributions from level changes within each path, then averaged. Totals can differ by rounding. The model misses the extraction decline and the change in the remaining industries. The employment lag accounts for only about a tenth of a point.

## What did the new data constrain?

The training median for nonfinancial businesses was 6.93% cash and 24.77% borrowing relative to annual revenue, with operating profit covering borrowing interest 3.49 times. In extraction and support, coverage fell from +2.43 in 2014 to −1.71 in 2015 and −1.65 in 2016. The model underwrites using training margins. It cannot reproduce a collapse in operating margins simply by translating oil prices.

Across 2015–18 the nonfinancial mean annual cash and borrowing ratios were 11.58% and 37.49%. Simulated ratios to annual sales outside each firm were 21.70% and 41.73% under uniform shocks, 17.31% and 32.59% under downturns. These are rough scale checks across different populations. The [filing series](insolvency.md) measures formal insolvencies with a denominator break in 2015. A missed payment at one of ten simulated businesses is too coarse to estimate that rate.

## Controls and Bitcoin

With the old expectation rule and the new uniform settings, the growth gap is +0.116 points but CPI averages −1.67%. Removing the three new external signals together changes investment growth by −2.43 points in 77 comparable uniform worlds and −1.03 in 124 downturn worlds. Removing only equipment prices gives +0.10 points in 82 matched uniform worlds. Paired estimates use the intersection of defined ratios. Never subtract two conditional averages with different memberships. Some controls have extreme rebounds. For example, the unmeasured downturn control has a median of +16.37% and a mean of +1,889.85% among 98 defined paths.

The Bitcoin-style fixed stock starts with expected deflation of 2%. Four-quarter CPI later averages +0.87% under uniform shocks and +3.90% with downturns. Starting it at the same +2% prior as fiat changes those means to +6.62% and +6.15%. Both fixed-stock labels produced identical histories in every scenario. These outcomes show sensitivity to expectations within a rejected model. No monetary ranking or historical acceptance follows.
