# Can a growing monetary economy reproduce the Canadian aggregates?

Both fitted versions meet the eight retrospective training tolerances on 128 new histories each. They overstate average growth and inflation in a later Canadian period. The direction of price changes in the fixed-base simulation depends on an assumption that the fiat data barely constrain. These results support further model development. G01 remains open.

## What matches

The first two tables compare the fiat simulations with Canada. We use 70 quarterly changes in real household final consumption expenditure (C) and real GDP (Y) from 1997 Q2 through 2014 Q3. Inflation uses 67 four-quarter changes in the quarterly mean of monthly all-items CPI, starting in 1998 Q1. We use the [November 2014 release](../canada/README.md), [current-price expenditure shares](../shares/README.md) and a [CPI snapshot from February 26, 2015](../cpi/README.md). All were available by March 1, 2015. Growth is nonannualized. Means are percentages, differences and sample standard deviations are percentage points.

| Training statistic | Canada | Uniform shocks | Occasional downturns |
|---|---:|---:|---:|
| Real C growth, mean | 0.748 | 0.672 | 0.664 |
| Real C growth, SD | 0.457 | 0.455 | 0.435 |
| Real Y growth, mean | 0.635 | 0.598 | 0.592 |
| Real Y growth, SD | 0.627 | 0.591 | 0.602 |
| C growth less Y growth, mean | 0.113 | 0.073 | 0.073 |
| C growth less Y growth, SD | 0.617 | 0.636 | 0.629 |
| Inflation, mean | 1.938 | 1.971 | 1.989 |
| Inflation, SD | 0.901 | 0.898 | 0.881 |

The [full results](report.json) include signed misses, simulation standard errors and assumptions. The widest Monte Carlo standard error in the table is 0.041 points or less. These errors describe variation across histories conditional on fixed parameters. They omit Canadian sampling and revision uncertainty and the effects of searching over models. The mean gap is about a third too small. The separate gap mean reweights the C and Y means. The gap SD captures their covariance. Eight tolerances do not amount to eight independent pieces of evidence.

The supplied innovations are hypothetical. We compare the shapes of simulated and observed histories. No actual sequence of Canadian shocks was inferred. The Canadian growth rates had opposite signs in 5 of 70 quarters (7.1%). Simulated frequencies were 19.8% and 10.3%. Consumption and output growth correlated at 0.385 in Canada, 0.268 and 0.319 in simulation. Canadian inflation had lag-one correlation 0.706, partly reflecting overlapping windows. At lag four the correlation was −0.197, compared with +0.029 and +0.101 in simulation.

## What transfers to the later period

The [development comparison](development.py) keeps the fitted settings fixed. For each version, 128 new simulations start from the original opening state and continue through 2019 Q3. A simulated 2014 Q4 supplies the first growth lag. Compare the 19 subsequent quarters with first published growth and dated CPI releases. The archive ends before the release of 2019 Q4. The result file also shows the November 2019 revised growth snapshot and the distribution across histories.

| 2015 Q1 to 2019 Q3 | Canada | Uniform shocks | Occasional downturns |
|---|---:|---:|---:|
| Real C growth, mean | 0.540 | 0.732 | 0.721 |
| Real Y growth, mean | 0.422 | 0.600 | 0.600 |
| Mean growth gap | 0.118 | 0.131 | 0.121 |
| Growth gap SD | 0.398 | 0.629 | 0.561 |
| Inflation, mean | 1.652 | 2.020 | 2.009 |
| Inflation, SD | 0.464 | 0.790 | 0.742 |

These short-period summaries are retrospective. The simple [rolling forecasts](../origins/README.md) are a separate exercise. The model has yet to predict individual Canadian quarters from the information available at each date. The 2020–2021 stress and 2022–2025 evaluation observations remain excluded.

## What changed in the economy

