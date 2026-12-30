# Project cancellation and supplier credit in Canada

In progress, 30 December 2026 UTC. Both predecessor studies were merged. Start from main at 5f24b1d. Keep this G01 extension isolated so removing it restores the previous studies. The new pull request requires its own merge decision.

## Objective and division of work

Can a failed investment plan propagate through actual payments, payroll and a common bank? Separate builders own project decisions, goods clearing, loan settlement and the calibration pipeline. Integration owns the quarterly economy and its history. Independent reviewers check economics, accounting, data boundaries and numerical replication. Preserve earlier results and all failures. No new approval of G01 or monetary ranking follows from a diagnostic.

## Decisions before fitting

- Use one separately financed representative business per industry, with the preceding study's opening investment shares, buyer asset mix and lagged oil signal. The supplier map is a proxy. Opening sales shares set the distribution of cash, debt and inventories. Each business pays for its inputs, owns its capital and funds payroll. Orders end in own production, a transfer of cash for real goods or a recorded shortfall. Use common goods and labour prices. No firm may spend another's balances.
- Use illustrative expected returns and funding hurdles, with cancellation on a large shortfall and an eight-quarter expiry. Keep separate records of rejected credit, missing deliveries and deferred intentions. Debt service comes before new finance. Recognize loss after cash recovery on default. Failed firms do not restart. Report losses, credit terms and any terminal funding failure. Test financial propagation on a synthetic stress independently of its frequency in the Canadian replay.
- Fit only fiat using the [previous](../../../studies/fit/network/README.md) 67 quarterly and 64 annual changes through 2013 Q4. Keep the original four parameter bounds, three starts, two weightings, profiles, two shock laws and 0.20 point moment and 0.10 point simulation error limits. Search worlds 81001–81032 and recheck 81033–81064. Use minimum equal-domain search loss among dual passes, otherwise report a search diagnostic. Archive every candidate outside Git.
- Validate on 128 new training histories from 82001 and run 128 paired development histories from 83001 per law. Leave 2014 as a bridge to 2015 Q1–2019 Q3. No later scoring. Use identical technology, shocks, decisions, defaults and banking rules under fiat, Bitcoin and a fixed-stock label control. Check common expectations and compare the prior model with its previous calibration and at the new settings. Historical inputs are revised and the episode was previously examined.

## Verification and next action

Opening checks passed for the graph, oracle and 24 tests. Add failing examples and accounting violations, exercise a small simulation before historical fitting, then verify the full suite, historical gate, archived replay and independent reviews. Keep the handoff and source captures private.
