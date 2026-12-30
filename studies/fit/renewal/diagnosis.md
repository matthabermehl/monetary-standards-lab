# Why did GDP fall more than 10% at the start?

The full simulation starts from an imposed 1997 Q1 balance sheet. In 1997 Q2 the companies must fund their operations under the new lending rule for the first time. Canadian real GDP rose **1.134%** in that quarter in the training vintage. The selected uniform-shock fiat model fell **10.36%** on average across the 128 fresh training histories. This discrepancy predates the oil downturn by almost two decades.

## What the bank saw

In uniform recheck world 101033, firms plan 998,584 production lots. No buyer has cash left to back a full external supplier lot after reserving payroll and current and projected service at the indicative quote. The bank therefore counts only half of lagged final sales when estimating collections. That gives **395,947** lots against actual external sales of **822,471**. The bank grants every line that passes the receipts test. No firm defaults and there is no further collateral, bank-wide or supplier rationing.

Firms make 894,449 lots. Construction loses 49,380 of the 104,135 lots missing from the plan and manufacturing loses 46,432. Together they explain 92% of the shortfall. A supplier that sells mainly to other firms is particularly exposed. The two construction firms sold 116,860 lots at opening, including only 14,816 final sales. The bank halves each firm's final sales separately and rounds down, counting 5,926 lots at the larger business and 1,481 at the smaller one.

| Same first quarter and shocks | GDP change | Production lots | Equipment lots denied for cash |
|---|---:|---:|---:|
| New projects and lending | −10.385% | 894,449 | 110,798 |
| Earlier projects only | −10.386% | 894,440 | 118,632 |
| Earlier lending only | −0.938% | 988,827 | 553 |
| Both earlier rules | −0.938% | 988,827 | 1,240 |

Changing the project rule alone barely affects this opening loss. The old lending package also changes the buffer, rounding convention and timing of the rate quote. The comparison isolates the package, and the ledger shows where it binds.

## How much of the volatility does this explain?

| GDP growth, 128 fresh training histories | Canada | Uniform | Downturn |
|---|---:|---:|---:|
| First quarterly change | +1.134% | −10.362% | −10.295% |
| Standard deviation, 67 changes | 0.639 pp | 2.088 pp | 2.136 pp |
| Standard deviation, final 63 changes | 0.640 pp | 1.461 pp | 1.526 pp |
| First four changes' share of full squared deviations, model | — | 54.0% | 52.1% |

Each simulated statistic is computed within a world, then averaged. The shorter window is a diagnostic calculated after observing the failures. The official scores retain every quarter. The first change alone accounts for 39.5% and 38.0% of the squared deviations respectively.

The opening also puts a lower bound on volatility at the selected settings. For 67 changes with first value `x` and mean `m`, the smallest possible sample standard deviation occurs when the other 66 changes are all equal. It is `|x − m| × √67 / 66`. Even the least severe uniform recheck opening (−10.308%) and the lowest acceptable mean (0.436%) imply at least 1.33 points, above the allowed 0.839. The same bound applies to the average standard deviation by convexity. This argument is specific to the selected calibration and opening.

Later production still moves too sharply. In the same uniform history, firms release 125,934 waiting lots in 2005 Q4. Investment reaches 283,020 and inventory falls to 227,003. Production rises by 54,530 lots the following quarter, lifting real GDP by 5.23%. Both lagged sales and inventory replenishment respond to the previous sales burst. These mechanisms merit separate tests before increasing shock amplitudes.

## Reproduce the opening and the variance check

