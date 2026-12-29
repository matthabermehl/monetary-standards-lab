# Inherited inflation beliefs

This development screen asks whether an initial belief that consumer prices will fall reinforces itself through pricing and spending under a fixed monetary base. It also asks how much that result changes when agents revise their beliefs differently. All magnitudes are hypothetical. This experiment uses the fitted parameters from a retrospective Canadian aggregate exercise without refitting or using external observations.

## Common model and samples

Set `GROWTH_SOURCE` to the root of a checkout of Monetary Standards Lab PR #5 at `2eba473a62b3d793c8480fa671c1353dfe0c30d3`. The runner verifies SHA-256 digests of the upstream growing model, credit implementation and report, then reads each law's selected parameter vector from the matching report. The upstream model imports the shared drawing, policy and state implementations in `lab/`. The starter grid revision `88f975b` and model revision `2eba473` have the same `lab/` Git tree, `bb5c09ca273711d94fdbae0755f60232ab0b0d84`. To verify both checkouts, run the following from the grid root.

```sh
git rev-parse HEAD:lab
git -C "$GROWTH_SOURCE" rev-parse HEAD HEAD:lab
git diff --exit-code HEAD -- lab
git -C "$GROWTH_SOURCE" diff --exit-code HEAD -- lab
```

Run with the project's Python environment, which supplies NumPy for addressed shocks. The fixture tests use synthetic examples and skip the two source-dependent tests if the variable is unset.

```sh
python -B -m unittest studies.grid.test_expectations
```

Every case runs 40 quarters in each of 32 development worlds per law. Study address 3 and world IDs 48101–48132 are fresh relative to the upstream training, recheck and development runs. Compare F (inflation-targeting fiat), B (mature Bitcoin operation) and K (the conventional fixed-base twin) on the same shock tape for each law and world. All cases reuse the tape addresses. Uniform shocks and occasional downturns retain their upstream transformations. The implementation requires exact B/K equality of full histories, including failures.

## Expectation and feedback design

Opening annual priors are +2% in F and −2% in B and K in the central comparison. Matched controls set all arms to +2% or all to zero. The persistent learning variant also varies the fixed-base opening belief over more than one negative magnitude. Priors affect beliefs for wages, goods pricing, producer investment and, when enabled, the real interest rate in household orders. The fiat rule always receives lagged simulated CPI based on a common +2% prehistory when the window is incomplete. The expectation calculation uses its own prior to fill that early window. Once four observed quarters exist, both calculations use trailing realized CPI.

| Learning rule | Prior over time | Weight on lagged CPI |
|---|---|---|
| Persistent | Opening value throughout | 20% |
| Fading | Opening value converges to +2% with a four-quarter half-life | 20% |
| Fixed | Opening value throughout | 0% |
| Partial | Opening value throughout | 50% |
| Adaptive pilot | Last quarter’s expected inflation | 20% |
| Damped adaptive pilot | 75% of last quarter’s expected inflation | 20% |

The two pilot rules use the indicated weight on observed inflation and the remaining 80% on the indicated prior. B and K hold their respective start of −2% or zero for the first four quarters, then begin updating when the observed trailing window is complete. Each pilot pairs F using the same learning rule with a control in which F holds +2% throughout. Both use the common CPI backcast for monetary policy. Cross each with and without the household interest response. Within-B contrasts between −2% and zero isolate the initial belief effect. The fixed-F sensitivity also changes the learning rule across currencies and cannot isolate a monetary policy effect. The weights describe aggregate belief rules. A higher weight approximates more agents following realized CPI or attributing less credibility to the inherited anchor. The design assumes no independent measurement of learning, heterogeneous forecasts or credibility formation. Fading toward +2% is a sensitivity to the long-run anchor shared by the arms and represents an assumption about convergence even under a fixed base.

The adapter changes the expectation-anchor input to the unmodified quarterly function. It solves for the anchor after accounting for that function's 20% weight on observed CPI. The central cases set the reserve scarcity contribution to expected inflation to zero. The private funding quote and fixed-base credit limits still respond to reserve conditions. The reserve-scarcity sensitivity restores the upstream coefficient of 0.22 with both asymmetric and equal opening priors. The household feedback sensitivity sets the household order response to zero with both asymmetric and equal priors. It leaves the wage, price, producer investment and funding equations operative.

Compare the asymmetric and equal cases within the same law and feedback setting. In the persistent cases F receives the same belief parameters in both rows, so the change in B–F is the fixed-base prior's effect under that setting. Comparing these prior effects with household feedback disabled and enabled reveals how much the order response changes the result. A lower realized CPI that persists under adaptive rules supports a feedback mechanism in the simulation. Persistence with fixed beliefs instead reflects continued direct imposition of the opening prior. The alternative learning cases test how the asymmetric comparison depends on the rule in both arms. Slower spending, lower wage and quote growth, producer investment and funding can push results in different directions. Neither the prior nor the adaptive rule is identified by the fiat fit.

## Outputs and failures

For years 1, 5 and 10, report trailing four-quarter CPI inflation and cumulative real household consumption and chain-volume output growth since opening. All are percent. The reported B–F means and paired Monte Carlo standard errors are percentage points. They describe variation across simulated worlds conditional on one parameter vector and rule. They omit parameter and historical sampling uncertainty.

The upstream effective anchor accepts values from −5% through +10%. The −4% opening stress requires an effective anchor of (−4% − 0.2 × 2%) / 0.8 = −5.5% in quarter 1. The −3% case starts at −4.25%, within support. The first out-of-support decision terminates the path and records the attempted anchor and the CPI input. For each world with an anchor-bound or funding failure, the `failure_histories` JSON field records the study and world address, each arm's last completed quarter and endpoint levels, and the failed decision. The case inputs and addresses reproduce each full prefix through the same engine. Affected horizons report `unavailable` for all estimates when any member of any pair fails to reach that horizon. Earlier fully observed horizons still report. The `complete_pairs_y{year}` counts preserve the denominator, and `bound_failures` counts affected worlds once even when B and K both hit the bound.

These outcomes are conditional on the small common engine, whose one-bank funding, two household types and fixed institutional rules omit transition expectations, additional lenders and empirical evidence on spending or wage behaviour under sustained deflation. The comparison cannot establish a historical or welfare ranking.
