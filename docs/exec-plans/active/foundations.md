# Research foundations

## Purpose and boundaries

Make the first implementation work reproducible from the [task graph](../../../protocol/work.json). The starting point is the merged planning toolkit at bc30678. The integration owner alone updates shared contracts and receipts. Use separate worktrees for eligible tasks. Each builder owns its assigned area and acceptance module. A separate reviewer tries to break each implementation before integration.

## Sequence and decisions

1. Reproduce the A01 eligibility error and A02 disclosure and provenance failures. Obtain independent economic and stewardship decisions on the corrections.
2. Implement typed state and as-of data handling as their prerequisites pass. Follow the graph for financial accounting, draws and downstream work. Keep incomplete dependencies visible.
3. Record decisions in [the review log](../../REVIEWS.md), run all relevant checks from a fresh checkout and review the publication diff before opening a pull request.

Internal AI review can authorize development. The study remains a draft. Exclude evaluation outcomes, stress observations, confidential inputs and machine-specific materials. Use CPU examples and independently derived expectations. Preserve unresolved sources as gaps.

## Verification and recovery

Run the graph checker, reference examples, regression tests and each delivered task through the commands in the root README. Record failed examples and the reason for any scope limit. To resume, inspect the review register and run the queue command. Revisit dependent receipts if their assumptions change.

## Forecast after the clock review

Thirteen tasks have passed internal review. The initial state, ledger and clock each needed a correction before acceptance. Allow one or two build-and-review cycles for each dependent step, assuming the research rules stay stable and independent reviews remain available. The shortest route to a reproducible early note needs four sequential steps through D02, D04, D05 and K01, with D03 running in parallel. That suggests four to eight cycles. The longer route to K02 has at least eleven dependent steps, or eleven to twenty-two cycles under the same assumptions. These estimates exclude empirical access, unresolved identification and confirmation time. Revisit them after the banking and validation stages.

The 10,000-household snapshot check took about 0.62 seconds on one CPU process. The initial synthetic 1,000-payment journal check took about 0.06 seconds per order of draw generation. These small cases measure distinct operations. Neither provides a time estimate for a complete simulated world.
