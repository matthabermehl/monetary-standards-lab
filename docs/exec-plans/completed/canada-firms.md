# Project cancellation and supplier credit in Canada

Completed study, 30 December 2026 UTC. Both predecessor studies were merged. Start from main at 5f24b1d. Keep this G01 extension isolated so removing it restores the previous studies. The new pull request requires its own merge decision.

## Objective and division of work

Can a failed investment plan propagate through actual payments, payroll and a common bank? Separate builders own project decisions, goods clearing, loan settlement and the calibration pipeline. Integration owns the quarterly economy and its history. Independent reviewers check economics, accounting, data boundaries and numerical replication. Preserve earlier results and all failures. No new approval of G01 or monetary ranking follows from a diagnostic.

## Decisions before fitting

- Use one separately financed representative business per industry, with the preceding study's opening investment shares, buyer asset mix and lagged oil signal. The supplier map is a proxy. Opening sales shares set the distribution of cash, debt and inventories. Each business pays for its inputs, owns its capital and funds payroll. Orders end in own production, a transfer of cash for real goods or a recorded shortfall. Use common goods and labour prices. No firm may spend another's balances.
- Use illustrative expected returns and funding hurdles, with cancellation on a large shortfall and an eight-quarter expiry. Keep separate records of rejected credit, missing deliveries and deferred intentions. Debt service comes before new finance. Recognize loss after cash recovery on default. Failed firms do not restart. Report losses, credit terms and any terminal funding failure. Test financial propagation on a synthetic stress independently of its frequency in the Canadian replay.
- Fit only fiat using the [previous](../../../studies/fit/network/README.md) 67 quarterly and 64 annual changes through 2013 Q4. Keep the original four parameter bounds, three starts, two weightings, profiles, two shock laws and 0.20 point moment and 0.10 point simulation error limits. Search worlds 81001–81032 and recheck 81033–81064. Use minimum equal-domain search loss among dual passes, otherwise report a search diagnostic. Archive every candidate outside Git.
- Validate on 128 new training histories from 82001 and run 128 paired development histories from 83001 per law. Leave 2014 as a bridge to 2015 Q1–2019 Q3. No later scoring. Use identical technology, shocks, decisions, defaults and banking rules under fiat, Bitcoin and a fixed-stock label control. Check common expectations and compare the prior model with its previous calibration and at the new settings. Historical inputs are revised and the episode was previously examined.

## Verification plan

Opening checks passed for the graph, oracle and 24 tests. Add failing examples and accounting violations, exercise a small simulation before historical fitting, then verify the full suite, historical gate, archived replay and independent reviews. Keep the handoff and source captures private.

## Training pilot before the search

A single trial using the prior macro settings and training world 81001 gave all five firms zero investment at transition 20. With one expected return per firm, a common rise in required returns could suspend even replacement. Under fiat this trial gave 2.111 points of quarterly GDP growth dispersion. Keep a separate queue for projects replacing current wear, with an illustrative extra four percentage points of expected annual return for avoided downtime. Preserve each project's type and age. The same pilot then gave 1.109 points of dispersion. Neither the premium nor the common-return pilot is an empirical estimate. Use the two queues in every arm, freeze the rule before the search and test sensitivity to this judgement.

## Controls and audit

Before examining development results, add two matched variations at the selected settings. Remove the replacement premium and merge the queues, or let surviving firms keep waiting through expiry and through the cancellation threshold. Neither variation affects the fitted primary specification. Compare like expectations for the network controls. Round the annual project margin difference to twelve decimal places for strict threshold decisions. Separate actual loan shortfalls from project limits and available purchasing cash.

## Additional diagnostics after viewing the first replay

In the uniform model, allowing indefinite waiting from opening reduced fiat investment growth by nearly three points even though no return-based cancellations occurred during 2015–16. The fixed-base arm also changed substantially with a common expectations anchor. At unchanged settings, test waiting only in 2015–16 and moving all arms to a common +2 percent anchor after the first four transitions. Check unchanged prefixes. Keep the original comparisons. Report cancellations and expiries across the full replay as well as the episode.

## Outcome

The [study](../../../studies/fit/firms/README.md) and [review log](../../REVIEWS.md) retain the mechanism tests and negative historical result. Python 3.12.16 reproduced the calibration and both candidate archives in a clean checkout at `92fb915` in 288 seconds with two workers. At `481ad67` the full Python suite passed 644 tests. The expanded replay took 67 seconds with two workers and reproduced the combined report and all per-world metrics byte for byte. The unchanged G01 archive checks passed 16 tests in 281 seconds and the previous network report and archive reproduced exactly. No full-device run was required.

The 559 candidates yielded no admissible fit. The primary fiat model still predicts growing investment outside extraction. The scope of this implementation is complete. G01 remains open and the schedule for supported comparisons remains conditional on passing that gate. Direct evidence on project disposition, expectations and firm liquidity would constrain the next design.
