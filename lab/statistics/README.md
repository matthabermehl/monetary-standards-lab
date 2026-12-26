# H01 world-level statistics

Run the independent statistical checks from the repository root with Python 3.11 or later. The module uses the standard library and invented inputs on CPU.

```sh
python3 -B tools/plan.py verify H01
```

## Input contract

Pass the frozen set of world IDs, the opening cohort identity for each world and the count of its eligible households to `reduce_worlds`. The cohort identity must cover the original household, need and person IDs. Each world has one outcome for each of BC, BX, FC and FX. Arm outcomes are aggregate records. Calculate each arm's essential shortfall from the frozen person-quarter basket data for quarters 1–60 and count settled origination needs once. Keep discouraged, rejected, displaced and defaulting participants in the relevant denominators. The reducer checks matching cohort identity, normalized shortfall and valid counts. The original person-level inputs, ledger reconciliation and cohort identity provenance remain the responsibility of the supplying stages.

- **S** takes C minus X so positive values mean less essential shortfall.
- **A** divides settled needs by the planned eligible household count before subtracting C from X.
- **V** divides X's already net-of-custody real cash flows by the planned eligible household count and the fixed training mean request in reference baskets. Five net baskets with two eligible households and a training mean request of 50 gives 0.05. C's value and X minus C remain available in the arm measures and exploratory contrasts.
- **I** subtracts C's breach indicator from X's. The paired table includes neither, X only, C only and both. Absolute risks are stored in order C, X.

An `H1Design` needs an externally justified finite support for normalized arm-level V over the allowed flows, contracts, costs, prices, recoveries and cohort sizes. A single support must cover all four arms for partial-path summaries. Supply it before reducing the file. The reducer checks it against each valid arm and uses the full width for V. The research evidence supporting that range is a separate gate. S and A always use the full width of two. A liquidity invariant requires a proof reference covering both arms under the named standard. A breach contradicts that invariant and stops reduction.

Provide `ArmFailure` with a reason for known invalid paths. The reducer records missing arms and rejects duplicates, unplanned IDs, mismatched cohort identity and values outside support. Any missing or failed arm blocks inference, including for the other standard. `missing_mean_bounds` retains every planned ID and combines observed arms with the full support for absent values. Its limits describe possible sample means. Replay technical failures with their original IDs. An economic default or a no-offer outcome belongs in the valid outcomes when the economic rules resolve it.

## Synthetic planning example

```python
from lab.statistics import (
    ARMS, ArmOutcome, H1Design, Support, WorldPlan, plan_worlds, reduce_worlds,
)

plans = [WorldPlan(i, f"cohort-{i}", 2) for i in range(32)]
rows = [
    ArmOutcome(world.world_id, arm, world.cohort_id, .4, 1, 5, False)
    for world in plans
    for arm in ARMS
]
design = H1Design(50, Support(-.10, .10), "Invented limit of ten net baskets")
pilot = reduce_worlds(plans, rows, design)
plan = plan_worlds(pilot, max_worlds=131072)
print(plan.selected_worlds)
for step in plan.steps[-2:]:
    print(step.worlds, round(100 * step.distances["B"]["I"], 3))
```

The projected liquidity distances are 0.259 and 0.183 percentage points. The first power of two meeting all targets in this example is 131,072. At zero shortfall variance its analytical lower sample-size threshold is 21,537 before the power-of-two restriction. At 32 worlds with no discordance, the actual adverse liquidity bound is about 16.5%. For sensitivity, use `projected_liquidity_distance` with a hypothetical 32-world paired table and compare the projected distances at the same resource ceilings. Runtime and storage budgets must come from measured throughput outside this module.

## Interpretation

`analyze` reports each endpoint's estimate, adverse bound, margin check and precision check. The draft assigns 0.00625 to each of eight bounds. The two discordance components each use 0.003125. A supplied mechanical proof leaves that endpoint's allocation unused. The binomial limits use exact tail inversion evaluated to floating-point precision.

`describe` reports equal-world estimates, Monte Carlo standard errors, harmed fractions and interpolated quantiles. The harmed fraction counts negative S and A benefits, X investor losses relative to custody, or X-only liquidity breaches by endpoint. The sparse-tail diagnostic gives the smaller count strictly below or above each estimated quantile. With a given bootstrap seed, 2,000 complete-world resamples yield pointwise descriptive percentile intervals. Externally estimated means from different vintages, recalibrations and structures retain their own labels and sources of uncertainty. The reducer takes only aggregated outcomes, so investors' willingness to subscribe, breach severity and recovery require separate records.

The code exercises draft numerical criteria. An H1 conclusion requires feasible voluntary funding, a verified economic support, independent worlds drawn under a frozen law, validated inputs and a preregistered run. The planner supplies an analytical projection for a 32-world development batch. World IDs and cohort identities must be drawn from the correct manifest by the caller. The development worlds stay outside any confirmation batch. [Draft inference protocol](../../docs/INFERENCE.md)
