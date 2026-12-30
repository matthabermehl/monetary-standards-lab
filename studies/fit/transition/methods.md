# Reproducing the Canadian transition study

The [study plan](../../../docs/exec-plans/completed/canada-transition.md) records the hypotheses and scoring rule before search. The earlier Canadian results motivated these changes, so this is retrospective development. Evaluation and pandemic outcomes remain excluded.

## From the opening balance to a quarterly close

1. Allocate existing deposits using the [corporate payroll bridge](finance.md). Reconstruct opening invoices, facilities, restricted savings, five installed stocks and an offsetting mortgage fund. The new corporate coverage ratios set starting cash. The [earlier balance-sheet profiles](../adaptive/finance.md) still govern subsequent financing. Deposit classifications cannot supply missing assets.
2. Operate the [eight-quarter history](../formation/methods.md#reconstruct-the-operating-history) before scoring. In 1995–96 the wage follows observed payroll per hour and new category purchases follow opening shares. Depreciation, secondary purchases of estates, household payments and supplier qualification operate throughout. Settle the inherited issuer advance at the monetary split. Carry all other financial and physical stocks and the sales, outage and arrears histories forward.
3. Observe inventories and unused capacity at the prior close. A [successor](entry.md) can then pay in equity and acquire the surviving estate. The bank writes no new loan for that purchase. Cash invested in equity is illiquid. The investor retains the existing model's dividend rights. No acquisition or secondhand plant enters GDP. Past spreads price coupons already due. Recovered bank capital affects subsequent financing.
4. Quote wages and prices, plan production and collect trade claims after reserving senior bank service. Use [wear by buyer and category](capital.md) for both project replacement and physical depletion. Preserve the earlier expansion and replacement restrictions. An idle site still loses capital. The production function, collateral and estate calculations use the sum of the five stocks. This assumes a common price and substitutability in production, including residential and public capital.
5. Before final underwriting, apply the [temporary routing rule](network.md) to project approvals. Both underwriting and clearing see the same matrix and usable opening stock. The gross production ledger satisfies `output = household + public + installations + change in inventory + setup`. Setup goods are intermediate inputs. Subtract setup from both quarters' gross output when calculating Fisher GDP growth. The inherited `Y_log_fisher` term therefore includes the adjustment from gross to net production. Record diverted intentions, remaining blocked intentions and actual unfilled orders separately.
6. Pay wages, settle shipments, collect tax and release maturing deposits. Service the [legacy mortgage pool](household.md) from accessible cash before orders. Only interest enters demand as income. Returned principal changes liquid wealth. After purchases and dividends, savings renewal uses net cash flows. Mortgage assets, claims and principal arrears carry forward. The housing mark values the same installed residential stock. Adding it again to economy-wide wealth would double count it.
7. Record sales, receipts, failures, installations, newly unpaid maintenance and savings. Forecast errors feed back to subsequent decisions. The [price experiment](prices.md) uses observations available before each quote. Its fitted projection freezes after the 67th training transition. The structural adjustment is algebraically equivalent to reducing the direct coefficient on the signed utilization gap from .025 to .010 while retaining the original raw inventory term. It need not identify the amount of overlap in a constrained or rapidly changing economy.

## Comparisons

Within each case all three monetary arms use the same prior operating history, behavior, finance, project timing and physical resolution. Fiat permits issuer advances and follows a policy rate. Bitcoin uses a fixed settlement base. The neutral fixed-base label undergoes an independent run and must reproduce Bitcoin exactly, including failures. The +2% fiat and −2% Bitcoin beliefs remain anchors after initialization. Changes in bank loans relative to reserves affect expectations. This proxy does not measure unmined bitcoin. Monetary labels never enter the selection score.

| Case | Change relative to `transition` |
|---|---|
| `transition` | Matched cash, switching and entry, structural price adjustment, five wear rates and a legacy mortgage pool |
| `formation` | Previous model and its archived selection, on the new shocks |
| `formation_same_parameters` | Previous model with the new fiat parameters |
| `inherited_context` | Disable all changes in the new engine and require the same results as `formation_same_parameters` |
| `prior_cash`, `payroll_cash`, `inherited_cash` | Restore the previous revenue rule, its broader payroll alternative or the inherited deposit allocation |
| `no_switching`, `no_entry`, `no_recovery` | Remove temporary switching, reopening or both |
| `revenue_network`, `revenue_switching`, `revenue_entry` | Apply the old revenue opening with neither recovery mechanism, switching alone or entry alone |
| `revenue_quarter_buffer` | Keep both recovery mechanisms at the old opening but protect three months of spending |
| `raw_prices`, `slack_only`, `inventory_only`, `orthogonal` | Restore the original wage response, retain one signal or use a projection from preceding quotes |
| `common_capital` | Apply 2% quarterly depreciation to all five stocks and reproduce the previous per-buyer wear totals |
| `no_mortgage` | Remove the fund and its household cash transfers |
| `common_prior` | Start all arms with +2% beliefs and a persistent +2% anchor |

In a pilot the original three-month spending reserve exceeded accessible deposits at the affected sites' first eligible sale. The main experiment protects one month and retains the three-month alternative. Both assumptions were set before fitting. As an additional diagnostic during fitting, [seven deterministic openings](opening.py) test six combinations of two cash totals and allocation weights plus a sector-sales rule with its own total. That check uses no post-split data and does not select a calibration. The stock comparisons added during fitting also leave selection unchanged.

## Calibration and evaluation

Keep [the existing parameter bounds and search](../adaptive/methods.md#fit-and-calendars). Only fiat is fitted. The eight targets are the means and sample standard deviations of real household consumption growth, real GDP growth, consumption growth less GDP growth, and four-quarter CPI inflation. Training covers 67 quarterly changes and 64 annual CPI changes through 2013 Q4. Use study 1 worlds 131001–131032 for search and 131033–131064 for confirmation. Every absolute target residual must be at most 0.20 percentage points and every Monte Carlo standard error at most 0.10 in both batches. Select by equal-domain search loss among joint passes. If none passes, retain the best complete search result for diagnosis. Report both statuses. The confirmation status alone does not establish admission.

Use fresh study 1 worlds 132001–132128 for `transition`, both formation comparisons, `prior_cash` and `raw_prices`. Compare the [five stocks](capital.md) with their own training-period dynamics. The median mortgage and housing coverage comparisons use 68 quarterly balances over same-quarter purchases. Stock and household comparisons share data with the rule estimates. They do not enter the eight targets.

For all 21 cases, use study 2 worlds 133001–133128 through 2019 Q3. Score 19 quarterly changes from 2015 Q1. Dated errors compare the mean simulated path at each date with the first-release Canadian growth and CPI reference. Real fixed investment per worker compares total installed lots divided by lagged workers with [broad real gross fixed capital formation per worker](../continuity/assets.md). Extraction and business categories have narrower scopes. Use `unfilled / (installed + unfilled)` for the unfilled share of funded orders, excluding purchases already refused. The `pre_` and `post_` transfer totals cover the run-in and the entire simulation after the split, respectively. Unprefixed transfer totals cover the scored window.

The per-world archive retains failure times and partial trajectories. Aggregation requires a complete arm. A matched contrast requires all worlds in both arms. A zero starting level leaves a percentage change undefined. Each statistic reports its own count. Paired controls subtract the full transition result on identical draws. The uncertainty measures describe the simulation at selected settings. They exclude measurement, specification and selection uncertainty.

## Training volatility follow-up

The [volatility diagnostic](volatility.py) was added after the uniform calibration failed. It uses the selected settings, the full 67 changes in the fresh fiat training histories and the identical growth definition. It never changes the selection or acceptance rule. If any path fails, withhold that summary.

- Average the growth paths at each date. The average within-path variance equals the variance of this common path plus the average within-path variance of each deviation from it. Shared historical inputs, fixed initial conditions and feedback can all contribute to the common path. The common share alone does not identify which input matters.
- Split each change in real purchases into changes for each household group divided by the opening total. Their sample covariances with aggregate growth sum to its variance. Count the quarters where the lower-income group ends with accessible cash below one lot.
- In a separate decomposition, the two unrounded orders carry over 84% and 88% of previous quantities, respectively. Both scale those amounts with aggregate hours growth and efficiency growth. Measure the direct change from this scaling in percentage points of real consumption growth. Split the product of the two growth rates equally. Divide the sum of the two mean covariances with aggregate growth by its mean sample variance. This is a signed accounting share, including covariation with limits and all other responses. It is not a causal estimate. The group and input decompositions overlap.
- As diagnostics, turn off random innovations and repeat with no mortgage or with constant compound growth of hours, efficiency or both. Each constant growth path preserves its observed endpoints using the complete training calendar. This is a retrospective input replacement throughout supply and demand. It is unsuitable as information for a real-time decision rule. These five paths per law remain separate from all scores.

## Commands

Prepare the first ten external directories using the [formation instructions](../formation/methods.md). Use a new external directory for each capture and archive. The two Canadian sources with an offline option validate their response fingerprints. The archived finance tables report their hashes, which the replay compares with the calibration.

```sh
umask 077
new="$scratch/transition"
python3 -B -m studies.fit.transition.finance capture "$new/finance"
python3 -B -m studies.fit.transition.capital "$new/capital"
python3 -B -m studies.fit.transition.household "$new/household" "$scratch/continuity/savings"
python3 -B -m unittest discover -s studies/fit/transition -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$scratch/continuity" "$scratch/formation" "$new"
python3 -B -m studies.fit.transition.fit "$@" "$scratch/transition-search" --jobs 6 \
  > "$scratch/transition-calibration.json"
python3 -B -m studies.fit.transition "$@" "$scratch/transition-worlds.jsonl" --jobs 5 \
  --calibration "$scratch/transition-calibration.json" > "$scratch/transition-report.json"
python3 -B -m studies.fit.transition.volatility "$@" "$scratch/transition-calibration.json" \
  > "$scratch/transition-volatility.json"
```

Omit the search and `--calibration` to replay the published settings. Keep captures, individual search results, and per-world logs outside Git. [Canadian source details](finance.md) · [Source and numerical reviews](../../../docs/REVIEWS.md)
