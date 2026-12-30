# Canadian housing, population and monetary savings

**The recalibrated fiat economy passes the eight training checks under both shock laws. It still grows too fast in 2015–19.** Investment per worker finally falls in the 2014–16 comparison, but the decline is too small and residential investment moves in the wrong direction. The model cannot yet support a welfare comparison.

**[PR #17 research decision](../../../PLAN.md#bitcoin-experiments-at-pr-17)** · These Bitcoin experiments are preserved for later study. Canadian fiat validation comes first. Future fiat versions may include changes that have yet to reach Bitcoin or the fixed-base control.

[Training and identification](search.md) · [Growth assumption](persistence.md) · [Foreign investors](investors.md) · [Household wealth](wealth.md) · [Methods and commands](methods.md)

## How well does fiat track Canada?

Real consumption and GDP growth are quarterly means from 2015 Q1 to 2019 Q3. The gap subtracts GDP growth from consumption growth. Annual inflation averages four-quarter changes. Canada uses all-items CPI. The revised simulator uses a consumption deflator with rental-equivalent housing. Investment compares annual fixed investment per worker in 2016 with 2014. Each experiment uses 128 matched histories per law.

| Economy | Consumption | GDP | Growth gap | Inflation | Investment per worker |
|---|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | 0.118 pp | 1.652% | −10.84% |
| Previous fiat, uniform | 1.103% | 0.999% | 0.104 pp | 1.218% | +3.51% |
| Housing fiat, uniform | 1.100% | 0.988% | 0.112 pp | 1.354% | −4.97% |
| Previous fiat, downturn | 1.097% | 0.983% | 0.113 pp | 1.175% | +3.66% |
| Housing fiat, downturn | 1.054% | 0.946% | 0.108 pp | 1.298% | −4.18% |

The [earlier engine](../transition/README.md) is rerun on the new shocks at its original selection. The improved investment sign is more than a parameter change. Even with the new selection, that engine predicts growth of 3.24% and 3.63%. In the revised uniform replay, the Monte Carlo standard error on the −4.97% result is 0.09 percentage points. The discrepancy with Canada is much larger.

Growth of consumption and GDP overshoots by similar amounts. This makes the gap look accurate on average even as the quarterly comparison worsens. The uniform fiat gap's root mean square error rises from 0.376 to 0.695 points and GDP's rises from 0.871 to 0.934. The consumption error falls from 0.813 to 0.699 and the inflation error from 0.589 to 0.518.

Of 641 parameter settings, 110 pass the [search and recheck](search.md). The selected fiat settings also pass all eight checks in 128 fresh training histories per law. Consumption growth volatility provides a useful clue. Under uniform shocks it falls from 0.749 points with immediate indexation to 0.618 when household spending adjusts to a trailing average of hours and efficiency growth. Canada records 0.463. The 0.20-point tolerance admits the latter. Neither shock law identifies a unique setting.

A [separate experiment](persistence.md) stops the fitted extra efficiency growth after 2013 while retaining measured inputs. Quarterly GDP growth falls to 0.431% or 0.449% and consumption growth to 0.553% or 0.564%. Annual inflation falls further from Canada to 0.921% or 0.904%. The experiment changes no training outcome. It exposes an important extrapolation assumption and cannot establish a historical break date.

## What the five changes reveal

### 1. Productive assets, housing, land and public infrastructure

[Business structures, equipment and intellectual property](production.md) determine commercial capacity. Government and nonprofit assets have separate service capacity measures. Completed housing supplies occupancy services. Fixed land is valued separately from new construction. Price appreciation on existing homes is excluded from GDP.

| Change in real investment per worker, 2014–16 | Canada | Uniform fiat | Downturn fiat |
|---|---:|---:|---:|
| Residential | +6.47% | −8.92% | −6.34% |
| Business structures and equipment | −23.25% | −4.63% | −4.41% |

Pooling all five stocks solely in the capacity formula changes the uniform investment result from −4.97% to −4.98%. Restoring the old project, collateral and capacity rules together gives −0.68%. The broader change matters more than the productive stock definition alone. Reverting to the prior corporate cash target gives −4.11%. Shorter-term trade claims, cash retention and order fulfillment remain distinct constraints.

### 2. Housing and mortgage finance

[Vancouver, Toronto and the rest of Canada](market.md) have separate land values, rents, vacancy, starts and a completion delay. A [funded mortgage intermediary](mortgage.md) services existing debt, finances purchases, allows equity withdrawals and can foreclose after persistent arrears. Each asset transfer has a counterparty. The [accounts](volume.md) count occupied services and new investment separately. Under uniform fiat they account for 3.21% and 2.90% of nominal output, respectively. These are model shares with no broker, mortgage-service or wider industry multiplier.

| Cumulative real home price change, 2014 Q4 to 2019 Q3 | Canadian new-home index | Uniform fiat |
|---|---:|---:|
| Canada | −1.08% | −1.53% |
| Vancouver | +1.82% | −1.85% |
| Toronto | +3.72% | −3.37% |

The national resemblance conceals both metro sign errors. [Measured starts](observed.md) in Vancouver rise 43.55% between the two trailing years. The simulation gives 12.26%. The new-home index excludes condominiums and resales. Simulated marks cover all completed stock. The model's nationwide 10.74% closing vacancy describes all dwellings, while sampled rental vacancies cover selected buildings and geographies.

### 3. Population, settlement and students

[Opening population](demography.md) rises 5.80% between 2014 Q4 and 2019 Q3. National growth sets shelter needs. Migration changes their regional distribution. International program enrolments change shared-housing demand and a funded education export proxy. International enrolments can include people already in the population measures. The model never adds a second population or a second labour input from enrolment.

With uniform fiat draws, allocating arrivals at the opening geographic weights instead of favouring the two metros raises closing modeled Vancouver vacancy from 0.06% to 4.02%. Turning off the student channels leaves the national labour path unchanged and moves quarterly GDP growth from 0.988% to 0.992%. Tuition and related delivered services in the reference run equal 0.61% of resident consumption by value. This ratio describes modeled export scale. Student status, regional weights, shared accommodation, fee schedules, university operations and graduate retention require better evidence before causal use.

### 4. Money versus property as a store of value

In the [shared-outlook experiment](investors.md), the average fraction of foreign investors' portfolios held in property falls by 5.15 points in Bitcoin under uniform draws and 5.27 under downturn draws. Matched simulation standard errors are 0.026 and 0.027 points. Property demand remains material until the separate holding preference is also removed. Fewer bids can mean fewer homes built, so lower foreign ownership does not guarantee lower rents.

The fixed base only constrains settlement money. Both models have the same banks, mortgages, investor choices, production, demographics and learning. The asymmetric case compares Bitcoin with shared expectations against fiat with an outside outlook. Uniform quarterly GDP growth per person is 0.196 points lower in that Bitcoin scenario. This comparison combines a different monetary system and a different investor assumption.

Timing matters in the extreme funding experiments. With quick trading some fiat banks fail. With gradual trading some fixed-base banks fail. The [case traces](investors.md#what-happens-under-much-larger-external-funding) show how the outside account can accumulate deposits or send them back through property purchases. Simulated cash recycling, closed trade channels and a priority for property buybacks make the failure counts unsuitable for forecasting.

### 5. Productivity, income and wealth

| Measure | Canadian reference | Uniform fiat | Uniform Bitcoin |
|---|---:|---:|---:|
| Quarterly real GDP growth per person | 0.125% | 0.689% | 0.499% |
| Quarterly real consumption growth per person | 0.242% | 0.800% | 0.562% |
| Annual real business output growth per hour | 0.201% | 2.494% | 2.079% |
| Lower group's real after-housing income growth per person, cumulative | Unmatched | 18.15% | 15.97% |
| Higher group's corresponding growth | Unmatched | 17.23% | 10.88% |
| Lower group's share of equity plus deposits in 2016 | 36.29% | 38.09% | 10.21% |
| Lower group's share of deposits alone in 2016 | 41.65% | 10.94% | 3.05% |
| Lower group's rent and full mortgage payments over prior-year net income, 2017 | About 19.78% | 3.66% | 19.16% |

The Canadian data describe a fiat history. The [distribution references](distribution.md) compare income-ranked quintiles while the model has two fixed groups. The deposits category in the survey includes Treasury bills. The payment comparison uses different data vintages. The simulated productivity proxy excludes occupancy services, but its sector coverage and hours still differ from Statistics Canada's. The close combined equity and deposit share in fiat conceals a large miss on the composition of wealth.

In training, uniform fiat median resident housing, mortgage and deposit balances cover 6.95, 1.42 and 0.74 quarters of spending against [Canadian benchmarks](../transition/household.md) of 11.18, 3.20 and 2.44. The selected price and growth moments leave these balance-sheet discrepancies unresolved. Under Bitcoin, nominal mortgage debt absorbs a large share of borrowers' housing equity as money gains purchasing power. [The decomposition](wealth.md) shows how strongly the result depends on refinancing and the assumed inflation anchor.

## Evidence and next steps

The main run schedules 19,968 arm histories across 22 development cases, four additional training comparisons, both shock laws and three monetary labels. Ten fiat histories fail in elevated-funding cases. All 6,656 paired Bitcoin and neutral-label histories agree. The [efficiency supplement](persistence.json) schedules another 1,536 histories. The [slower trading supplement](trading.json) schedules 3,840, including 199 pairs of failed fixed-base histories. Each result with incomplete coverage is withheld for the affected arm or comparison. The private archives retain the failures.

**G01 stays open.** Passing the training criteria does not establish a real-time fit or identify the causes of Canadian growth. The next tests should prioritize measured export and import flows with an explicit foreign spending decision, observed transaction costs and turnover, the persistence of productivity growth, and separate business investment and residential supply responses. Check borrowing and asset ownership against multiple household groups before interpreting welfare.

[Calibration](calibration.json) · [Main results](report.json) · [Study plan](../../../docs/exec-plans/completed/canada-housing.md) · [Independent reviews](../../../docs/REVIEWS.md)
