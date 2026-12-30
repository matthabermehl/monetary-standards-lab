# Why did the simulation depart from Canada?

An independent review traced the five-firm benchmark and then repeated the diagnosis on the ten-firm model. We investigated discrepancies after seeing the results. These are accounting checks and examples of mechanisms inside the simulation. They do not identify the causes of Canada’s investment decline.

## One decision can stop investment across all ten firms

Consider uniform-shock fiat world 93003. The [return test](../firms/projects.py) applies a single hurdle to every replacement project at a firm. All ten firms shared financing conditions. Every replacement margin crossed zero in the same quarter.

| Quarter | Proposed lots | Installed lots | Smallest to largest replacement margin, basis points |
|---|---:|---:|---:|
| 2008 Q3 | 194,924 | 187,660 | +10 to +87 |
| 2008 Q4 | 191,365 | 0 | −81 to −24 |
| 2009 Q1 | 6,637 | 0 | −940 to −87 |
| 2009 Q2 | 199 | 0 | −748 to −184 |

The [next proposal rule](model.py) gives 95% weight to the previous **completed** investment share. After a shutdown even maintenance demand can disappear. Backlogs retain some intentions, with separate rules for cancellation, expiry and release. In world 93002 the larger construction company used all remaining cash to repay its line in 2008 Q3 and missed service in Q4. The firm never reopens. These outcomes occur before the 2014 oil-price fall. The simulated dates do not establish a historical shock match.

In the 67 quarters through 2013 Q4, 90.0% of the uniform model’s cash-denied equipment lots and 96.7% under downturns occurred when a borrower drew an operating line and its completed external purchases exactly matched the previous quarter’s volume. This is a pooled share of denied lots. The line budgets last quarter’s bill, so expanding after a contraction can be difficult. The coincidence does not establish how much investment an alternative lending rule would finance safely.

## Inflation and the consumption gap

Positive contributions raise the measured rate. Each column sums in 100 times log changes, up to rounding. The simple percentage means in the [main report](README.md) can differ materially for volatile paths.

| Annual CPI component, 2015 Q1–2019 Q3 | Uniform | Downturns |
|---|---:|---:|
| Prior and learned prices | +0.44 | +5.13 |
| Adjustment for reserve pressure | +4.29 | +3.95 |
| Wage base and productivity | +0.67 | −0.06 |
| Unused capacity | −2.54 | −1.96 |
| Excess inventory | −0.75 | −0.59 |
| Cost shocks and rounding | −0.03 | −0.09 |
| **Total** | **+2.08** | **+6.39** |

Even fiat firms respond to the ratio of bank loans to reserves. When loans contract and nominal reserves stay high, the adjustment **raises** expected inflation. The prior’s mean credibility at quarter end falls to 5.8% and 5.1%. The weighted observations in each four-quarter CPI window include the three preceding quarters. The forecast incorporates reserve pressure even when past price changes already reflect it. An accounting contribution cannot tell us what prices would be if this term were removed. Neither numerical forecast bound was hit in the primary fiat scoring periods.

| Quarterly growth component | Uniform | Downturns |
|---|---:|---:|
| Hours | +0.278 | +0.278 |
| Efficiency | +0.193 | −0.144 |
| Plant capital and composition | −0.365 | −0.157 |
| Utilization | +0.608 | +0.289 |
| Fisher volume adjustment | +0.231 | +0.198 |
| **Output growth** | **+0.946** | **+0.464** |
| Household purchase share | −0.249 | −0.151 |
| Conversion to consumption units | +0.305 | +0.305 |
| Less Fisher adjustment | −0.231 | −0.198 |
| **Consumption less output growth** | **−0.175** | **−0.045** |

Utilization rises from a depressed base. Average production remains 38.5% and 30.1% below potential during scoring. Falling household purchase shares more than offset the relative increase in consumption units after accounting for GDP measurement. Inspect [the decomposition](attribution.py) and [calendar](methods.md) before interpreting the averages.

## Next experiments

1. Spread expected returns and renewal dates across projects within each business. Track maintenance needs separately from completed purchases. Measure shutdown frequency, waiting projects and lost capacity before examining macro averages.
2. Test credit against approved invoices and the next installment, with full bank-loss accounting. A larger line can amplify insolvency. Measure credit denial, debt service and household liquidity together.
3. Separate observed loan growth, reserve availability and inflation credibility. Test whether applying a persistent reserve term to learned inflation repeats the same news. Check both monetary systems on the same paths, preserving failures.
4. Rebuild the household conversion factor using only inputs through 2013, test productivity publication timing and distinguish nonresidential assets from the model’s broader investment aggregate. Keep the existing estimates as controls.

## Reproduce the two examples

From the checkout, use the same six input directories as the [main replay](methods.md#reproduce). After world, date, proposed and installed quantities the remaining columns report deferrals, cancellations, minimum and maximum margins and settlement details for the larger construction company.

```sh
python3 -B - "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" "$scratch/adaptive" <<'PY'
import sys
from pathlib import Path
paths = tuple(map(Path, sys.argv[1:]))
from studies.fit.adaptive import fit, replay
from studies.fit.growing.model import innovations
from studies.fit.labour.supply import quarter
import json
data, prices, _, policy, basis, _, foreign, _ = fit.inputs(*paths)
params = json.loads(Path("studies/fit/adaptive/calibration.json").read_text())["fits"]["uniform"]["adaptive"]["parameters"]
case = replay.cases(data, prices, policy, basis, foreign, params, params)["adaptive"]
for world in (93002, 93003):
    run = case.run(innovations(world, 67, study=2))["F"]
    for t in range(46, 50):
        state, row = run.states[t], run.rows[t]
        margins = [round(10000 * (x.replacement.expected_return - x.replacement.hurdle))
                   for x in state.decisions]
        print(world, quarter(t), sum(state.proposed), row.investment, sum(state.deferred),
              sum(state.cancelled), min(margins), max(margins), row.book.cash[2],
              state.repaid[2], state.defaults[2])
PY
```
