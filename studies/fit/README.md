# Can six quarters distinguish the rules?

This is the synthetic recovery exercise for G01. A known, invented country generates the observations. The exercise asks which other rules on a finite grid could have produced the same record. It makes no use of Canadian data and leaves historical calibration open.

## Design fixed before the replay

- Run the [country fixture](../../lab/country/README.md) for six quarters with its documented price, wage and expectation responses of 1/10, 1/5 and 1/4. Use the conventional fixed-stock label K. No fiat policy or rate feedback is active.
- Cross each coefficient's zero, reference and doubled value. Keep all 27 combinations, including observational ties. Compare each with the same dated innovations. A single favourable starting point cannot remove rivals from this grid.
- Use [addressed draws](../../lab/draws/README.md) in training worlds 41001–41004 for the search and 41005–41008 for an independent replay. In each quarter, global shock slot zero makes one of three workers unavailable with probability 1/4. Actor and peer are zero. Keep the opening bond bid and other defaults. Generate both targets and candidates from that world's own inputs.
- First observe factory output each quarter. Then add total payroll in even quarters and the transaction CPI when the reference basket trades. One output unit, one payroll tick and one CPI tick are the respective reporting units. Average squared differences within each series and give the observed series equal weight. No noise is added. Only exact matches qualify. The reporting units describe an arithmetic test and have no standing as empirical tolerances.
- A missing observation never becomes a zero. The comparison checks whether the basket trades in the same quarters and specifies payroll dates independently of simulated outcomes. A missing required series or different coverage cannot count as agreement. Recheck every initial match against new training worlds and retain all survivors. Do not fit on replay results.

## What distinguishes the models?

Run from the repository root using the reference Python environment.

```sh
python -B -m studies.fit.recovery
python -B -m unittest studies.fit.test_recovery
```

| Information available | Exact matches among 27 candidates | Still exact on new inputs |
|---|---:|---:|
| Six quarters of output | 6 | 4 |
| Output, three payroll observations and transaction CPI where available | 1 | 1 |

The four search histories have different labour availability. **All four produce the same observations under the reference rules.** The fourth replay history is the first to lack a third worker in quarter one. That change separates two rivals on output. The other four candidates remain indistinguishable on that series alone.

For example, the factory produces 9, 6, 7, 2, 1 and 1 goods in the first history. Turning off the wage response preserves that sequence but changes second-quarter payroll from 320 to 304 ticks. Turning off the expectation response instead preserves both output and observed payroll but changes third-quarter transaction CPI from 328 to 336 ticks. In the last three quarters no full basket trades, so CPI remains missing.

The exact match uses the same model family and known shocks that generated the data. A unique match within this grid provides no guarantee of identification between grid points, under measurement error or in an actual economy. These simulations cannot stand in for the required Canadian training vintages, a comparable fiat policy, empirical tolerances, alternative structures and estimation diagnostics. The G01 acceptance command remains incomplete.
