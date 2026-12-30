# How to reproduce the continuity study

The [study plan](../../../docs/exec-plans/completed/canada-continuity.md) records the primary comparison and a separate follow-up after the search. The unchanged [renewal study](../renewal/methods.md) supplies the ten firms, loan settlement, investment vintages, Canadian labour path, conversion rule and exposure to oil and foreign demand. Each monetary system uses every new mechanism. The fixed-stock systems start with a −2% inflation belief, and fiat starts at +2%. A common-prior control sets all three to +2%. Each prior remains the anchor throughout the run. Settlement reserves, access to issuer advances and the rate rule distinguish the systems. Bank deposits and bank credit can change in all three. The fixed-stock twin must reproduce the Bitcoin history exactly, including failure timing.

## What changes in each comparison?

All changes refer to the full design at the same drift and shock amplitudes, except where specified. Controls retain the Canadian inputs and the dated sequence of shocks.

| Scenario | Treatment |
|---|---|
| `continuity` | [Deferred customer payments and continuing credit](finance.md), [equipment forecasts and inventory recovery](production.md), [survey learning](survey.md) and [term savings](savings.md) |
| `prior_trade_credit` | Keep only the continuing line from the new financing rules |
| `prior_facilities` | Keep only supplier payment terms from the new financing rules |
| `prior_finance` | Use the previous settlement and operating line |
| `prior_sales` | Extrapolate the latest equipment sales |
| `prior_inventory` | Close 30% of the stock gap each quarter |
| `prior_production` | Restore both earlier planning rules |
| `prior_finance_production` | Restore both earlier financing and both earlier planning rules |
| `prior_beliefs` | Return to adaptive credibility and the earlier learning gain |
| `prior_liquidity` | Let all deposits fund purchases, retaining the chequable target |
| `pressure_level` | Feed the level of pressure into the inflation forecast |
| `no_pressure` | Remove the direct pressure term while keeping observed inflation feedback |
| `common_prior` | Use a persistent +2% anchor in all arms as well as the +2% initial forecast |
| `renewal` | Run the previous model at its own selected settings |
| `renewal_same_parameters` | Run the previous model with this study's selected settings |

Pressure is last quarter's loans divided by four times bank reserves, minus one. The main rule uses its change since the preceding observation. A rising ratio reduces expected inflation before the bounds apply. It measures bank balance-sheet pressure. There is no direct signal from remaining coin issuance. A bank commitment under the new rule relies on previous customer payments. It cannot be backed by the deferred portion of the same invoices. Gross orders still require cash. A firm with eligible business can still be turned down.

## Calendars and scores

