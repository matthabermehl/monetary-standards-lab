# Can the monthly GDP figures improve state probabilities?

**Yes in this replay.** One month of Canadian industry GDP lowered the four-state Brier score from 0.585 for matched transitions to 0.381 for the monthly bridge. A second month improved the four-state score again while the contraction score worsened slightly from 0.11975 to 0.11993. Only eight contractions occurred across the 39 quarters. The method was devised after examining the transition results. Its probabilities still need prospective testing.

The December 23, 2026 release placed Q4 growth at +0.054% if October's activity continued unchanged. Adding each of 47 past one-month forecast errors gave 11 expansions (23.4%), 20 slowdowns (42.6%) and 16 contractions (34.0%). Q3 growth was positive in its November 30 first release, ruling out recovery by definition. The matched transition estimate for contraction was 19.1%. These are estimates of the first quarterly GDP print. A single negative quarter cannot establish a recession.

## Like-for-like replay

Every row covers 2017 Q1 through 2026 Q3. Only stage 0 compares forecasts issued on the same day. At stages 1 and 2 the bridge incorporates fresh releases 21–33 and 57–63 days later respectively. Both quarterly benchmarks carry their last probabilities forward. These comparisons measure the benefit of updating and cannot isolate the method from the information advantage. Scores are mean squared probability errors, summed across states for the four-state score and using only contraction for the binary score. Lower is better.

| Target months available | Four states, bridge | Feasible | Matched | Contraction, bridge | Feasible | Matched |
|---|---:|---:|---:|---:|---:|---:|
| 0, previous quarter complete | 0.479 | 0.581 | 0.585 | 0.145 | 0.176 | 0.173 |
| 1 | 0.381 | 0.581 | 0.585 | 0.120 | 0.176 | 0.173 |
| 2 | 0.329 | 0.581 | 0.585 | 0.120 | 0.176 | 0.173 |

At one month, the bridge minus matched difference was −0.203 for all states and −0.053 for contraction. The [paired four-quarter block procedure](regime.md) gives descriptive 90% ranges of −0.290 to −0.118 and −0.095 to −0.019. These ranges omit method selection. Removing 2020 and 2021 from scoring alone leaves 31 quarters and five contractions. One-month scores were 0.374 and 0.088 against matched scores of 0.568 and 0.134.

**From 2022 Q1 onward**, across 19 targets and five contractions, the bridge's four-state scores were 0.547, 0.384 and 0.402 against feasible 0.562 and matched 0.557. Contraction scores were 0.193, 0.124 and 0.140 against 0.207 and 0.204. The same-day advantage narrowed and the second month worsened both scores relative to the first. This subset changes only the scored dates. Earlier outcomes remain in the expanding error history.

## Method and limits

For each [unadjusted bridge](nowcast.md), retain all earlier targets at the same stage whose first expenditure release had appeared by the close of that issue day. For each, add its signed error (first growth minus original estimate, in quarterly percentage points) to today's estimate. Give each resulting growth rate equal weight. Classify negative growth as contraction. For nonnegative growth, use recovery if the immediately previous first print was negative, otherwise slowdown below 0.4% and expansion from 0.4%. The preliminary monthly preview plays no role.

Use the [original transition calls](regime.md) and check each scored target's release date and growth against the bridge archive. Of 233 historical issues, 92 preceded completion of the prior quarter, nine more preceded the transition warmup and 15 more lacked the bridge's eight resolved errors. The 117 remaining issues cover the same 39 targets three times. Counts assume the distribution of past errors remains relevant. A zero empirical count can reflect limited history. Refresh the underlying bridge history as new quarters resolve.

From the project root, use the dated history and the corresponding execution feed and regime.json from the [transition study](regime.md). The output directory must be external.

```sh
python3 -B -m unittest studies.fit.pulse.test_conditional
python3 -B -m studies.fit.pulse.conditional "$history" "$feed" "$regime" "$out"
```

The command writes report.json with date-level probabilities, outcomes, scores and exclusions. The callable `conditional.build(history, nowcast_result, regime_result)` takes decoded data. Its latest field remains empty if the active target does not follow the latest quarterly print or the required history is unavailable.