The [stationary control](../README.md) retains its original failure. In an early growing version a single price made the growth gap depend heavily on starting investment. With a high initial investment share, the return toward a lower share could generate an apparent match while nominal consumption gained share. Canadian consumption's actual share fell from 55.35% to 54.32%.

Over the same window the ratio of real consumption to real GDP increased 8.21%. Dividing the change factor of the nominal share by that of the volume ratio gives a 9.30% **decline in the consumption deflator relative to the GDP deflator**. This calculation uses adjacent volume ratios within each series, without adding chained dollars. With two prices and the observed mean consumption share, a first-order approximation implies a relative increase of 0.304% per quarter in consumption units delivered per production lot. We set that increase to 0.305%. Trade, composition and relative sector productivity could all contribute to the observed ratio. This is a training-based approximation, with no independent identification of quality improvement.

- **Production and finance.** The [model](model.py) starts with one million physical lots per quarter, two households, one producer and a bank. Output at normal hours depends on growing labour efficiency and the producer's installed capital with elasticities 0.75 and 0.25. Lagged orders, planned investment, excess inventory, a 115% hours limit and available payroll funds determine actual production. Own-account investment uses current output. Wear removes 2% of the opening capital stock. The high-income household receives producer and bank distributions. Cash distributions are limited by funded balances.
- **Expenditure.** At opening, divide each of household consumption, fixed investment and government consumption by their sum. This gives 58.01%, 20.81% and 21.18% in Canada. The closed economy starts at 58.00%, 20.81% and 21.19%. We exclude the Canadian residual, which includes trade and other uses. No part of that residual seeds the inventory change. Public purchases use at most 32.6% of wages, withheld only for whole lots supplied. The two households order based on prior purchases, income after taxes and transfers, liquid buffers, normal spending, a real interest signal and a demand innovation. Their common habit term assumes a half elasticity to conversion growth. Purchases require available deposits. Each period's production equals household purchases plus own investment, public demand and the signed change in inventories, all in physical lots.
- **Two prices.** A lot sells for P ticks. It delivers z consumption units to households at an effective price of P/z. Wages and producer quotes respond to expected lot inflation, unit labour costs, slack, inventories and cost innovations. Orders, interest signals and the policy index use the relevant consumer or producer price. The consumer price represents a single class of goods. Canadian CPI and the household expenditure deflator have different coverage. To measure real output we chain the geometric mean of adjacent Laspeyres and Paasche volume relatives. Cross-valuations price household deliveries and all remaining uses separately. Unfilled orders create no sales. A missing transaction price terminates the history.
- **Money and credit.** The [one-bank book](credit.py) carries integer deposits, matching loan claims, bank capital and reserves. One opening quarter of nominal production is 10¹² ticks. The bank assesses loan-to-value and capital limits before funding payroll. It retains available profits toward an 8% capital ratio. Full payout instead makes a fixed opening equity stock constrain lending in quarter 132 of the reference no-shock run. The bank charges the previous quote plus 1.5 percentage points on outstanding producer credit. Effective annual rates use 12 decimal places and each quarterly coupon rounds once to the nearest tick, ties to even. The issuer coupon returns to the low-income household. No household mortgage, second bank, interbank payment, reserve remuneration or delinquency process is present in this reduced experiment.

## Which differences can the model attribute to money?

One function advances F (inflation-targeting fiat), B (mature Bitcoin) and K (the conventional fixed-stock twin). They have identical opening wealth, household detail, goods, information, parameter values, draws, accounting resolution and measurement. Only funding terms and monetary operations branch. F uses the lagged [policy rule](../../../lab/policy/README.md), a 2% target and a reduced secured issuer facility targeting reserves of at least a quarter of producer loans. The opening reserve endowment persists. B and K keep the base fixed and cap deposits at eight times reserves when extending credit. Their private funding quote increases with deposits relative to reserves. Bank lending can create deposits in all three. The credit ceiling, distribution of issuer income and funding rate all matter to this comparison. The study assumes frictionless payments and omits specific network fees and resource costs.

