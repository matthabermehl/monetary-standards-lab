# Canadian working capital and business recovery

**Fiat reproduces average training inflation and growth much better than it reproduces their later paths.** Using imputed payroll to allocate opening cash keeps both modeled construction firms operating. The simulation now predicts positive inflation in 2015–19. Consumption and GDP grow about twice as fast as in Canada, and investment still moves the wrong way.

[Opening cash](opening.md) · [Recovery experiment](recovery.md) · [Price signals](prices.md) · [Capital and households](balances.md) · [Calibration and volatility](search.md) · [Reproduction](methods.md)

## How close is the revised model?

Each model uses the same 128 sets of random draws per law. Fitted shock amplitudes can differ. The [previous model](../formation/README.md) retains its original settings on these new draws. Quarterly real consumption and GDP growth cover 2015 Q1 through 2019 Q3. The gap is consumption growth less GDP growth. CPI averages overlapping four-quarter changes. The last column compares broad fixed investment per worker in 2016 with 2014.

| Economy | Consumption | GDP | Gap | CPI | Investment per worker |
|---|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | +0.118 pp | +1.652% | −10.84% |
| Previous fiat, uniform | 0.908% | 0.779% | +0.129 pp | −2.277% | +0.60% |
| Revised fiat, uniform | 1.105% | 0.997% | +0.107 pp | +1.239% | +3.55% |
| Previous fiat, downturn | 0.911% | 0.774% | +0.137 pp | −2.244% | +1.28% |
| Revised fiat, downturn | 1.094% | 0.982% | +0.111 pp | +1.230% | +3.57% |

Under uniform shocks, the mean growth gap comes within 0.011 percentage points of Canada. Consumption and GDP growth both overshoot by more than 0.56 points. Those errors largely cancel in the gap.

| Root mean square error across 19 dates, percentage points | Consumption | GDP | Gap | CPI |
|---|---:|---:|---:|---:|
| Previous fiat, uniform | 0.697 | 0.840 | 0.485 | 3.973 |
| Revised fiat, uniform | 0.824 | 0.875 | 0.389 | 0.584 |
| Previous fiat, downturn | 0.696 | 0.841 | 0.503 | 3.939 |
| Revised fiat, downturn | 0.811 | 0.860 | 0.389 | 0.589 |

Across both shock laws, the revised paths track CPI and the gap more closely. Errors in consumption and GDP growth rise. The [selected settings](search.md) pass six of eight criteria in search and confirmation. Quarterly consumption and GDP growth remain too volatile. None of 750 candidate settings passes. G01 stays open. These retrospective comparisons cannot validate either monetary regime.

## What changed?

### 1. Working capital

The corporate survey reports cash and operating expenses. Payroll is imputed from industry labour and intermediate input costs. The resulting [allocation](finance.md) raises opening working cash from 0.223 to 0.524 quarters of modeled payroll without creating deposits. Across [seven opening histories](opening.md), both earlier construction failures persist when firms keep the old total under the new allocation weights. Both disappear with the new total even under the old weights. Subsequent cash and invoice ratios still depart from the Canadian accounts.

### 2. Suppliers and successors

When the original cash shortage is restored, 44.89% of funded equipment orders go unfilled in the uniform fiat run without recovery. [Switching suppliers](network.md) reduces this to 34.05%. [New operators](entry.md) eventually reopen both sites when a household protects one month of spending and invests accessible cash. Requiring three months blocks the purchases. This is a [financing sensitivity](recovery.md). The corrected opening already keeps the sites active.

### 3. Inventory and spare capacity

The mean within-history correlation of excess inventory and unused capacity in the revised fiat development runs is 0.962 under uniform shocks and 0.908 under downturns. Fitting the first 67 observations in each development history gives about 4.9 units of excess inventory per unit of unused capacity under either law, close to the model's steady-operation ratio of five. This supports testing whether the two signals duplicate price pressure.

| Wage response, uniform fiat | Annual CPI | GDP growth | Investment per worker |
|---|---:|---:|---:|
| Original two terms | 0.570% | 0.965% | +3.00% |
| Remove the shared component using the production equation | 1.239% | 0.997% | +3.55% |
| Estimate the overlap from earlier training quarters | 1.227% | 0.997% | +3.55% |
| Capacity only | 1.234% | 0.997% | +3.55% |
| Inventory only | 1.654% | 0.999% | +3.59% |

On identical realized states, the original wage adjustment lowers the quarterly log price change by 0.129 points on average relative to removing both terms. The [structural adjustment](prices.md) lowers it by 0.081. The table includes later feedback. Inventory alone gives annual CPI of 1.654% under uniform shocks and 1.653% under downturns, close to the Canadian average of 1.652%. It still misses growth and investment. Selecting this rule after observing development would reuse the outcome.

### 4. Installed capital and household finance

[Five physical stocks](capital.md) now accumulate and depreciate separately for every firm. The [stock comparisons](balances.md) show slower growth than Canada in all five categories from 2009 Q1 to 2013 Q4. The model misses the subsequent decline in business structures and equipment. The [mortgage fund](household.md) is a hypothetical way to match assets and liabilities across households and an intermediary. Its existing loans run off. There is no refinancing, new issuance or separate market for land.

## What can we learn about Bitcoin?

The two monetary regimes share the same institutions for opening cash, firm exit and reentry, supplier qualification, bank credit, household payments, investment, learning and price formation. The monetary rules and default expectation anchors differ. Both use the fiat-selected parameters. Bitcoin is checked against a relabelled fixed-base control on every history.

| Fixed-base experiment | Annual CPI | GDP growth | Investment per worker |
|---|---:|---:|---:|
| Uniform, −2% anchor | −5.27% | 0.904% | +3.14% |
| Uniform, common +2% anchor | −1.08% | 0.363% | −17.83% |
| Downturn, −2% anchor | −5.25% | 0.890% | +3.62% |
| Downturn, common +2% anchor | −1.06% | 0.361% | −15.31% |

With the default anchors, Bitcoin minus fiat investment growth is −0.41 points under uniform draws and +0.04 under downturns. The corresponding paired Monte Carlo standard errors are 0.19 and 0.22 points. Even the direction depends on the shock law.

Changing the assumed anchor reverses the sign of the 2014–16 change in investment per worker in both fixed-base runs. The experiment changes both initial beliefs and the continuing anchor. It cannot identify real Bitcoin expectations or establish a welfare ranking.

## Next research priorities

1. Separate transitory hours from persistent household income in spending decisions. Preserve actual hours in production. The [variance analysis](search.md) finds a much tighter consumption–GDP relationship than Canada's.
2. Trace excess GDP growth and the 2016 investment rebound to productive capacity and individual project decisions. Test category-specific costs and replacement eligibility, particularly business equipment and extraction projects.
3. Reconstruct trade receivables, payment delays and post-opening corporate cash targets together. Check the same sector ratios at each close.
4. Add funded mortgage origination and refinancing with a separate housing market. Test loan and deposit coverage against Canada before drawing conclusions about welfare.

[Calibration](calibration.json) · [21-case comparison](report.json) · [Follow-up](volatility.json) · [Study plan](../../../docs/exec-plans/completed/canada-transition.md) · [Independent reviews](../../../docs/REVIEWS.md)
