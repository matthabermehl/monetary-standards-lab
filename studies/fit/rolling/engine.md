# Rolling Canadian fiat restarts

This diagnostic starts the PR #19 simulation at the end of each reference quarter from 2014 Q4 through 2019 Q2. Forecasts end in 2019 Q3. Keep the original 1997 opening and the uninterrupted 90-transition run for historical comparison. At each origin, branch each world from the same simulated state using the same subsequent innovations. Use the established PR #19 fit and development tapes. There is no selection by these outcomes and no change to the existing training criteria.

| Case | Opening intervention | Subsequent inputs |
|---|---|---|
| Carried | Keep the state produced by the 1997 run | Origin projections |
| Fiscal reset | Reset the federal and provincial bond stocks | Origin projections |
| Demand reset | Reset bonds, lagged household demand signals and CPI history | Origin projections |
| Reset | Reset bonds, demand, CPI and non-financial corporate inventories | Origin projections |
| Fiscal cash reset | Reset bonds and try to match government deposits by changing ownership of existing deposits | Origin projections |
| Retrospective | Keep the state produced by the 1997 run | Recorded historical covariates including those after the origin |

This is a latest-vintage, fixed-parameter, pseudo-out-of-sample exercise. Its reconstructed state uses reference-period information and in several cases revisions published after the origin. The Bank of Canada's archived forecasts use the available vintage at the time. Use a common set of origin–target pairs when comparing errors and disclose the information advantage. The retrospective paths use later conditioning inputs and are a separate historical comparison. The restart is partial. Bank balance sheets, mortgages, firms' claims, sector capital, public project queues, other private cash balances, active plants and residential pipelines stay as simulated. Canadian data do not supply a fully matched opening microeconomic state.

## Accounting and time

Scale national dollar observations to the simulated opening nominal GDP. Dollar flows in the source use quarterly rates after dividing any annualized values by four. Stocks are quarter-end levels. Convert stocks to model units with the observed stock-to-quarterly-GDP ratio times simulated quarterly nominal GDP, then round to the nearest tick or lot.

- Match federal and provincial and territorial bond book stocks. Inherited central holdings keep their existing quantities, coupons, maturities and fractional accruals. Their reserve counterpart and the commercial banks' balance sheet do not change. The remaining issuer liabilities are restated against domestic and foreign holder claims one-for-one. The reset changes household and nonresident bond wealth. Their distribution, synthetic twenty-quarter ladder and rates derived from all-liability interest are assumptions. A restated portfolio is an opening condition, with no auction or reserves flowing at the restart.
- The cash test treats federal and other general governments' CAD currency and deposits as opening earmarks. Assign these stocks within existing deposits, with the exact opposite change to the richer household's free deposits. Resident savings, foreign and title accounts remain protected. If the observed targets exceed those resources, the initialization fails. There is no residual lender. The remaining cases preserve cash from the long run and only restate bonds.
- For the demand signal, apply the observed household consumption share of nominal GDP to the model's nominal GDP. Subtract model shelter expenditure and express the result in producer-equivalent lots. Allocate those lots in proportion to the previous model spending split. Reset two lags. This changes the signals used to plan future orders and taxes. It leaves historical goods delivered and cash paid intact. For the price signal, rescale the five observed CPI levels to end at the model's existing price-index level. CPI and the model consumption deflator have different coverage. At one and two steps the reset inflation rate includes three and two observed price changes, respectively. The carried path uses only simulated prices. This mechanically changes the comparison.
- National Balance Sheet Accounts inventories for non-financial corporations include more than finished goods and cover sectors differently from the simulated firms. The reset scales that stock and spreads it across operating firms using their current inventory proportions, or their sales proportions when no live inventory remains. The equal and opposite opening net worth adjustment is implicit because firms do not carry asset equity at mark. Neither cash nor current production settles at the restart. Subsequent stock accumulation counts in GDP and changes production, financing and prices.
- Use the last origin-referenced worker and staffing signals, lagged productivity, and the original efficiency drift. Hold population and student counts level and set subsequent migration flows and natural change to zero. Hold the lagged employment deterioration indicator. Holding WTI, the reference exchange rate, equipment prices, US GDP and its deflator level preserves the evolution of their lag windows. These are flat-level conditioning assumptions for the forecasts. Policy rates and bank lending can still respond within the simulation. Hold the calendar-indexed primary purchase cap at its origin setting. The long-run replay retains the dated PR #19 schedule.

