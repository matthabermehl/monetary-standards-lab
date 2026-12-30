# Reproducing the Canadian formation study

The [plan](../../../docs/exec-plans/completed/canada-formation.md) distinguishes the main fit, the cash sensitivities added after the opening pilot and their additional training runs after the uniform search. This is retrospective model development. The exposure to the earlier Canadian comparisons precludes a fresh historical validation claim. Evaluation and pandemic observations are excluded.

## Reconstruct the operating history

Start ten modeled firms in five industries at the beginning of 1995 Q1. Use the [previous balance sheets and settlement rules](../continuity/methods.md) and scale total firm cash to the first nonfinancial corporate cash-to-revenue observation. The sales denominator excludes internal deliveries. Preserve the industry allocation, within-industry cash split, loan balances and total deposits. Household deposits move the opposite way. Apply the usual unpaid trade claims and term-deposit partition. The [opening trace](opening.md) compares other cash bases.

Apply each of the [eight Canadian activity readings](prehistory.md) to the following transition. Accumulate business hours from an index of one. Set the hourly wage growth factor to nominal payroll growth divided by hours growth, both expressed as gross factors. Actual payroll depends on financed production. Use gross business investment growth per hour in the demand multiplier. Add consumption growth per hour times the last purchases to the usual household order. Real GDP, archived CPI and the corporate accrual ratios remain diagnostic. They do not replace simulated production, prices or invoices.

The run-in uses the earlier project and survey rules under fiat, with no fitted growth drift or random shocks. The full model uses the new deposit rule during this stage. The activity observations stop at 1996 Q4. Sector financing profiles, productivity conversion and behavioral estimates still use retrospective training data, including periods after the opening. The result is a synthetic history. It cannot recover individual Canadian firms' transactions.

The eighth close is the 1997 Q1 baseline. It is counted once. Rescale the hourly wage and efficiency at this point to preserve their exposure at the new hours index. Rounding changes the hourly wage by at most half a tick. Keep the original plant capacity denominators and project ages. Carry inventories, defaults, outstanding invoices, servicing commitments, lines, unpaid wear, term maturities, price history and sales memory through the split. Use matching reserves to repay any fiat issuer advance immediately at par in all arms, before another coupon accrues. A funding failure during initialization is recorded separately from a scored failure.

Fiat begins with a +2% anchor. Bitcoin and the fixed-stock twin begin with −2%. These persist as anchors while learning restarts. The first forecast can already differ from its anchor because the bank's loan-to-reserve ratio has changed. The main signal is the change in loans divided by four times reserves, measured as the difference between the two ratios. This measures funding pressure. It has no input for expected coin issuance. Prices update beliefs, which feed back into wages, prices, spending and project decisions. See the [survey horizon](survey.md).

## Matched comparisons

All arms use the same firm, credit, capital, household and expectation machinery. Monetary rules determine access to reserves and the rate. The simulator checks Bitcoin against a relabelled fixed-stock twin in every run, including failures. These checks establish implementation symmetry. A historical Canadian fiat calibration cannot validate the fixed-stock counterfactual.

| Case | Change from `formation` at fixed parameters unless stated |
|---|---|
| `formation` | Shared run-in, [replacement and expansion](projects.md), [asset demand](assets.md), [term renewal](savings.md) and survey projection |
| `continuity` | Earlier engine with its own selected settings |
| `continuity_same_parameters` | Earlier engine at the new settings |
| `prior_opening` | Impose the previous start without any run-in, keeping the new post-opening rules |
| `payroll_cash`, `inherited_cash` | Keep the run-in and change the starting cash allocation using payroll coverage or the earlier firm balances |
| `prior_replacement`, `prior_expansion` | Restore either the old replacement schedule or the old supplier expansion rule |
| `prior_projects`, `prior_opening_projects` | Restore both of those project rules with or without the run-in. Asset demand remains active |
| `prior_assets` | Disable the five demand responses and omit category allocations |
| `prior_savings` | Restore the earlier classification and fresh-savings rule throughout, including prehistory |
| `prior_horizon_beliefs` | Transfer the survey weight directly to the next quarter |
| `extra_lag`, `omit_crisis` | Re-estimate on older CPI or omit six crisis interviews. The simulation still learns at each close |
| `pressure_level`, `no_pressure` | Use the level of bank pressure or omit the signal |
| `common_prior` | Use +2% for all initial beliefs and persistent anchors |
| `inherited_context` | Disable all six additions. Require agreement with `continuity_same_parameters` on shared metrics, dated trajectories and failures |
| `restored_shocks` | Use the earlier [renewal](../renewal/README.md) shock amplitudes at the new drift |

