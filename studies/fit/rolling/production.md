# Funded imported inputs and Canadian inventories

The Canadian model originally buys all imported goods from household budgets. That leaves the measured GDP effect of an imported machine largely invisible to the model's business sector. Cancelling an equipment order reduces investment and imports together. Immediate GDP changes depend on the Canadian value added lost, not the full value of the machine. If a firm delays an order for a foreign production input, output may change later when the firm's stock runs down.

The Bank of Canada found that inventory rules could improve the fit to stock volatility while worsening the response of inflation. The CANVAS model separates intermediate inputs from unsold finished goods. We use both ideas in a smaller Canadian experiment, with financed purchases and exact inventory and cash checks. [ToTEM inventories](https://publications.gc.ca/collections/collection_2010/banque-bank-canada/FB3-4-2010-9-eng.pdf) · [CANVAS](https://doi.org/10.1016/j.jedc.2024.104986)

## Canadian measurement

The new private capture uses [Statistics Canada table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401), series 62305834 and 62305835 for total and business inventory contributions to quarterly real GDP growth. Series 1594571783 is the quarterly real GDP growth comparator. All three use Canada, seasonal adjustment at annual rates and 1997 Q1 through 2019 Q3. The growth and contributions are **quarterly percentage points**. The scaling of levels to annual rates cancels in the quarter-to-quarter measures. The two captures matched for all 273 observations. Retrieve and keep raw bytes, request bodies and fingerprints outside Git.

Across 2015 Q1 to 2019 Q3 the Canadian average inventory contribution was +0.0015 points a quarter. Its population standard deviation was 0.433 points. PR #19 reported a +0.167-point average. That difference was large relative to its +0.264-point GDP growth error. It is a decomposition by size. It cannot establish how production, prices and orders would change if inventories were removed. Inventory comparisons here use a later Statistics Canada vintage. The same release records mean GDP growth of 0.447%, while the project’s first-release comparison gives 0.422%.

## Experiment

The [Canadian merchandise proxy](../fiscal/import_use.md) originally reclassified cash after all imports had been household-funded. The new experiment reduces household import demand to the 41.91% consumption and unclassified share of that proxy. It gives firms their own orders, funded from unrestricted closing cash after regular domestic clearing. Firms protect next debt service and one quarter of the current quarterly payroll bill. Intermediate inputs get first claim. Firms direct 60% of approved business equipment and structures expansion lots to the import market. Paid imported lots are installed in that category. Unfunded orders never become capital, and no new source of central-bank or commercial credit is assumed for the orders.

Firms pay out of opening deposits for an initial intermediate stock, capped at three fifths of each firm's opening cash. This stock belongs to the opening balance sheet. Separately, the opening expenditure basket imputes inputs consumed in the inherited production flow at the same intensity used later. This pre-model deduction from value added records no additional purchase or cash flow and leaves the opening stock unchanged. After opening, intermediate use is 13% of finished lots produced, rounded up. An alternative uses 7%. Current production cannot use next quarter's order. The reorder target covers expected use and adjusts toward a buffer of half a quarter's use. Expected output uses latest production plans, completed sales and production. A sensitivity increases the share of the intermediate buffer gap closed each quarter from 25% to 50% and uses the inherited faster finished-goods adjustment. A separate comparison changes only the finished-goods rule after opening.

A pricing control allows the previous quarter's imported quote relative to the previous domestic quote to affect current unit cost with the intermediate intensity as a coefficient. A companion variant disables this response while retaining current import prices for purchase settlement. Unsold finished goods keep their separate physical stock. Gross imports include resident purchases, firm equipment and changes in intermediate stocks plus use. The expenditure accounts record the entire incoming equipment lot as both imports and fixed investment. Intermediate lots enter imports upon purchase and affect value added when used. Nominal domestic value added reconciles to the original domestic receipt bridge minus inputs consumed. Chain Fisher quantities use both cross-period price baskets. The inherited domestic installation and shipment tables keep their original meanings. Paid imported equipment enters the category stock and the separate import ledger. Use the new expenditure accounts for total fixed investment.

The intervention changes the order of corporate and household spending and several quantities together. The 41.91% share includes unclassified merchandise and services as household imports by assumption. A fixed imported-input coefficient and homogeneous goods weights replace a Canadian industry use matrix. Each firm's real production capacity is conditional on inputs on hand, so policy also sees the resulting capacity gap. New orders use end-of-quarter cash alongside established domestic loans and order rules. The foreign cash rule uses receipts from both resident and firm imports when setting the next period’s replenishment target. The module does not jointly optimize those contracts with foreign orders. Firms with no cash and inventory can lose output, then order less in the next quarter. A successor acquires the inherited estate under the standard liquidation rule, which does not value intermediate stock separately. These design choices warrant separate tests before interpreting the experiments as historical estimates of Canada.

## Reproduce

From the repository root, pass the fourteen [PR #19 archives](../fiscal/reproduction.md) in their documented order. Keep fiscal-use-inputs beside fiscal-inputs, for the training end-use proxies. Create a separate private archive containing the inventory capture. Use Python 3.11 or later.

    python -B -m studies.fit.rolling.production_data /private/archive/inventories --capture
    python -B -m unittest studies.fit.rolling.test_production -v
    python -B -m studies.fit.rolling.production_replay path1 … path14 /private/archive --worlds 32 --jobs 3

These controls hold inherited government bonds and the grant formula at the PR #19 gross opening scale, even though measured GDP deducts imported input use. Their opening ratios therefore differ. The [joint refit](README.md#what-happened-after-recalibration) also rebases bonds and grants after subtracting market input use.

The comparison reuses the PR #19 law-specific fit, verifies its training fingerprint and uses common random histories across cases. Reports omit estimates when a group contains an interrupted history. Individual paths and raw captures stay in the supplied archive. These are fixed-parameter sensitivities using the original conditional Canadian setting, including revised inputs. Estimates score 2015 Q1 through 2019 Q3 against first-release outcome series already used by PR #19. Stock and inventory evidence uses the newer independent capture. The simulated paths provide Monte Carlo precision on model responses conditional on these historical inputs.


## Results using the PR #19 fit

The 384 attempted histories all completed. Each estimate below averages 32 matched histories under the uniform shock law. The downturn law gave the same qualitative results. The Canada row uses the first-release outcome series for growth and inflation. Its inventory values come from the separate revised capture.

| Experiment | Quarterly consumption growth, % | Quarterly GDP growth, % | Gap, points | Four-quarter inflation, % | GDP path RMSE, points | Mean inventory contribution, points |
|---|---:|---:|---:|---:|---:|---:|
| Canada | 0.540 | 0.422 | +0.118 | 1.652 | | +0.002 |
| PR #19 | 0.541 | 0.687 | -0.146 | 0.939 | 0.693 | +0.163 |
| Faster finished inventory adjustment | 0.572 | 0.642 | -0.070 | 2.100 | 0.718 | +0.092 |
| Funded business imports | 0.536 | 0.493 | +0.043 | 0.486 | 1.343 | -0.033 |
| Funded business imports without input price feedback | 0.595 | 0.468 | +0.127 | 2.058 | 1.365 | -0.059 |
| Faster adjustment for both stocks | 0.694 | 0.566 | +0.128 | 0.631 | 2.172 | -0.126 |
| Lower imported input intensity | 0.614 | 0.531 | +0.082 | 1.410 | 0.932 | -0.058 |

The stronger finished-goods correction reduced the end stock from 3.12 to 1.74 quarters of market production. Its average inventory contribution remained high. The full business case narrowed the mean GDP–consumption gap but worsened the GDP path error. Inventory contributions became more volatile. Their average within-history standard deviation was 2.33 points against 1.73 in PR #19 and 0.43 in Canada. A favourable average can hide cancellation of large positive and negative quarterly errors.

In the funded business case, firms paid for foreign orders equal to 10.60% of GDP and installed imported equipment equal to 0.24%. The original cash-allocation proxy attributed 5.29% of GDP to imported equipment. That estimate covers more products than the current installation rule. The model acquired every requested intermediate lot in the comparison window. Aggregate imports dropped from 35.04% to 26.23% of GDP as household import demand was reduced. The lower-intensity case fit the inflation mean more closely while reducing imports further, to 21.19%. Neither reproduces the Canadian composition of trade. Additional evidence on imported equipment by industry and pre-existing purchase commitments would help constrain the experiment.

With total domestic and imported installations, business structures and equipment per worker fell 22.39% between 2014 and 2016. Canada fell 23.25% and the paired PR #19 case fell 5.76%. Total fixed investment per worker still fell only 4.26%, against 10.84% in Canada. The intervention changes domestic production, purchases and funding together, so this result cannot identify the contribution of imported equipment alone.

The funded case's mean first-quarter GDP growth was +0.598%, against +0.560% in PR #19. Without a comparable opening valuation, the same simulation would post an artificial drop of about 10%. The opening adjustment is an imputation using the model’s input intensity and the inherited output, not a new historical estimate.

[Aggregate estimates](production-report.json) include paired effects and path errors for both shock laws. A separate calculation reproduced the means and paired differences from the private path archive. The production unit tests cover cash conservation, stock timing, equipment, official sample bounds, chained volume, the lagged cost signal, opening value added, and the two sources of foreign import receipts. The 49 fiscal regression tests also pass.
