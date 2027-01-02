# What held down simulated GDP growth?

**Flat population and market hours after 2013 account for much of the shortfall inside the simulation. They do little to predict the sudden rise in 2017.** When population alone followed its training trend, average annual GDP growth rose from 1.04% to 1.93%. The first releases averaged 1.98%. But the number of correctly signed changes in growth fell from 11 to 9 out of 14. The mean absolute error for housing investment rose from 7.88 to 10.96 percentage points.

## What changed

The [earlier baseline](../yearahead/structural.md) updates consumption, price and currency signals while holding population, staffing and market hours at their final training levels. It repeats the last **growth rate** for efficiency. In the [frozen fiscal calibration](../fiscal/calibration.json), mean quarterly GDP growth in the uniform confirmation sample was already low at −0.116% against +0.636% in training. That failure predates the rolling forecast. These tests diagnose the additional consequences of extending particular input paths. None re-estimates or validates the model.

The first ten interventions were specified together before comparing them. The earlier results were known. Reuse the same eight uniform worlds, 163001–163008, on each of 15 overlapping issues. All 120 control paths matched their archived quarterly levels and forecasts exactly. The [full 32-world baseline](bias.md) had a −1.007 point bias and 1.139 point mean absolute error. Compare interventions to the **eight-world control** below. These are first-release scores, averaged across issues after averaging annual growth across worlds. Errors are percentage points, forecast minus outcome. Years group four-quarter changes by ending date. The final column counts correctly signed successive changes in growth.

| Intervention | GDP mean % | Bias | Mean absolute error | 2017 bias | Correct / 14 |
|---|---:|---:|---:|---:|---:|
| Unchanged | 1.040 | −0.937 | 1.077 | −1.699 | 11 |
| Worker count alone | 1.040 | −0.937 | 1.077 | −1.699 | 11 |
| Population alone | 1.926 | −0.052 | 0.628 | −0.731 | 9 |
| Public staffing alone | 1.040 | −0.937 | 1.077 | −1.699 | 11 |
| Market hours | 1.441 | −0.537 | 1.019 | −1.048 | 12 |
| Market hours starting after the nowcast | 2.119 | +0.141 | 0.586 | −0.648 | 11 |
| Population and all labour inputs | 2.367 | +0.390 | 0.673 | −0.174 | 11 |
| Training efficiency trend | 0.153 | −1.824 | 1.824 | −3.005 | 8 |
| Population, labour and training efficiency | 1.445 | −0.532 | 0.781 | −1.079 | 11 |
| Pool capital types within each firm | 0.991 | −0.986 | 0.986 | −1.579 | 11 |
| Release foreign investor cash for trade | 1.042 | −0.936 | 1.511 | −2.658 | 5 |

Use the geometric rate over all 67 training transitions through 2013 Q4. Extend the corresponding series from 2014 Q1, with existing lags. Annualized rates were 1.011% for population, 1.644% for workers, 1.253% for market hours, 1.601% for market jobs, 1.382% for public hours and 1.593% for public jobs. The hours test moves both market supply and its staffing entry. The joint population and labour test moves all six. Keep the separate migration, tuition, student and employment-insurance signals unchanged. Do not add realized post-training labour or population data.

## How population reaches GDP

A **follow-up** after seeing the population result separated the two uses of the same projected population. Keep the other input at its original path in each test and allow subsequent transactions to respond. The repeated control was identical across both batches. All 1,560 distinct branches completed.

| Population signal supplied to | GDP change from control, points | GDP mean absolute error | 2017 bias | Housing investment mean absolute error |
|---|---:|---:|---:|---:|
| Government plans only | +0.581 | 0.630 | −1.153 | 7.815 |
| Housing needs only | +0.292 | 0.868 | −1.288 | 11.472 |
| Both | +0.885 | 0.628 | −0.731 | 10.961 |

The two effects leave a +0.012 point interaction. The [government planner](../public/services.py) uses population to request labour services, capital and benefits. Staff levels constrain service hours and jobs. Lifting those limits alone left every quarterly forecast level unchanged. With the population trend entering the planner, paid labour services grew 1.004% a year even at the original limits. This test includes spending and income feedbacks. It cannot assign the fiscal gain to payroll alone. The [housing rule](../housing/model.py) separately raises household needs, affecting occupancy and developer decisions. The worker-count field alone changed none of the 120 forecast paths. Production uses hours, and the insurance signal remains fixed.

## Why the timing matters

With market hours growing continuously from 2014, [potential production](../continuity/model.py) grew 3.274% against 2.291% in the control. Produced lots grew only 1.535% against 1.022%. The same hours trend starting in *q*+1 kept every nowcast unchanged. It raised capacity growth to a similar 3.280% but raised produced growth to 2.434%. GDP growth rose by 1.079 points versus 0.400 for continuous hours. The delayed intervention repeatedly introduces a change at the forecast boundary. It has different inherited stocks, sales and financing. Its 0.586 error is close to the [post hoc constant 2% comparison](../yearahead/README.md) at 0.590. Treating the larger immediate response as permanent would overstate the evidence.

**The 2017 rebound.** The first releases for the four 2017 targets were 2.27%, 3.74%, 2.97% and 2.90%. The control gave 1.66%, 1.89%, 0.97% and 0.57%. Population and all labour inputs together gave 3.04%, 3.31%, 2.62% and 2.22%. The smaller annual average miss hides an early overshoot. Growth increased by just 0.269 points between the first two calls against 1.472 in the releases. On 2016 targets this intervention raised mean absolute error from 0.443 to 1.459 points.

**Efficiency.** The last lagged efficiency rate, including the calibrated quarterly drift of 0.004, compounds to 3.083% a year before innovations. The training geometric rate with the same drift gives 1.287%. Substituting it made the shortfall larger even with population and labour growing. Efficiency here enters the [production scale](../housing/production.py) alongside hours and firm capital. It differs from realized GDP per hour.

**Capital and trade.** Counting all five capital types toward each firm's capacity in place of business structures and equipment plus half-weighted intellectual property raised capacity growth to 2.423% but reduced mean GDP growth by 0.049 points. A separate test moved the remaining [foreign investor balance](../fiscal/external.py) into trade after each auction and retained none of the import receipts for investors. This conserved foreign cash at transfer and changed future auction resources. Export volumes changed in all 600 simulated quarters. Closing trade cash still bought less than a lot in every case. Mean GDP growth changed by only +0.0014 points, concealing a much worse 2017 miss. This intervention cannot measure the response to unlimited foreign orders.

## Reproduction

Prepare the fourteen [fiscal inputs](../fiscal/reproduction.md) in positional order, the [Bank archive](../rolling/bank.md), the [release archive](../yearahead/accounts.md) and the [original simulations](../yearahead/structural.md). Choose a fresh external directory for results. Keep all histories outside the checkout.

```sh
umask 077
python3 -B -m unittest studies.fit.signals.test_mechanism -v
python3 -B -m studies.fit.signals.mechanism "$@" "$scratch/interventions" --jobs 3 \
  --bank "$scratch/bank-cache" --originals "$scratch/engine/paths.jsonl" \
  --releases "$scratch/releases"
```

The design records the input rates and worlds. The paths record all five quarterly levels, capacity, output, public labour services and trading balances. The report checks complete paired coverage and recomputes annual ratios before grading. Its 13 groups combine the original comparison and the two exploratory follow-ups. A failed arm receives no aggregate score. These repeated simulations share Canadian history, revised training inputs and the same calibration errors. They cannot establish a causal estimate for Canada or supply a fresh forecast test.
