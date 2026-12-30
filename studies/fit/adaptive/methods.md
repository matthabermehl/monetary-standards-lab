# Design and reproducibility

The [original plan](../../../docs/exec-plans/completed/canada-adaptive.md) predates fitting. The best candidate from a failed search is useful for diagnosing the model. It cannot establish a historical fit, a forecast or a welfare ranking.

## How the quarter works

1. Open two firms in each of five industries with the same economy-wide inventory and capital as [the prior model](../firms/README.md). Large and small plants have weights 4 and 1. Allocate capacity in proportion to initial sales and scale it by effective hours to the power 0.75 and own capital to the power 0.25. A closed business retains its physical estate, which depreciates and cannot supply goods.
2. Use [Canadian corporate accounts](finance.md) to set industry cash and borrowing relative to external sales. Exclude self-supply. At opening split cash 7 to 1 and borrowing 3 to 1. The bank holds reserves equal to one quarter of loans rounded up. Households hold the residual deposits (loans less firm cash), split 40/60. These assumptions infer household liquidity from business finance. Canada’s household balance sheets have yet to be modeled.
3. Start [expectations](beliefs.md) at +2% in fiat and −2% under a fixed reserve stock. The same agents, behavioral equations and information apply to each arm. Banks, wage setters and households respond to financing and prices. A fixed stock constrains settlement reserves. Commercial bank deposits still change as loans are issued and repaid. The fixed-stock interest rule responds to deposits per reserve unit. The expectations pressure term uses loans per reserve unit. Neither is a countdown to a coin cap. Fiat retains the prior policy rule and collateralized advances.
4. Plan output from opening capacity, sales and inventories. Set term demand relative to prior external sales at today’s quote, applying the industry borrowing ratio and a size adjustment of 0.9375 for large and 1.25 for small. Estimated operating earnings use the industry’s training margin. New term financing must cover projected quarterly interest at half the historical coverage ratio or one, whichever is higher. The coverage test uses a projected rate. Actual service uses the exact [contractual coupon](../growing/model.py). Cash targets use factors 1.09375 and 0.625. Firm-level adjustments are illustrative. There is no estimate of the true joint distribution.
5. [Service existing debt](../firms/bank.md) before issuing new credit. A missed coupon or principal payment closes the firm and charges the loss to the bank. A projected coverage cut cannot force repayment beyond scheduled amortization. An operating line can fund planned payroll and the previous external investment bill, after available cash and term funding. Combined new lending faces a ceiling of half the value of plant plus lagged sales, with an oil haircut on extraction capital, and the prior bank-wide capital and reserve limits. Existing debt can remain above the ceiling. This contract can ration a recovery when last quarter’s bill was low.
6. Apply the [return screen](../firms/projects.md), then the buyer’s capital and sales limits. Pay wages and clear [supplier orders](market.md) before final purchases. After final collections, reserve the operating line and distribute 35% of positive liquidity above the cash target. This can include unused term borrowing. It is a payout rule on balances. The high-income household can spend that distribution next quarter. The payout target uses the same rounded behavioral arithmetic as wages. Exact integer ticks settle. Repay the operating line from collections and unwind excess issuer advances. A same-quarter line pays no coupon. Unpaid amounts remain debt with interest and amortization due next quarter. There is no guarantee of continuation.
7. Verify every cash, goods, project, capital, loan, deposit, reserve and equity balance. Learn from the realized change in the consumer price, after removing the goods-to-consumption conversion factor. A terminal funding error preserves the prefix and failure reason. A failed arm suppresses the cell’s comparisons even when another arm completes. Percentage growth from a zero base is undefined and has a separate observation count.

## External conditions and common controls

[Real exports, CAD per USD and equipment prices](trade.md) enter plans with at least a one-quarter reference lag. The export multiplier is `exp(s × (g − m) / 4)`, where `g` is trailing four-quarter log export growth and `s` and `m` are the 1997 Q1–2013 Q4 mean nominal export share and mean log growth. We apply the same elasticity to all industries. Equipment multiplies a buyer’s proposal by `exp(−w × Δlog(relative deflator))`. The weight `w` is the share of supplier orders directed to manufacturing. The deflator covers all machinery and equipment investment. Neither identifies an import-only effect.