Use the [same eight directories](methods.md#reproduce) and the frozen settings. The output includes the opening range and mean, full and shortened standard deviations, first and first-four shares of squared deviations, the four first-quarter controls, and selected operating histories.

```sh
python3 -B - "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" <<'PY'
import json
import sys
from pathlib import Path
from statistics import fmean, stdev
from dataclasses import replace
from studies.fit.canada import panel as national
from studies.fit.adaptive import conditions
growth, _, _ = national.acquire(Path(sys.argv[4]))
historical = national.training(growth)["Y"][:67]
print("Canada", historical[0], stdev(historical), stdev(historical[4:]))
from studies.fit.renewal import fit, model, measurement

data, prices, _, policy, basis, panel, foreign, _ = fit.inputs(*map(Path, sys.argv[1:]))
design = fit.design(policy, panel, basis)
signals = conditions.signals(policy, prices, foreign, basis["adaptive"]["external"], 67)
fits = json.loads(Path("studies/fit/renewal/calibration.json").read_text())["fits"]

for law, group in fits.items():
    values = group["renewal"]["parameters"]
    p = fit.config(values, basis)
    labour = fit.adjusted(measurement.path(data, p, horizon=67), values["drift"])

    def run(world, plan, n=67):
        return model.simulate("F", fit.tape(law, world)[:n], p, labour[:n+1], plan, signals[:n])

    def opening(path):
        rates = [100*(b.output/a.output-1) for a, b in zip(path.rows, path.rows[1:])]
        ss = [(x-fmean(rates))**2 for x in rates]
        return rates[0], stdev(rates), stdev(rates[4:]), ss[0]/sum(ss), sum(ss[:4])/sum(ss)

    for batch in (fit.DRAWS.replay, range(102001, 102129)):
        stats = list(zip(*(opening(run(w, design)) for w in batch)))
        print(law, batch[0], min(stats[0]), max(stats[0]), *map(fmean, stats))

    for projects, invoices in ((True, True), (False, True), (True, False), (False, False)):
        plan = replace(design, projects=projects, invoices=invoices)
        path = run(101033, plan, 1)
        start, q = path.rows
        s = path.states[1]
        print(law, projects, invoices, 100*(q.output/start.output-1), q.produced,
              sum(s.denied), sum(s.defaults), sum(s.unfilled))
        if projects and invoices:
            print("Expected and realized external lots",
                  sum(s.credit.expected_receipts)//q.quote,
                  sum(s.sales)-sum(row[i] for i, row in enumerate(s.shipments)))
            print("Sales at opening", path.states[0].sales, "final", path.states[0].final)
            print("Receipts in lots", [x//q.quote for x in s.credit.expected_receipts])
    path = run(101033, design)
    for t in (1, 35, 36):
        old, q = path.rows[t-1:t+1]
        s = path.states[t]
        print(t, round(100*(q.output/old.output-1), 4), q.produced, q.investment, q.inventory,
              sum(s.released), sum(s.backlog), q.short_orders)
    # Difference in rounded output by plant in the first transition
    q = path.rows[1]
    initial = path.states[0]
    scale = (q.efficiency * labour[1].hours / 1_000_000)**.75
    factor = (1 + labour[1].growth) * labour[1].hours/labour[0].hours
    lost = []
    for i, sales in enumerate(initial.sales):
        cap = sales * scale
        plan = .75*cap + .25*factor*sales - .30*(initial.inventory[i]-.2*cap)
        lost.append(min(round(plan), int(1.15*cap))-path.states[1].produced[i])
    print("Lost output by industry", [sum(lost[i:i+2]) for i in range(0,10,2)])
PY
```

## Why fixed-stock investment can stop

In the full uniform Bitcoin scenario, all 128 histories complete. Across 2,432 scoring quarters the businesses propose an average of 137,801 lots per quarter and submit no requests after screening. No loan application for those projects reaches the bank. Expected deflation increases the real cost of borrowing. The effect can persist as low production and excess inventories feed into prices and firms update their beliefs.

The most generous possible replacement margin before confidence, extraction and the financing gap is 10.95 percentage points. Add the 2-point baseline spread between returns and the hurdle, 2 points for maintenance, 2.5 for age, the highest return band of 3.7, the maximum firm adjustment of 0.45 and the maximum vintage adjustment of 0.30. This allows the firm all the advantages even if they cannot occur together. Add the most favorable joint confidence and oil effect in that quarter. The financing gap still exceeds that bound by at least **3.61 points** in every scored quarter.

| Uniform fixed-stock means | 2014 Q4 | 2019 Q3 |
|---|---:|---:|
| Capital, lots | 6,234,557 | 4,247,184 |
| Potential production, lots | 910,532 | 854,607 |
| Actual production, lots | 603,204 | 768,799 |
| Utilization | 66.25% | 89.96% |
| Inventory relative to potential | 100.21% | 35.49% |

The shrinking stock is consistent with positive growth in recorded output. Firms begin with unused capacity and a large inventory overhang. They produce more as the excess inventory falls. The [alternative reserve signal](README.md#what-happened-under-fixed-settlement-reserves) changes the subsequent history, including real financing costs and purchases.

Run the following check with the same archived inputs.

```sh
python3 -B - "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" <<'PY'
import json, sys
from dataclasses import replace
from pathlib import Path
from statistics import fmean
from studies.fit.renewal import fit, model, replay
from studies.fit.growing.model import innovations

data, prices, _, policy, basis, panel, foreign, _ = fit.inputs(*map(Path, sys.argv[1:]))
read = lambda path: json.loads(path.read_text())["fits"]["uniform"]
selected = read(replay.HERE / "calibration.json")["renewal"]["parameters"]
frozen = read(replay.ADAPTIVE_CALIBRATION)["adaptive"]["parameters"]
case = replay.cases(data, prices, policy, basis, panel, foreign, selected, frozen)["renewal"]

def trace(world):
    run = model.simulate("B", innovations(world, 90, study=2), replace(case.p, expectation_anchor=-.02),
                         case.labour, case.policy, case.oil)
    assert not run.failure
    def snapshot(t):
        q = run.rows[t]
        return q.capital, q.potential, q.produced, q.produced/q.potential, q.inventory/q.potential
    gaps, proposals = [], []
    for t in range(72, 91):
        d = run.states[t].decisions
        assert sum(item.requested for item in d) == 0
        proposals.append(sum(item.proposed for item in d))
        gap = d[0].replacement.hurdle - .06
        effect = max(.1 * coeff * run.states[t-1].confidence[i]
                     + .1 * (case.oil[t-1].impulse - 1 if i < 2 else 0)
                     for i, coeff in enumerate(case.policy.sensitivity))
        gaps.append(gap - (.1095 + effect))
    return min(gaps), fmean(proposals), *snapshot(71), *snapshot(90)

rows = [trace(world) for world in replay.DEVELOPMENT_WORLDS]
print("Minimum excess financing cost", 100*min(row[0] for row in rows))
print("Mean proposals, then 2014 Q4 and 2019 Q3", *map(fmean, list(zip(*rows))[1:]))
PY
```
