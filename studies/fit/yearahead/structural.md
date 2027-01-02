# The five-quarter fiscal forecast

**The exchange-rate projection sometimes changes which government projects get funded. The export signal can change the mix of goods without increasing total orders.** The two cases use the [frozen fiscal calibration](../fiscal/reproduction.md) and the [archived-information branch](../rolling/published.py). Both are retrospective. The Bank's historical columns became available to the public with a delay. Neither case establishes the information a member of the public actually possessed on the forecast day. Revised inputs in the earlier calibration and previously studied Canadian episodes also limit the test.

## Which observations enter

In issue quarter *q*, read historical columns from the [Bank vintage](../rolling/bank.md) ending at *q*−1. Use no staff projection, including the staff nowcast. Carry each simulated economy forward from 1997 Q1. Hold the original parameters and the entire simulation through 2013 Q4 fixed within a world. From 2014 Q1, use personal consumption growth for the lagged order signal, a five-quarter CPI history for price expectations and CAD per USD as a trade anchor. Each update uses the preceding quarter. These signals affect plans without overwriting previous purchases or deposits. Keep the staffing, population, oil, import-price, fiscal and labour assumptions of [the earlier comparison](../rolling/README.md#structural-branch-restricted-to-archived-updates).

* **Baseline.** Repeat the final exchange-rate anchor after the last historical quarter. Set external demand pressure to one from 2014 Q1. Continue the same price and household-order updates until *q*. Later decisions use the model's own history.
* **Informed.** Let *f* denote log CAD per USD and *x* log real export volume. Estimate foreign order pressure as the four-quarter change in *x* less β times the four-quarter change in *f*. Approximate β by the energy share of exports times 0.35 plus the remaining share times 0.70. These elasticities come from the [funded trade rule](../public/trade.py). Subtract mean pressure over 1998 Q1–2013 Q4 to obtain the deviation. Its exponential multiplies non-energy orders. Energy orders use its 0.75 power. This proxy can still reflect supply, commodity prices and financing conditions. It does not identify external demand.

For each issue, estimate two one-lag regressions without intercepts, one on the deviations and one on quarterly changes in *f*. Use only observations within that vintage through 2013 Q4. Starting at the latest historical deviation and currency change, apply each estimated coefficient recursively four times. Accumulate the projected log changes to get the currency anchor. The anchor feeds the existing domestic exchange-rate and import-price rules. No change to foreign deposits, appropriations or physical capacity finances the projected orders. Actual export deliveries depend on available funds and goods.

## What counts as one year

Simulate *q*, *q*+1, *q*+2, *q*+3 and *q*+4. For every world compute 100 times the last level divided by the first, less 100. Then average across the same worlds in each law. The first level is the model's nowcast. For the last four issues only simulation runs beyond 2019 Q3. No corresponding outcomes enter this exercise.

* Y and C use chained Fisher volumes of output and household consumption. The gap subtracts Y growth from C growth in percentage points. CPI uses the model's consumption deflator, a proxy for the consumer price index.
* H, B and GI measure installed residential, business structures and equipment, and public capital lots. B excludes intellectual property. G chains the public procurement, labour and depreciation basket separately from investment.
* X and M count settled export and import lots. Imports cover household goods in this fiscal model. The comparison to total Canadian imports is limited, particularly for machinery. No business-import ledger is added here.

A financing failure suppresses the group mean. An undefined growth denominator suppresses that measure across the group. The archive retains each completed level, interruption, attempted world and within-law standard error. Dispersion across simulated worlds omits policy, data-revision and model uncertainty.

## What actually moves

The two cases, two shock laws and 19 issues each used the same 32 development worlds, 163001–163032. All 2,432 branches finished. Compounding the four projected quarter-to-quarter changes reproduced each annual forecast. For the overlapping baseline, each of 4,224 quarterly changes in GDP and consumption and 960 four-quarter changes in prices matched the [prior corrected replay](../rolling/published-report.json) to within 10⁻¹² percentage point.

Across all 19 issues the mean absolute change between uniform-law forecasts was 0.031 percentage point for real GDP, 0.157 for consumption, 0.137 for inflation and 0.285 for imports. These are changes in predictions. They say nothing on their own about accuracy.

**Foreign orders.** A follow-up check removed the order-pressure change while retaining the informed exchange rate. For world 163001, both shock laws and all 19 issues, the export mix changed in all 190 projected quarters. Total export deliveries never changed. After each settlement in both runs, the foreign working balance could buy less than one more lot. All ten annual predictions were identical within each pair. This check covers one draw. The paired forecasts cannot establish a general benefit from modelling foreign demand.

**Government capital.** At the 2015 Q4 issue, mean projected public investment growth under uniform shocks moved from −13.27% to +53.96%, while GDP growth moved from 1.084% to 1.088%. In world 163001, at the 2016 Q4 target, the [foreign investor's required return](../fiscal/external.py) was 2.534% against a 2.252% federal reference coupon in the baseline. In the informed case it was 2.038% against a 2.306% coupon. Across the 32 draws, all 32 informed cases received a new foreign bid at the [government auction](../fiscal/issuers.py) and none of the baseline cases did. The rule uses a federal reference even though only regional bonds were issued that quarter. In the first draw, the difference affected the regional budget. The federal budget paid for 7,117 capital lots under either case. The pooled regional budget paid for 90 or 5,713 lots respectively. The discrete change reflects a threshold imposed by the model. It supplies no evidence that Canadian investors or governments faced that threshold.

## Reproduction

Use the fourteen [fiscal input archives](../fiscal/reproduction.md) in their documented order as the positional arguments in the shell. Use the [Bank capture](../rolling/bank.md) and a new external output directory. The command writes uniform-law forecasts to standard output. The manifest retains both uniform and downturn estimates. Keep the individual paths and input archives outside the repository.

```sh
umask 077
python3 -B -m unittest studies.fit.yearahead.test_structural -v
python3 -B -m studies.fit.yearahead.structural "$@" "$scratch/engine" \
  --bank "$scratch/bank-cache" --jobs 4 --worlds 32 > "$scratch/structural.json"
```

Repeat the follow-up check on the same archives with the first draw in each law.

```sh
python3 -B - "$@" "$scratch/bank-cache" > "$scratch/engine/order-check.json" <<'PYTHON'
from pathlib import Path
import json, sys
from studies.fit.yearahead.structural import order_check
print(json.dumps(order_check(list(map(Path, sys.argv[1:-1])), Path(sys.argv[-1])), indent=2))
PYTHON
```

For the auction example, reproduce the 64 paired branch records with the same inputs.

```sh
python3 -B - "$@" "$scratch/bank-cache" > "$scratch/engine/threshold.json" <<'PYTHON'
from pathlib import Path
import json, sys
from studies.fit.yearahead.structural import threshold_check
print(json.dumps(threshold_check(list(map(Path, sys.argv[1:-1])), Path(sys.argv[-1])), indent=2), end="")
PYTHON
```

The `signal` and `fx` columns are CAD per USD, respectively the external anchor and simulated exchange rate. `hurdle` and `coupon` are annual fractions. `bid`, gross `foreign` issuance and issuance after maturities (`new_foreign`) use nominal ticks. `K` gives federal then regional capital deliveries in lots. `federal_rates` lists newly issued federal coupons.

To trace the auction independently, call `designs(training, panel["2015Q4"], 75)` using the verified training case and Bank levels from `forecast`. Run each case with `prior.tape("uniform", 163001, 79, 2)` and the selected uniform parameters. At index 79 inspect `detail.portfolio.minimum_rate`, `detail.portfolio.bid`, the new regional bond coupon less the 0.50 percentage point spread and `capital_lots` for each of the two budgets in `detail.paid`.
