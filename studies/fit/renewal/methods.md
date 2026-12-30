# Comparing project renewal and operating credit

The [study plan](../../../docs/exec-plans/completed/canada-renewal.md) predates fitting. This study continues the [ten-firm Canadian model](../adaptive/methods.md). The published code and inputs for every earlier experiment remain in place.

## Four changes

1. **Investment planning.** Each company keeps a separate ledger of physical wear. Replacement can resume even after a quarter without purchases. Four groups of projects have different returns, deadlines and costs of abandoning preparation. The planned expansion share gives 75% weight to the last **plan** and 25% to the firm's share of supply growth times the target capital ratio. Corrections for the capital shortfall, financing costs, oil, export demand and equipment costs follow. The stock correction adds unreplaced wear back to the stock for planning expansion, so that the same loss cannot create two replacement orders. The actual stock still falls. Only delivered goods become capital. See [project decisions and delivery](projects.md).
2. **Operating finance.** The bank prices a tentative term loan. After firms choose projects, the bank sees approved external invoices and payroll. It tests repayment against half the sum of last quarter's final sales and indicative orders with independent cash backing, capped by goods availability. The final spread can exceed the indicative quote. Current invoices can go unpaid, requested credit can be refused, and projected receipts can fail. The bank settles once. Production compares the exact rounded payroll against cash, so rounding cannot cost a fully funded firm its last lot. The older lending control retains its original rounding, sizing and distribution rules. Treat it as a comparison of the whole lending package. See [underwriting and repayment](underwriting.md).
3. **Beliefs.** For the last closed quarter let `p = loans / (4 × reserves) − 1`. The new forecast responds to the change in `p`, starting with zero change. A rise of 0.10 cuts the annual forecast by 1.76 percentage points once, before clipping. Holding `p` there has no further direct effect. The old level rule repeats the adjustment every quarter. The third rule suppresses it. All three retain [learning from past inflation](../adaptive/beliefs.md). Prior beliefs begin at +2% for fiat and −2% for Bitcoin. The common-prior check starts both at +2%. Credit, prices and demand can feed back into beliefs in every case. This reserve signal measures bank lending relative to settlement capacity. It does not track remaining bitcoin issuance.
4. **Measurement.** The [conversion estimate](measurement.md) uses 67 changes ending in 2013 Q4. The base case uses a two-year lag for the annual productivity contribution. One control shortens that to a year. Both use revised observations. The [household input](household.md) is the median of 68 quarterly ratios of personal chequable balances to spending. Multiplying 0.623819 by the assumed 58% spending share gives a liquid balance target worth 36.18% of quarterly potential output. Its 40/60 split and the response to deviations are assumptions. The earlier target was 80%. Opening deposits in both cases are still the residual implied by the firm and bank balance sheets. This test changes desired balances only.

Fiat (F), Bitcoin with fixed settlement reserves (B), and a relabelled fixed-stock twin (K) use identical agents, firm detail, shocks, information, prices, loan assessment and settlement. The policy rate rule, access to issuer advances and initial inflation beliefs distinguish F from B. Bank deposits can expand and contract in all three. No arm gets a separate calibration. The engine checks exact B/K agreement before summarizing.

## Comparisons and denominators

The 12 scenarios in [the replay](replay.py) include the full design, the common prior, the previous projects and lending separately and together, level and zero reserve effects, the earlier cash target, a one-year productivity lag, the previous conversion estimate, and the earlier model with both its own and the new settings. The previous conversion estimate used observations through 2014 Q3. Comparisons using it retain that limitation. `adaptive_same_parameters` includes the new conversion and its implied labour path. `legacy_both` keeps the new expectations and cash target.

Fit fiat means and sample standard deviations of consumption growth, real GDP growth, their difference and four-quarter inflation. There are 67 quarterly growth observations and 64 inflation observations through 2013 Q4. Preserve the [search design](../adaptive/methods.md#fit-and-calendars), including three starts and two domain weightings. Study 1 uses 101001–101032 for search and 101033–101064 for recheck. All eight errors must be within 0.20 percentage points, each with Monte Carlo standard error at most 0.10 points, in both batches. Rank passing settings by equal-domain search loss. If none qualifies, retain the best complete search candidate solely for diagnosis. Use `admissible` for the dual-pass count. The inherited `recheck_status` refers to the second batch alone.

Repeat the training comparison on 128 fresh worlds starting at 102001 for the full design and both earlier-model benchmarks. For all scenarios, study 2 uses a further 128 worlds from 103001. Simulate from 1997 Q1 through 2019 Q3. Score the 19 quarters starting in 2015 Q1 using first-release growth and overlapping four-quarter CPI rates. These years informed earlier design work. This is retrospective development evidence. No evaluation or pandemic outcomes enter the scores. Monte Carlo errors describe simulation variation conditional on the settings.

Within a scenario, `B_minus_F` uses the same shocks in each system. Cross-scenario differences subtract the full design from the named alternative in each monetary arm. A failed path retains its last state summary. Each standalone estimate and comparison requires all scheduled histories in the arms it uses. For percentage changes, report the eligible count when zero initial levels make growth undefined. Dividing the two all-world mean investment levels keeps zero-base histories in the calculation. The Canadian comparator covers real nonresidential investment per worker. The model's opening share was derived from a wider domestic expenditure basket.

The two contributions to the mean change in reserve pressure first change the loan balance at the earlier reserve stock, then change reserves at the updated loan balance. They sum to the change in the lagged ratio. That is an accounting split, independent of how the forecast uses the ratio. Average queue size counts surviving project intentions at each quarter end. The idle estate measure divides potential capacity in previously closed plants by capacity if every plant could operate with its remaining stock. It excludes plants that first default in the current quarter, matching when capacity is computed.

Zero-investment quarters are classified at the first stage with no remaining lots. A draw with unchanged external purchases can coincide with unmet demand under either lending rule. The `denied_prior_bill_share` field describes that coincidence only. The pre-repayment service forecast includes the entire line, even if it is later repaid. Align the first 18 forecasts with the next 18 actual bills and payments. Missed scheduled payments and losses on outstanding principal are distinct. See [the original accounting decomposition](../adaptive/methods.md#fit-and-calendars) for the order of log contributions.

## Reproduce

Prepare the first six input directories using [the prior instructions](../adaptive/methods.md#reproduce). Use fresh output paths outside the checkout. Only the first two commands below fetch data. Use the [share archive](../shares/README.md) if already captured.

```sh
python3 -B -m studies.fit.shares.nominal "$scratch/shares" --live
python3 -B -m studies.fit.renewal.household "$scratch/renewal/household"
python3 -B -m studies.fit.renewal.household "$scratch/renewal/household" --offline
python3 -B -m unittest discover -s studies/fit/renewal -t . -v
python3 -B -m studies.fit.renewal.fit "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" \
  "$scratch/renewal-search" --jobs 4 > "$scratch/renewal-calibration.json"
python3 -B -m studies.fit.renewal "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" \
  "$scratch/renewal-worlds.jsonl" --jobs 4 --calibration "$scratch/renewal-calibration.json" \
  > "$scratch/renewal-report.json"
```

To use the published fit, skip the optimizer and omit `--calibration`. Keep per-world records and the full search archive outside Git. The replay checks the input basis for both calibrations. Changed release fingerprints require investigation before interpreting differences.

Adapted from Statistics Canada [household and banking tables](household.md), [expenditure accounts](measurement.md), [business accounts, industry data, price and labour sources](../adaptive/methods.md#reproduce) and the [WTI series](../investment/oil.md). Household sources retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. See the [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