## What counts as a match?

Calibrate only fiat. The eight criteria cover means and sample standard deviations of quarterly real consumption growth, real GDP growth, their difference and overlapping four-quarter CPI inflation. Keep 67 growth observations and 64 annual CPI changes through 2013 Q4. Apply [the existing bounds](../adaptive/methods.md#fit-and-calendars), three starts and both weightings separately under each shock law. Use study 1 worlds 121001–121032 for search and 121033–121064 for confirmation. Every absolute error must be at most 0.20 percentage points and every Monte Carlo standard error at most 0.10 in both batches. The lowest equal-domain search loss among joint passes wins. Without a joint pass the best complete candidate remains a diagnostic. `admissible` counts joint passes. `recheck_status` describes the second batch only.

The fresh training run uses study 1 worlds 122001–122128 for the full design, both continuity comparisons and both cash alternatives. The first three GDP changes imply a minimum possible full sample standard deviation. Set all 64 remaining observations equal to the first three's mean and divide the first three squared deviations by 66 before taking the square root. The remaining 63 change diagnostic excludes the first four changes. Neither diagnostic changes a score. Compare medians of deposit stocks divided by same-quarter purchases over 68 training quarters or the 19 development quarters. Each coverage measure needs a positive denominator in every quarter. Term share uses household deposits as denominator.

Run all 20 cases through 2019 Q3 using study 2 worlds 123001–123128. Compare 19 quarterly changes from 2015 Q1 with Canadian first-release GDP and consumption growth and four-quarter CPI. Dated errors compare the cross-world mean path with each date's reading. The [investment denominator](../continuity/assets.md) is broad real gross fixed capital formation per worker in Canada. Model changes use installed lots per worker with the lagged worker path. Buyer-group counts use unscaled physical lots. Industry data cover a narrower nonresidential perimeter. Exposed suppliers are non-extractors with positive opening sales to extraction buyers. Category allocations conserve actual deliveries and share a single stock and price.

A zero starting level gives undefined percentage growth. Retain the eligible count and compare changes of average levels across all complete histories. A failed world suppresses its arm's aggregate and dependent comparisons. Other complete arms remain visible. The private archive retains partial outcomes and timing. Paired differences are scenario minus full formation on matched worlds. `distinct_gdp_paths` counts distinct 19-quarter GDP growth sequences. A scheduled repetition need not create a new economic trajectory. Intervals here describe Monte Carlo dispersion conditional on the selected settings.

## Reproduce

Prepare the first nine directories with the [continuity instructions](../continuity/methods.md#reproduce). From the repo root, use Python 3.11 or later. Choose a fresh external scratch directory and preserve the historical source vintages. Only the first two acquisition commands use the network.

```sh
umask 077
new="$scratch/formation"
python3 -B -m studies.fit.formation.prehistory capture "$new/prehistory"
python3 -B -m studies.fit.formation.assets "$new/assets"
python3 -B -m studies.fit.formation.prehistory replay "$new/prehistory"
python3 -B -m studies.fit.formation.assets "$new/assets" --offline
python3 -B -m studies.fit.formation.survey "$scratch/continuity/survey"
python3 -B -m unittest discover -s studies/fit/formation -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$scratch/continuity" "$new"
python3 -B -m studies.fit.formation.fit "$@" "$scratch/formation-search" --jobs 6 \
  > "$scratch/formation-calibration.json"
python3 -B -m studies.fit.formation "$@" "$scratch/formation-worlds.jsonl" --jobs 5 \
  --calibration "$scratch/formation-calibration.json" > "$scratch/formation-report.json"
```

Skip the search and omit `--calibration` to replay the published settings. The replay checks the calibration inputs and earlier benchmark bases. Keep captures, individual candidate evaluations and per-world records outside Git.

Adapted from Statistics Canada [historical activity](prehistory.md), [expenditure and income accounts](assets.md), [personal deposits](../continuity/savings.md), the Bank of Canada's [Business Outlook Survey](survey.md) and [earlier sources](../continuity/methods.md#reproduce). New data retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
