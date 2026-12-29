# Synthetic family mobility and demographic behavior

This panel follows 160 founder households and their adult children through two compressed household budget stages. It examines how preset rents, income loss and liquid wealth change childbearing and domestic moves, and how those choices change bequests, service exposure and measured wealth ranks. All inputs are invented. There is no population or macroeconomic forecast, and the results cannot establish the relative welfare of monetary standards.

## Matched cases

Each seed supplies the same founders, initial city, skills, birth preferences, potential children and individual job and moving draws to all 432 arms. Each founder has one common first child and up to two additional children. Independent switches set fertility and migration intent to fixed or responsive. Three seeds give 1,296 cases. A second child failing the fertility rule prevents a third child. The model therefore identifies differences around a baseline of one child per household and cannot represent childlessness, extinction, timing or replacement fertility. A move is between two domestic regions. Both regions and all realized descendants remain in the population.

The economy uses one real unit of account. Wealth, earned income, job-loss payments, expenditure and rent are integer units summed over a stage of unspecified calendar length. Normal and recession states apply to both generations of a case. Gross employed income is 245 plus three times the skill index, plus 90 in the city, with a uniform 40-unit recession deduction. The city has a 3 percentage point job-loss risk advantage in either cycle. Non-city rent is 94 and city rent is 132 in the flexible case or 235 in the constrained case. These rents stand in for different supply conditions. Household decisions have no market-clearing effect on job availability, housing stock or rents.

Every household starts with the same non-interest liquid claim across regimes. The opening price level is normalized to one, and the fixed face value of the claim is converted to real purchasing power at the new price level. Floor division rounds each revalued balance down to whole real units. At an opening balance of 100 units, the three paths produce 98, 102 and 100 spendable units, respectively. Employed income, rents and expenditure thresholds are specified directly in real units and receive no additional price conversion.

| Regime input | Imposed price change per stage | Exact real carry multiplier |
| --- | ---: | ---: |
| `fiat` | +2% | 100/102 |
| `btc` | −2% | 100/98 |
| `btc_backed` | 0% | 1 |

These paths are sensitivity assumptions. The regime label affects only the purchasing power of the opening claim. The income protection and job-loss risk axes cross independently with each other and with every regime. The same job-loss threshold applies in any regime given city, cycle and risk setting. Realized employment can differ when a regime's price path changes affordability and moves a household into or out of the city.

| Setting | Non-city normal job-loss risk | Non-city recession job-loss risk | Real income if unemployed |
| --- | ---: | ---: | ---: |
| `low` | 5.0% | 18.0% | 95 |
| `medium` | 6.5% | 20.5% | 115 |
| `high` | 8.0% | 25.0% | 140 |

The risk columns come from `job_loss_risk` and job-loss income comes from `income_protection`. Each combination is represented, including high income protection combined with low job-loss risk and vice versa. The panel has no bank balance sheets, taxes, credit, default, debt, housing equity or public funding constraint. Each household's budget accounts for cash uses and transfers. Real claim revaluation and job-loss income are imposed externally.

## Stage mechanics

1. Revalue opening liquid wealth using the imposed price path. In the fixed migration arm, the same 14% intent draw applies everywhere. In the responsive arm, the household compares expected earned and job-loss income less rent across regions, using the common risk schedule and its own skill before the job draw is revealed. It moves when the expected surplus improvement covers the 36-unit moving cost and an individual hurdle of 0–49 units. A move in either arm requires at least 36 units of cash before current income arrives. The job-loss draw is then evaluated in the chosen region.
2. First pay rent from carry and current income. Fertility draws for the two possible extra children compare against thresholds of 5,700 and 3,550 in 10,000. The responsive thresholds add 18 points per unit of resources left after paid rent, projected adult and child needs, and a 90-unit buffer. They deduct 1,800 points when the parent loses employment. Thresholds are bounded from zero to 10,000. Resources include accumulated wealth as well as current earnings, so the responsive rule can yield more births than the fixed rule even in a recession.
3. Pay core adult needs of 165 and then child needs of 42 per child, up to available cash. The next allocation is education, at most 85 units per child and at most a quarter of surplus above the 90-unit reserve. One paid unit delivers one unit of either essential or educational service by assumption. All remaining parental wealth passes to the realized children. Integer remainders from education and bequest splits go to the oldest children first. Budget shortfalls reduce service rather than creating debt.
4. Children start their adult stage in the parent's final region. Child skill equals floor((parent skill + twice the child's own draw) / 3) plus one point per nine paid education units. Each child then receives the same budget and moving rules for adults, including independent job and moving draws, and ends with own remaining liquid wealth. The adult child does not have another generation in this model.

## Output and interpretation

| Measures | Units and populations |
| --- | --- |
| `founders`, `children`, `bottom_origin_founders`, `births_per_founder` | Counts of founder households, realized adult children and founders with opening wealth percentile below 0.25. The birth ratio uses all 160 founders. |
| `parent_job_loss_rate`, `parent_move_rate`, `parent_city_share`, `parent_rent_shortfall_rate` | Shares of all founders with job loss, a completed move, an ending city location and a rent payment below the full bill, respectively. |
| `child_move_rate` | Completed adult moves per realized child. |
| `parent_rent_due_mean`, `parent_housing_payment_share` | Mean full rent due per founder and total rent paid divided by total rent due. Paid rent is a budget measure without a claim about the quality of actual housing. |
| `child_essential_service_share`, `education_per_child` | Essential units paid divided by 42 times realized children and mean paid education units per realized child. |
| `bequest_per_founder`, `inheritance_per_child`, `child_wealth_mean` | Real units per founder in aggregate transfers, per realized child at receipt and per realized child at the end of its adult stage, respectively. Total bequests equal total inheritances. |
| `opening_top10_wealth_share`, `oldest_top10_wealth_share`, `all_children_top10_wealth_share` | Top decile fraction of total liquid wealth among founders at opening, oldest children at adult close and all children at adult close. The cutoff record is fractionally weighted when needed. If the whole reference population has zero wealth, the share is recorded as zero by convention. |
| `oldest_mean_absolute_rank_move`, `oldest_bottom_to_top_half_share` | Mean absolute percentile movement separately ranking founders at opening and oldest children at adult close. The second measure counts the first children of bottom-quarter founders who reach at least the median among oldest children, divided by bottom-origin founder count. |
| `oldest_bottom_to_top_half_share_pooled`, `oldest_mean_pooled_rank_shift` | Same oldest-child wealth balances ranked against all realized children, including younger siblings. The second statistic averages pooled minus matched percentile over all oldest children. These separate the reference-population effect from changes to those children's actual wealth. |

Every percentile is (count strictly below + half the count tied) divided by the size of the relevant population. Ties can change the number classified in the opening bottom quarter. Matching holds founder identity and first-child draws fixed, while responsive behavior can change real wealth for the common children through service, region and sibling inheritance. Pooled ranks also respond to who is born. The origin rank uses parental wealth at stage opening, and the destination rank uses child wealth at adult stage close. This is a descriptive comparison across stage positions. It does not provide a same-age intergenerational elasticity or identify causal effects in a real population. Births and moves respond to household budgets, but there is no later aggregate feedback into service capacity or labour markets.

Run the focused check from the repository root.

```sh
../.venv/bin/python -B -m unittest studies.grid.test_mobility -v
```