The fiat search fits the means and sample standard deviations of quarterly consumption growth, quarterly GDP growth, consumption growth less GDP growth, and four-quarter CPI inflation. The training window has 67 growth changes from 1997 Q2 through 2013 Q4 and 64 four-quarter changes. Retain the [parameter bounds and search procedure](../adaptive/methods.md#fit-and-calendars), three starts and both objective weights. Fit each shock law separately on study 1 worlds 111001–111032 and recheck on 111033–111064. Every absolute discrepancy must be at most 0.20 percentage points and every Monte Carlo standard error at most 0.10 in both batches. Select the lowest equal-domain search loss among qualifying candidates. When none qualifies, retain the best complete search diagnostic and flag the failure. Use `admissible` for the joint decision. The `recheck_status` field covers the second batch alone.

Run the full design and both renewal benchmarks on 128 new training worlds from 112001. Replay all 15 designs against the same 128 study 2 worlds from 113001. The economy starts in 1997 Q1 and runs to 2019 Q3. Score first-release consumption and GDP growth and overlapping four-quarter CPI changes in the 19 quarters from 2015 Q1. The dates informed earlier specification choices. These are retrospective comparisons. Evaluation and pandemic outcomes stay out of the study.

For each history, `first_four_share` divides the sum of squared deviations in the first four growth observations by that in all 67, using the full mean throughout. `remaining_gdp_sd` uses the final 63 growth changes around their own mean. Both are diagnostics. The scored GDP moments keep all 67 changes. `production_change_sd` uses physical production growth over the indicated window. Real GDP uses the inherited Fisher quantity index. A lot measures physical output and a tick measures nominal cash. Growth is in percent, and growth gaps and errors are in percentage points.

The [investment comparison](assets.md) uses the published broad gross fixed capital formation volume divided by contemporaneous employment. `lagged_broad` uses the previous quarter's employment for each of the four observations, matching the model's lag convention. `old_nonresidential` preserves the earlier comparison, including its different deflator and population. The industry contribution columns retain that earlier scope. Never add the chained expenditure components. The model still has one installed good. The five imputed lot counts apply the revised 1997 Q1 nominal flow weights to installations once and sum to the original total. They cannot identify separate housing, equipment, intellectual property, government or nonprofit responses. The historical opening investment share in the simulator retains the earlier vintage.

A failed history keeps its cause and partial record. A summary requires all 128 histories in its own arm. A paired difference requires all histories in each relevant arm. `B_minus_F` compares systems within a design. Cross-design differences subtract full continuity from the indicated control. Percentage changes exclude zero initial values and report the denominator. The change between means uses the levels in every complete history and is undefined if the entire starting total is zero. The [inherited accounts](../renewal/methods.md#comparisons-and-denominators) cover shut-down stages, credit and project backlogs. The new comparison uses actual posted defaults and recoveries after trade settlement for the 18 following installments.

## Separate shock sensitivity

The two searches selected zero amplitudes for all three random shocks. Consequently the primary simulations repeat within each setting. The two drifts arise from different search paths. Both searches visited the same zero-amplitude point at drift 0.0005 with identical loss, while only the uniform search visited the zero-amplitude point at 0.001. Small Monte Carlo errors at these settings tell us nothing about parameter uncertainty.

After seeing this, restore only the renewal model's random amplitudes for each law while retaining the revised drift. Uniform uses cost SD 0.00075. Downturn uses technology SD 0.0015 and demand SD 0.00225. All other random amplitudes stay zero. Test four designs on the same development tapes. Record the number of distinct quarterly GDP growth trajectories for each complete arm and the paired effects of each reversal. This additional diagnostic cannot change the ranking or acceptance of candidates.

## Reproduce

Prepare the first eight directories using [the renewal instructions](../renewal/methods.md#reproduce). From the repository root, use Python 3.11 or later and fresh output paths outside Git. Only the first three data commands require the network.

```sh
umask 077
root="$scratch/continuity"
python3 -B -m studies.fit.continuity.survey capture "$root/survey"
python3 -B -m studies.fit.continuity.savings "$root/savings"
python3 -B -m studies.fit.continuity.assets "$root/assets"
python3 -B -m studies.fit.continuity.survey replay "$root/survey"
python3 -B -m studies.fit.continuity.savings "$root/savings" --offline
python3 -B -m studies.fit.continuity.assets "$root/assets" --offline
python3 -B -m unittest discover -s studies/fit/continuity -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$root"
python3 -B -m studies.fit.continuity.fit "$@" "$scratch/continuity-search" --jobs 6 \
  > "$scratch/continuity-calibration.json"
python3 -B -m studies.fit.continuity "$@" "$scratch/continuity-worlds.jsonl" --jobs 5 \
  --calibration "$scratch/continuity-calibration.json" > "$scratch/continuity-report.json"
python3 -B -m studies.fit.continuity.sensitivity "$@" "$scratch/sensitivity-worlds.jsonl" --jobs 2 \
  --calibration "$scratch/continuity-calibration.json" > "$scratch/sensitivity.json"
```

To verify the counts of declines for the full sensitivity, inspect the same annual rates in each completed history.

```sh
python3 -B - "$scratch/sensitivity-worlds.jsonl" <<'PY'
import json
import sys
with open(sys.argv[1]) as source:
    rows = [json.loads(line) for line in source]
for law in ("uniform", "downturn"):
    paths = [r["metrics"] for r in rows if r["law"] == law and
             r["scenario"] == "continuity" and r.get("arm") == "F"]
    assert len(paths) == 128
    print(law, sum(r["I_2014_16"] < 0 for r in paths),
          sum(r["I_2015"] < 0 and r["I_2016"] < 0 for r in paths))
PY
```

Skip the optimizer and omit both `--calibration` options to use the published selections. Keep captures, search records and per-world histories outside Git. The two replays check both calibration bases against their respective inputs. Investigate revisions before comparing a new capture.

Adapted from Statistics Canada [personal deposits and household spending](savings.md), [quarterly expenditure accounts](assets.md), the Bank of Canada [Business Outlook Survey and Statistics Canada CPI](survey.md), and [earlier sources](../renewal/methods.md#reproduce). Additional sources retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
