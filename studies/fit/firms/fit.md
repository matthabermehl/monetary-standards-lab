# Fitting and reproducing the firms study

Use the [reference environment and prior source captures](../network/README.md#reproduction). Prepare the same five external input directories and choose new output paths outside the checkout. All commands below run offline.

```sh
python3 -B -m unittest discover -s studies/fit/firms -t . -v
python3 -B -m studies.fit.firms.stress
python3 -B -m studies.fit.firms.fit "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/firm-search" --jobs 2 > "$scratch/firm-calibration.json"
python3 -B -m studies.fit.firms "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/firm-worlds.jsonl" --jobs 2 \
  --calibration "$scratch/firm-calibration.json" > "$scratch/firm-report.json"
```

Omit the fit and `--calibration` to reproduce the committed settings. Keep full candidate archives, individual histories and raw captures outside Git. The [calibration](calibration.json) records parameters, design, source fingerprints, selection status and profiles. A search with no complete candidate retains its failures and cannot proceed to replay.

## Calendar and calibration

Only fiat enters the optimizer. Fit 67 quarterly consumption and GDP growth rates, the gap between them and 64 four-quarter CPI changes through 2013 Q4. Each series contributes a mean and a sample standard deviation. Require absolute discrepancies no larger than 0.20 percentage points and simulation standard errors no larger than 0.10 points. Keep the prior four bounds, three starts, alternate consumption weights and profiles for each innovation law. Study 1 searches worlds 81001–81032 and checks 81033–81064. Among settings passing both batches take the lowest equal-domain search loss. If none passes, retain the minimum search loss for diagnosis.

Use 128 new training worlds beginning at 82001 for the primary model, then 128 study 2 worlds beginning at 83001 per development scenario. Simulate from 1997 Q1 through 2019 Q3. The year 2014 bridges training and development. Compare 19 quarterly observations from 2015 Q1 onward. The data were revised and the episode previously examined. The inherited archive reader verifies an unused revised series through 2019 Q4. That quarter never enters the optimizer or scores. The pandemic and later evaluation windows remain closed.

## Reading the report

- `specifications[law][case]` gives the [report](report.json) cells. The primary `firms` case has training checks and residuals. Development cells provide means, simulation standard errors, empirical quantiles, dated trajectory errors and paired differences. Estimates condition on the chosen parameter vector and shared history. Sampling, model and parameter uncertainty are outside these intervals.
- `paired` subtracts each named scenario from the primary firms run. For network scenarios ending in `_common_prior`, the baseline is the firms common-prior run. The `network` cases use the prior calibration. The `network_same_parameters` cases use the new calibration. The `single_return` and `keep_waiting` controls use the [project rules](projects.md#paired-checks). The common prior sets the fixed-base anchor to the fiat value of +2 percent throughout. In `first_year` the arms start with their respective anchors and all use +2 percent from transition five. In `episode_waiting` indefinite waiting applies only in 2015 and 2016. All endogenous feedback remains active.
- The 2015–16 episode sums eight quarters. `denied` reports the project authorization limit, `cash_shortfall` reports post-payroll purchasing limits and `unfilled` reports insufficient goods, all in physical lots. `collateral_shortfall` and `bank_shortfall` measure unavailable working capital in nominal ticks. Their frequencies indicate at least one positive cut within the episode. Lower debt targets with excess principal do not count as refusals. Payroll, external supplier receipts, losses and bank equity are nominal. A change in the price level affects their purchasing power.
- `defaults` counts new failures during 2015–16. `defaults_all_quarters` spans all 90 transitions. The two loss measures cover the same windows. Proposals, expiries and cancellations also have both time windows. A terminal funding failure is logged separately. It withholds the affected cell and its comparisons. Only completed quarters have ledger entries. Undefined percentage changes from a zero base have no value, and each statistic reports its contributing count.
- Annual national investment divides total physical investment by mean employment in that year. The simulation uses lagged employment, while observed totals use same-quarter employment. The [prior comparison](../network/README.md#locating-the-error) quantifies this difference. Industry changes use annual totals without employment division. Compute percentage changes within worlds before averaging.

Adapted from Statistics Canada [Table 36-10-0096-01](https://doi.org/10.25318/3610009601-eng), retrieved December 30, 2026 UTC, and the [growth vintages](../canada/README.md), [consumer prices](../cpi/README.md), [labour and productivity inputs](../labour/README.md) and [investment series](../network/history.md) described in the earlier studies. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). WTI input from the U.S. Energy Information Administration via [FRED](https://fred.stlouisfed.org/series/MCOILWTICO), as [documented here](../investment/oil.md).