[Tests](test_model.py) compare complete B and K histories, detect a deliberately altered arm, and reproduce all three paths exactly under identical funding operations and interest rules. The [paired replay](replay.py) also changes assumptions symmetrically, one at a time.

| Mean annual inflation, uniform shocks | F | B and K |
|---|---:|---:|
| Reference assumptions | 1.97% | −1.51% |
| Remove the reserve scarcity term from expectations | 1.97% | +1.66% |
| Set the common long-run expectation anchor to zero | −0.11% | −1.95% |

Expected annual consumer inflation puts 20% weight on the trailing signal and 80% on a 2% anchor adjusted by −0.22 times the excess of loans over four times reserves, measured as a proportion of four times reserves. This response is imposed. The fiat facility largely eliminates that pressure, so matching F supplies little evidence about the coefficient. Removing this term leaves the private rate and reserve limit active. With occasional downturns the same change moves B inflation from −1.48% to +1.69%. Neither reference case rations principal in the 128 histories. Disabling the household rate response also greatly narrows differences in growth. These choices prevent a reliable ranking of monetary standards.

Setting conversion growth to zero reverses the mean F growth gap to roughly −0.05 points under both shock laws. This changes real demand, wage setting, investment and price measurement together. In the no-shock F path, starting with steady investment instead changes the first 70-quarter mean gap from +0.072 to +0.131 points. The fit depends on both relative prices and initial conditions. The long-run experiments report quarters 70 and 280 separately. They supply no stationary growth guarantee.

## Selection and reproduction

The [search](fit.py) varies the trend in labour efficiency and the scales of technology, demand and cost shocks. One law uses standardized uniform shocks. The other mixes independent 2.5% adverse impulses into technology and demand, keeping unit innovation variance. Technology innovations persist with coefficient 0.60. The parameter bounds, price adjustment, credit settings, initial state and two shock laws are retrospective design choices informed by exploratory runs. The training observations also inform the common expectation anchor and relative-price approximation.

Both laws receive the same search steps, three starts, two weighting rules, conditional profiles and local derivative checks. Draw addresses use the global shock channel, slots 10–12 and 13–14 for downturn events. Training study 1 uses worlds 45001–45032 for search and 45033–45064 for rechecking. The four domains receive equal weight, with a second search doubling the weight of consumption. Each mean and SD must be within 0.20 points with simulation error at most 0.10 points. The 0.20-point discrepancy limit exceeds the historical average gap of 0.113 points, so even the wrong sign could pass.

Of 700 settings, 179 of 348 uniform and 177 of 352 downturn settings passed both batches. The run completed 47,872 unique simulation paths including derivative evaluations. Local rank was four at three step sizes. Wide acceptable profiles and multiple structures leave the parameters underidentified. Within each law the two-batch survivor with the lowest initial equal-weight loss also had the lowest unrestricted initial loss. Each selected setting was then evaluated on 128 common histories (46001–46128), with no additional calibration of B or K. Development uses study 2 and worlds 47001–47128. A failed path is retained and blocks the corresponding aggregate comparison.

Use the [four cache instructions](../README.md#reproduce) and run from the repository root. The first command works on synthetic inputs. The second runs offline and writes the full candidate archive to a fresh location outside Git.

```sh
python -B -m unittest studies.fit.growing.test_model studies.fit.growing.test_fit studies.fit.growing.test_credit studies.fit.growing.test_development
python -B -m studies.fit.growing "$CANADA_WDS" "$CANADA_CPI" "$CANADA_SHARES" "$scratch/search.json" > "$scratch/summary.json"
```

Adapted from Statistics Canada, [release vintages](https://doi.org/10.25318/3610043101-eng), [The Consumer Price Index](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2015001) and the [monthly releases](../cpi/README.md). This does not constitute an endorsement by Statistics Canada of this product. [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