Score nonannualized quarter-on-quarter real consumption, GDP and their difference at horizons one, two, four, eight and twelve. Score CPI as four-quarter price growth. Each estimate is the mean across 32 independent innovation draws within each shock law, followed by comparison to the corresponding Canadian quarter. Forecasts with an opening or transition failure retain the reason and step. Any incomplete origin–horizon group has no mean. There are 19, 18, 16, 12 and 8 scored reference pairs at the five horizons before interruptions. Overlapping origins and repeated forecasts for the same quarter do not constitute independent historical observations.

## Reproduce

Supply the fourteen confirmed [PR #19 external directories](../fiscal/reproduction.md) in the same order. The extra input archive contains four Statistics Canada vectors, inclusive 2014 Q3–2019 Q2. The first three stocks use [National Balance Sheet Accounts, Table 36-10-0580-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610058001). The fourth uses [expenditure GDP, Table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401). The capture records exact identities, queries, timestamps and SHA-256 hashes. Follow the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). Statistics Canada does not endorse the resulting model or estimates.

```sh
umask 077
python3 -B -m studies.fit.rolling.engine_inputs "$scratch/rolling-engine-inputs" --capture
python3 -B -m studies.fit.rolling.engine_inputs "$scratch/rolling-engine-inputs"
python3 -B -m unittest studies.fit.rolling.test_engine -v
python3 -B -m studies.fit.rolling.engine "$@" "$scratch/rolling-engine-inputs" \
  "$scratch/rolling-engine-paths" --jobs 8 --worlds 32 > "$scratch/rolling-engine.json"
```

The JSON lists origin, target, horizon, law and case for every scoreable cell, together with attempted and completed counts, forecast means and Monte Carlo standard errors. Keep raw observations and individual histories outside the checkout. The paths provide world identifiers, opening adjustment ticks and lots, forecast values and any interruption step for independent recomputation.

## Results from the first 32 paired worlds per law

The table gives root mean square errors in percentage points for the uniform law, using the original development targets. It reports the same 19 target quarters at horizon one and the same 16 at horizon four in each row.

| Opening case | Horizon | Consumption | GDP | Consumption less GDP | Inflation |
|---|---:|---:|---:|---:|---:|
| Carried | 1 | 0.543 | 0.693 | 0.916 | 1.239 |
| Bond reset | 1 | 0.686 | 0.693 | 0.702 | 1.239 |
| Bond, demand and CPI reset | 1 | 7.180 | 0.692 | 7.479 | 0.564 |
| Add the inventory reset | 1 | 5.644 | 25.629 | 31.204 | 0.530 |
| Carried | 4 | 0.862 | 0.610 | 0.913 | 1.718 |
| Bond reset | 4 | 0.388 | 0.577 | 0.493 | 1.749 |
| Bond, demand and CPI reset | 4 | 0.864 | 1.174 | 1.948 | 1.619 |
| Add the inventory reset | 4 | 0.874 | 1.677 | 1.188 | 1.198 |

The bond reset helps some forecast comparisons and worsens others. At the 2014 Q4 origin, the mean first-quarter GDP prediction increases from 0.87% with the demand and CPI reset to 26.30% when the inventory reset is also active. The adjustment itself is outside GDP. Mean opening stocks fall from 2.227 million to 458,000 model lots. First-quarter production rises from 693,000 to 924,000 lots. The inventory contribution to GDP growth increases from 8.34 to 41.73 points, partially offset by other components. The coverage gap between observed firm inventories and model finished goods, and the opening inconsistency with unreset production, both limit the interpretation. The demand reset updates orders at the prevailing model price without restating measured opening consumption. Its first-quarter errors combine a starting-level discrepancy and subsequent demand responses.

Across the two shock laws, the cash case returns 4,669 failed horizon entries and only three completed entries from one opening path. It provides no complete group estimates. These openings exceed the available portion of the high-deposit household’s balance under the stated protections. Other allocations are untested. The other five cases complete all windows. An independent recomputation from the local paths verified all 876 groups over 28,032 world–horizon entries. Two captures reproduce all 80 supplementary source observations. A separate replay from the second capture reproduced all 876 records for the first world in each shock law exactly. Six focused tests check date bounds, openings, coverage, invalid assignments and retained failures. The 49 PR #19 regression tests still pass.