Translate USD WTI with the historical CAD/USD series before constructing lagged four-quarter geometric prices. We hold the prior USD slope fixed when changing units to isolate the currency input. Extraction responds to the change in that smoothed price and its year-over-year fall affects collateral. Exports and oil can overlap. These inputs influence investment plans and collateral. They do not create cash receipts, a trade balance, an endogenous exchange rate or an observed Bitcoin price. The [Bank of Canada’s discussion of export adjustment](https://www.bankofcanada.ca/2016/11/wood-wheat-wheels-web-historical-pivots/) motivates studying these channels.

`F`, `B` and the relabeled fixed stock `K` use identical draws, sources and code. We compare the full histories of B and K for exact equality. Only fiat is fitted. Each [scenario](replay.py) holds that parameter vector fixed except the frozen five-firm benchmark.

- `common_prior` starts both at +2%. `static` restores the earlier fixed anchor weight.
- `unmeasured` substitutes 1.2 quarters of cash and two of borrowing for the measured profiles and removes the coverage test. It also changes initial household deposits and bank reserves.
- `proportional` preserves the 4-to-1 size ratio and opening shipment matrix. It equalizes funding ratios within industries and routes future demand by size. This bundles two changes.
- `no_exports`, `no_fx` and `no_equipment` remove each new external signal separately. `no_external` removes all three. All retain the original oil mechanism.
- `firms` uses the original five-company model at its own fitted settings. `firms_same_parameters` runs that model with the newly selected settings. Differences between scenarios compare the same world IDs. `B_minus_F` compares monetary rules within a scenario. No sign implies a welfare judgment.

## Fit and calendars

The search uses 67 consumption and GDP growth observations ending 2013 Q4 and 64 annual CPI changes. It scores means and sample standard deviations for consumption, GDP, their difference and inflation. Each must fall within 0.20 percentage points, with Monte Carlo standard error at most 0.10 points. We retain the prior parameter bounds, three starts, alternative consumption weights, profiles and both shock distributions. Study 1 uses worlds 91001–91032 for search and 91033–91064 for recheck. Among dual passes choose minimum equal-domain search loss. In their absence retain the best complete search result and disclose rejection. Recheck loss never selects the diagnostic.

Use 128 additional training paths starting at 92001. Study 2 uses worlds 93001–93128, simulating from 1997 Q1 and scoring 2015 Q1–2019 Q3 against dated releases. This is a retrospective exercise. The earlier [conversion assumption](../growing/README.md#what-changed-in-the-economy) of 0.305% per quarter used observations through 2014 Q3. Hence 2014 is a bridge with some information already used in model design. Revised historical covariates include annual productivity with a two-year reference lag. Source validation may read additional bundled rows. No 2019 Q4 outcome, pandemic or evaluation observation is used in scoring. The 19 overlapping annual inflation rates share observations. Uncertainty describes simulation variation at the chosen settings only.

The [accounting breakdown](attribution.py) uses 100 times log changes. Output splits into hours, efficiency, plant capital and mix (including exits), utilization and the Fisher volume adjustment. The consumption gap splits into changes in household purchase share, conversion and the offsetting Fisher term. For CPI we add unit cost, slack, inventory and then price shocks and rounding to the forecast in that order, summing four quarters before averaging dates. This sequential attribution is order dependent. For investment per worker, multiply each industry’s change in annual levels divided by the initial national total by the initial-to-final employment ratio. Add the corresponding percentage change in inverse employment. No sector growth denominator is needed.

## Reproduce

Prepare the [prior inputs and environment](../network/README.md#reproduction). Use new output paths outside Git. Only the first three commands require network access.

```sh
python3 -B -m studies.fit.adaptive.finance "$scratch/adaptive/finance"
python3 -B -m studies.fit.adaptive.trade "$scratch/adaptive/trade"
python3 -B -m studies.fit.adaptive.insolvency "$scratch/adaptive/insolvency"
python3 -B -m unittest discover -s studies/fit/adaptive -t . -v
python3 -B -m studies.fit.adaptive.fit "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/adaptive-search" \
  --jobs 4 > "$scratch/adaptive-calibration.json"
python3 -B -m studies.fit.adaptive "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/adaptive-worlds.jsonl" \
  --jobs 4 --calibration "$scratch/adaptive-calibration.json" > "$scratch/adaptive-report.json"
```

Use `--offline` with each capture command to check it. Omit the fit and the `--calibration` argument to replay the committed calibration with matching inputs. Keep raw data, candidate archives and per-world records outside the checkout. Revised source files can change. Compare their fingerprints before treating any discrepancy as a simulation error.

Adapted from Statistics Canada [corporate statements](finance.md), [national accounts and exchange rates](trade.md), [investment](../network/history.md), [productivity](../labour/README.md), [growth releases](../canada/README.md) and [consumer prices](../cpi/README.md), with the [business insolvency rates](insolvency.md) as context. The new sources were retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. See the [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) and the [WTI source note](../investment/oil.md).
