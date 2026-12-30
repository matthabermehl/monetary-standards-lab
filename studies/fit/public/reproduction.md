# Reproduce the Canadian public economy study

Use the repository's Python environment from its root. The first twelve inputs match the [housing data preparation steps](../housing/methods.md). The new final input holds [government](sources.md) and [trade](trade.md) caches. Supply the earlier housing directory as `$new`. Keep all caches, detailed proposals and world files outside Git. The first two acquisition commands require publisher access and new destination directories. Omit those two commands when replaying archived files.

```sh
public="$scratch/public-inputs"
python3 -B -m studies.fit.public.sources "$public/government" --capture --split training --split retrospective
python3 -B -m studies.fit.public.trade_data "$public/trade"
python3 -B -m studies.fit.public.sources "$public/government" --split training --split retrospective
python3 -B -m studies.fit.public.trade_data "$public/trade" --offline
python3 -B -m unittest discover -s studies/fit/public -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$scratch/continuity" "$scratch/formation" \
  "$scratch/transition" "$new" "$public"
python3 -B -m studies.fit.public.fit "$@" "$scratch/public-search" --jobs 8 \
  > "$scratch/public-calibration.json"
python3 -B -m studies.fit.public.replay "$@" "$scratch/public-paths" --jobs 8 \
  --calibration "$scratch/public-calibration.json" > "$scratch/public-report.json"
```

The two output directories must be new. Reproduction requires the same source vintages. The integrated loaders check caller-supplied archives. A new download can contain historical revisions. Input signatures in the [calibration](calibration.json) and [replay](report.json) cover normalized study inputs, including fitted rules. Raw capture hashes remain with the archives. The report hashes canonical JSON before formatting.

## Opening and decisions

An eight-quarter prehistory supplies existing firms, contracts and cash. At the first 1997 observation the public ledger takes over inherited public stocks, removes pooled government intentions and reclassifies part of pooled investment. The split withdraws non-procurement public purchases from each firm's production and sales by equal amounts, preserving that firm's inventory change. Market capacity and the wage normalization adjust at the split. The earlier settled financial records and pooled installation details remain prehistory. No additional income is paid on the opening observation. Government payroll, operating inputs and transfers use the [1997 anchors](services.md). The inherited public stock determines opening wear, so the resulting public shares can depart from the anchors.

The market proxy starts with 82.62% of normalized hours and 81.27% of jobs. It follows the previous quarter's business hours and job indices. The public staffing caps use government hours and jobs from two reference years earlier, anchored to 1997 until later years become available. Investment per worker uses the current calendar year's average employed persons, including public workers. The [annual efficiency contribution](../renewal/measurement.md) retains its two-year lag. Canadian export outcomes no longer drive ongoing orders in the new study. The housing predecessor retains its original export input for the comparison.

The current quarter's interest rule and expectations use completed observations. During the initial splice the pooled price history supplies missing lags. The [chain Fisher calculation](volume.md) supplies the consumer price change for the subsequent belief update and the business volume change for subsequent project decisions. Annual opening shares and training averages would have been unavailable in real time.

## Selection rule

The 48 settings cross quarterly supplementary efficiency drift (0, 0.2, 0.4 or 0.6%), wage response (0.5, 1 or 1.5), repricing (0.35 or 0.65) and two joint innovation scales for technology, demand and cost, (0.00075, 0, 0.002) and (0.003, 0.002, 0.005). The wage parameter adjusts the pass-through of the efficiency-growth term in the inherited wage rule. The selected 0.4% drift is additional to the historical productivity inputs.

For each law, 32 worlds numbered 151001–151032 evaluate each candidate on 67 quarterly and 64 annual changes through 2013 Q4. Rank complete candidates by the sum of four domain losses and two auxiliary losses. Each domain averages the squared mean and standard-deviation errors after division by 0.20 points. The auxiliary annual means for business productivity and real hourly pay each use a 0.50 point scale. Those terms influence rank only. A qualifying candidate must meet the original eight absolute residual limits of 0.20 points and Monte Carlo standard error limits of 0.10 points. Give qualifying candidates priority, then choose the lowest score. If none qualifies, retain the best complete diagnostic. Recheck that candidate only on 151033–151064. Reject a simulation failure without averaging survivors.

Recheck on 128 fresh training histories per law (152001–152128). For development use 153001–153128 under a separate random study address. Each specification follows the same innovations within a law. Development uses 2014 as a bridge for the first-release 2015 Q1–2019 Q3 comparison, and as the starting year of the separate revised investment comparison. All supplementary controls use fixed settings. The 18 development cases per law include only fiat. `pr17` uses the earlier fitted parameters, with its annual investment recalculated using contemporaneous employment. `no_later_drift` retains the training path and removes the extra drift starting in 2014. Border oil and FX controls act on the trade module only. The private oil control acts on the investment screen. The no-stabilizers case disables the lagged activity response of both tax and EI rules. The combined funding sensitivities are exploratory.

For each aggregate, `n` counts histories with a defined value. A missing base, failed history or incomplete pair cannot produce a reported survivor mean. Contrasts subtract the reference in the same world. Path errors use the average simulated trajectory against each dated observation. Simulation precision cannot resolve uncertainty about the behavioral assumptions.

## Verification

The two captures agreed on 3,400 normalized public observations and 773 trade observations. All 3,136 search and confirmation records agreed across two runs. All 4,864 fresh reference and control histories completed. The 3,584 common histories in the initial and extended experiment retained identical trajectories. Fiscal balance reporting was corrected to include remittances. We recomputed the 1,734 reported estimates including counts and uncertainty from the detailed histories. A clean checkout and second capture reproduced all 64 confirmation records and four draws per case, 152 fresh histories in total.

Independent AI reviews covered source timing, program rules, auction and accounting identities, price feedback, selection and replay. These checks identified opening inventory duplication, a consumer price mismatch, missing remittances in the reported balance and a risk of counting repeated appropriations as new spending. Regression tests exercise those corrections. These are internal checks. External economic validation remains open.
