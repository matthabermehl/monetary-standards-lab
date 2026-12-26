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
